# Design Document

## Overview

Kiola sends SMS through a provider-neutral `SmsGateway` and receives replies through a signed, gateway-neutral webhook. This feature adds the first gateway, a `VirtualGateway` that accepts and delivers every message at once, and a Test Kit: two groups and three fictitious contacts per institution, shown as up to three virtual phones next to the operator view. A broadcast travels through Celery to the Virtual Gateway, appears on the phone, and a reply typed on the phone is signed and posted to the real inbound webhook in-process, so it lands in `Mensagens > Ver mensagens`. The Test Kit page and its endpoints are for the institution `admin` role only.

Replies are matched by the pair (`from`, `to`). Each group owns a sender address (`groups.sender_address`), used as `from_` on outbound SMS and as `to` on inbound SMS. A contact in two groups therefore replies to the right group, without any group id in the inbound request.

The previous `record_inbound_message` (phone-only lookup with a membership fallback) is replaced, with no backward compatibility.

## Architecture

```mermaid
flowchart LR
    Op[Operator: Enviar / Responder] --> API[FastAPI /api/v1/messaging]
    API -->|commit, then send_task by name| Redis[(Redis)]
    Redis --> Task[workers/sms_tasks.py]
    Task --> Factory{get_gateway}
    Factory --> VG[VirtualGateway]
    Phone[Virtual phone] -->|GET device, POST reply| API
    API -->|signed JSON, in-process ASGI| WH[/webhooks/sms/inbound/]
    Citizen[Any gateway] -->|signed JSON| WH
    WH --> Svc[messaging service]
    Task --> Svc
```

## Components and Interfaces

The sections below describe each interface. This table lists where each component lives.

| File                                               | Change | Content                                                                                           |
| -------------------------------------------------- | ------ | ------------------------------------------------------------------------------------------------- |
| `integrations/sms/base.py`                         | new    | `SmsGateway` protocol, `SendResult`, `GatewayError`, `GatewayConfigurationError`                  |
| `integrations/sms/virtual.py`                      | new    | `VirtualGateway`, `new_message_id()`                                                              |
| `integrations/sms/factory.py`                      | new    | `get_gateway()`                                                                                   |
| `integrations/sms/signature.py`                    | new    | `SIGNATURE_HEADER`, `sign_body()`, `verify_signature()`                                           |
| `workers/sms_tasks.py`                             | new    | `send_pending_sms_task`; `celery_app.py` adds it to `include`                                      |
| `modules/messaging/service.py`                     | change | `send_pending_messages`, `_dispatch_send`, new `record_inbound_message`, `validate_sender_address` |
| `modules/messaging/kit_service.py`                 | new    | `ensure_test_kit`, `get_device_view`, `prepare_device_reply`, `get_recorded_reply`                 |
| `modules/messaging/kit_router.py`                  | new    | `/test-kit/**` routes, admin only, included at the end of `messaging/router.py`                    |
| `modules/messaging/webhooks.py`                    | new    | `POST /webhooks/sms/inbound`, mounted in `main.py` outside `/api/v1`                               |
| `modules/messaging/models.py`, `schemas.py`        | change | `Group.sender_address`; kit schemas; the `provider_message_id` comment says "gateway message id"   |
| `alembic/versions/a7d2e9c4b318_add_groups_sender_address.py` | new | Migration after `f6c3d8b2a115`                                                          |
| `scripts/create_test_kit.py`                       | new    | CLI, same conventions as `seed_super_admin.py`                                                     |
| `.env.example`, `requirements-dev.txt`, `pytest.ini` | change | Settings, `pytest`, `pytest-mock`, `hypothesis`                                                  |

`kit_service.py` and `kit_router.py` avoid the `test_` prefix so pytest never collects them. `main.py` adds `app.include_router(webhooks_router)`; the router carries `prefix="/webhooks/sms"`. Paths are relative to `backend/app/` except `alembic/`, `scripts/` and the config files.

## Gateway

```python
class GatewayError(Exception): ...                  # send failed
class GatewayConfigurationError(RuntimeError): ...  # bad or missing setting

@dataclass(frozen=True)
class SendResult:
    message_id: str
    delivered: bool   # True: final state known now. False: the message stays SENT.

class SmsGateway(Protocol):
    def send(self, to: str, from_: str | None, body: str, group_id: uuid.UUID | None) -> SendResult: ...
```

`group_id` is internal metadata. A gateway must not put it on the wire, because real gateways cannot echo it on inbound SMS. `from_` is `None` for a group with no sender address.

`VirtualGateway.send` never fails and returns `SendResult(new_message_id(), delivered=True)`. `new_message_id()` is `"VG" + uuid4().hex` (32 lowercase hexadecimal characters). The reply endpoint reuses it for inbound ids.

`get_gateway()` reads `SMS_GATEWAY` at call time (unset means `virtual`), strips and lower-cases it, and returns `VirtualGateway()` for `virtual`. Any other value raises `GatewayConfigurationError(f"Unsupported SMS gateway: {value!r}.")`.

`.env.example` drops `AT_USERNAME` and `AT_API_KEY` and adds:

```text
# SMS gateway. Only "virtual" is supported: no provider, no network.
SMS_GATEWAY=virtual
# Shared secret for the HMAC-SHA256 signature of inbound webhook bodies.
SMS_WEBHOOK_SIGNING_SECRET=dev-signing-secret
```

## Sender Address

`groups.sender_address` is `String(16)`, nullable, with `uq_groups_sender_address` and the check `ck_groups_sender_address_e164` (`sender_address ~ '^\+[1-9][0-9]{7,14}$'`). PostgreSQL allows many `NULL` values under a unique constraint, so groups without a sender coexist. The migration (`down_revision = "f6c3d8b2a115"`) also creates `group_sender_address_seq` (`START 1 MAXVALUE 9999999 NO CYCLE`). The downgrade drops the check, the constraint, the column and the sequence.

**Allocation.** `format_sender_address(n) = f"+9991{n:07d}"`, for example `+99910000001` (12 characters). Kit contact phones use the prefix `+9990` (`+99900000001`), so the two ranges never overlap.

| Option                                    | Verdict                                                                                                   |
| ----------------------------------------- | --------------------------------------------------------------------------------------------------------- |
| `MAX(sender_address) + 1`                 | Rejected. Two concurrent transactions read the same maximum.                                              |
| Hash of the group id                      | Rejected. Collisions are possible, and the retry logic would be as complex as the allocator.              |
| **PostgreSQL sequence, formatted**        | **Chosen.** `nextval` is atomic across transactions, never repeats, and needs no lock. Gaps are harmless. |

Idempotency: an address is allocated only for a group whose column is `NULL`, inside `ensure_test_kit` (see below), and is never changed afterwards. A rolled-back transaction wastes numbers and never produces a duplicate. The unique constraint is the final guard. `validate_sender_address(value)` applies `PHONE_PATTERN` (E.164) and raises `InvalidInputError`; `ensure_test_kit` calls it on an adopted group's existing address, so a manually stored bad value surfaces as an error instead of being used.

## Outbound Sending

`create_broadcast` and `reply_to_conversation` call `_dispatch_send(broadcast_id=...)` or `_dispatch_send(message_id=...)` after the `_write` block has committed: `celery_app.send_task("send_pending_sms_task", kwargs=..., retry=False)` inside `try/except Exception` that logs. `send_task` by name avoids an import cycle between the service and `sms_tasks`, and `retry=False` makes a missing broker fail fast. If dispatch fails the messages stay `PENDING` and the request still succeeds.

`send_pending_sms_task(broadcast_id=None, message_id=None)` is thin, like `email_tasks.py`: it opens `SessionLocal()`, calls `get_gateway()` and `service.send_pending_messages(db, gateway, broadcast_id=..., message_id=...)`, and closes the session. `GatewayConfigurationError` is logged and the messages stay `PENDING`. The task is not `acks_late`, so a crashed worker sends a message at most once.

```python
def send_pending_messages(db, gateway, *, broadcast_id=None, message_id=None) -> int:
    total = 0
    while True:
        with _write(db):
            rows = db.execute(
                select(Message.id, Message.body, Message.broadcast_id, Conversation.group_id,
                       Group.sender_address, Contact.phone, Contact.is_active, Contact.opted_out_at)
                .join(Conversation, Conversation.id == Message.conversation_id)
                .join(Contact, Contact.id == Conversation.contact_id)
                .join(Group, Group.id == Conversation.group_id)
                .where(Message.delivery_status == DeliveryStatus.PENDING,
                       Message.direction == MessageDirection.OUTBOUND,
                       <Message.broadcast_id == x   or   Message.id == y>)
                .order_by(Message.created_at, Message.id)
                .limit(SMS_SEND_CHUNK_SIZE)                      # 10
                .with_for_update(skip_locked=True, of=Message)
            ).all()
            if not rows:
                return total
            outcomes = []
            for row in rows:
                if not row.is_active or row.opted_out_at is not None:
                    outcomes.append(failed(row, "Contact is inactive or has opted out."))
                    continue
                try:
                    result = gateway.send(row.phone, row.sender_address, row.body, row.group_id)
                    status = DELIVERED if result.delivered else SENT
                    outcomes.append(accepted(row, result.message_id, status))
                except GatewayError as exc:
                    outcomes.append(failed(row, str(exc)[:255]))
            _apply(db, outcomes)
            total += len(outcomes)
```

`_apply` runs two statements per chunk: one bulk `update(Message)` by primary key (`provider_message_id`, `delivery_status`, `error`), and one `update(Broadcast)` adding `Σ _COUNTER_CONTRIBUTION[new]` to `sent_count`, `delivered_count` and `failed_count` (the old contribution is `PENDING`, which is `(0, 0, 0)`). A chunk has at most one broadcast, because the task is filtered by one broadcast or by one reply message (a reply has no broadcast, so the second statement is skipped). Every selected row leaves `PENDING` in the same transaction, so the loop ends. `SKIP LOCKED` stops two tasks for the same broadcast from sending the same message. Chunks stay small so that a future network gateway holds row locks for seconds, not minutes.

`apply_delivery_report` keeps its logic. Its docstring and the `Message.provider_message_id` comment say "gateway" instead of naming a provider.

## Inbound Webhook

`POST /webhooks/sms/inbound`, no JWT, mounted in `main.py` outside `/api/v1`. The Next.js proxy has no route to it (Requirement 8.5).

**Contract.** Header `X-Kiola-Signature: <hex>`. Body (`application/json`):

```json
{"from": "+99900000001", "to": "+99910000001", "body": "Where is the clinic?", "message_id": "VG3f2a..."}
```

`signature = hex(HMAC-SHA256(SMS_WEBHOOK_SIGNING_SECRET, raw_body_bytes))`. The signature covers the raw bytes exactly as received, so no URL or host enters it and no public-URL setting is needed. `verify_signature(body, signature)` returns `False` when the secret or the header is blank, and compares with `hmac.compare_digest` on bytes (constant time, no exception on non-ASCII input). There is no timestamp, so a captured request can be replayed, but replay is harmless because of the idempotency rule below.

**Handler.** An `async def` that reads `await request.body()`, verifies the signature, parses the JSON, and runs the database work with `run_in_threadpool`, using a `get_db` session (tests override it). Order: signature (403), parse (200, `success: false` on malformed JSON or a missing or blank field), service call.

| Situation                                                       | Status | Envelope (`local: "sms_inbound"`)                                          |
| --------------------------------------------------------------- | ------ | -------------------------------------------------------------------------- |
| Missing, wrong or blank-secret signature                        | 403    | `success: false`, "Forbidden." Nothing is read or stored.                  |
| Recorded                                                        | 200    | `success: true`, "Message recorded."                                       |
| Same `message_id` already recorded                              | 200    | `success: true`, "Message already recorded." No second message.            |
| Malformed body, blank text, nothing resolves                    | 200    | `success: false`, the `MessagingError` text. The gateway must not retry.   |
| Unexpected error                                                | 500    | `success: false`, "Something went wrong: <ExceptionClassName>". Logged in full. |

The detail is the exception class name only, because SQLAlchemy messages can carry row values, and responses must hold no data of other institutions. A 500 makes the gateway retry, which is safe because recording is idempotent.

**Resolution (`record_inbound_message(db, from_phone, to_address, body, provider_message_id)`).**

1. *Address rule.* One query joins `groups` (by `sender_address = to`), `contacts` (same institution as the group, `phone = from`), a left join on `conversations` (contact and group) and a left join on active `group_members`. The sender address is unique, and a phone is unique per institution, so there is at most one row. The institution is the group's, so a phone present in several institutions cannot cross over. If the conversation is missing, it is created (`_get_or_create_conversations`) only when the membership is active. A contact cannot open a conversation with a group it does not belong to.
2. *Fallback rule* (only when `to` matches no sender address). The conversation of the most recent outbound message sent to any contact whose phone equals `from`, ordered by `Message.created_at DESC, Message.id DESC`. The `id` tie-break makes the order total.
3. Otherwise `NoConversationForPhoneError` ("No conversation found for this message."). The previous fallback by the phone's most recent active group membership is removed: a reply is never resolved through membership alone, and a conversation is only created by the address rule for an active member (Requirements 5.1, 5.6, 10.3).

The function returns `(conversation, message, duplicate)`; the previous two-item return is replaced.

**Documented ambiguity.** The fallback has no group or institution hint. A contact is unique per institution, not globally, so when the same phone belongs to contacts of several institutions (or to several groups of one institution), the latest outbound message wins. That may be a conversation the citizen did not mean, for instance when answering an older message. The address rule has no such ambiguity, because the sender address names exactly one group. The fallback exists for gateways that cannot preserve the sender number, and for groups with no sender address. The inbound request has no `group_id` field and the service has no such parameter.

**Idempotency and locking.** After resolution the conversation row is locked (`SELECT ... FOR UPDATE`). Inside that lock, one query looks for an inbound message with the same `provider_message_id` (`ix_messages_provider_message_id`). If it exists, the function returns it with `duplicate=True`, without inserting, without touching `last_message_at` and without re-applying STOP. The check is by `provider_message_id` and direction only, not by conversation, so a retry still dedupes if a new outbound message moved a fallback resolution to another conversation in between. Two concurrent deliveries of one id serialise on the lock when they resolve to the same conversation, and the second sees the first's row after commit. Gateway ids are unique per gateway, so matching them across conversations is safe.

Otherwise the message is inserted as `INBOUND` / `CONTACT`, `last_message_at` is set, and a STOP body (`_is_stop_request`, unchanged) sets `Contact.opted_out_at`. The conversation status is never changed here. The function uses a constant number of statements (resolution 1 to 2, conversation creation 1 to 2, lock 1, duplicate check 1, insert and updates 2), whatever the number of groups, contacts or messages.

## Test Kit

Constants in `kit_service.py`:

```python
KIT_GROUPS = ("Group Test 1", "Group Test 2")
KIT_DEVICES = {"001": ("Test 1", "+99900000001"),
               "002": ("Test 2", "+99900000002"),
               "003": ("Test 3", "+99900000003")}
KIT_MEMBERS = {"Group Test 1": ("001", "002", "003"), "Group Test 2": ("001",)}
```

**Device to contact.** A device is bound to a contact by phone, with the name as a fallback for adoption. For one institution, `_kit_contact_id(institution_id, device_id)` is a scalar subquery: contacts of the institution with `phone = <kit phone>` or `lower(full_name) = <kit name lowercased>`, ordered by `(phone = <kit phone>) DESC, created_at, id`, `LIMIT 1`. A contact that already has the kit phone always wins. Otherwise a contact with the same name is adopted and keeps its own phone, which then becomes the device phone. `ensure_test_kit` and the device endpoints use this one expression, so they cannot disagree. Phones are unique per institution (`uq_contacts_institution_phone`), so identical fictitious phones in different institutions never collide.

**`ensure_test_kit(db, institution_id, user_id)`** runs in one `_write` block:

1. `pg_advisory_xact_lock(hashtextextended('test_kit:' || institution_id, 0))` serialises concurrent calls for one institution. It is released at commit or rollback.
2. One query loads the institution's groups with `lower(name)` in `KIT_GROUPS`. A match is adopted, and an inactive one is set `ACTIVE` so the page works. Missing groups are added with `created_by = user_id`.
3. One statement returns the three `_kit_contact_id` values. The matching contacts are loaded in one query. An adopted contact is set active, its `opted_out_at` is cleared (so the demo can be repeated after a STOP), and a blank `full_name` is filled. Missing contacts are inserted in one batch with `on_conflict_do_nothing(constraint="uq_contacts_institution_phone")` and `created_by = user_id`.
4. For the groups whose `sender_address` is `NULL`, one `SELECT nextval('group_sender_address_seq') FROM generate_series(1, :n)` returns the numbers, assigned in the order of `KIT_GROUPS`. A non-null address is validated and kept.
5. One `pg_insert(GroupMember)` upserts the four memberships (`on_conflict_do_update(is_active=True)`, as in `add_group_members`). Other members are not touched.
6. Commit. The result is `TestKit(group_test, group_test_2, devices)`.

The advisory lock does not stop the Groups and Contacts routes, which take no such lock. If one of them wins a race, step 2 or 3 raises `IntegrityError`; `ensure_test_kit` rolls back and retries once, and the retry adopts the winner's rows. A second failure raises `TestKitError` ("The Test Kit could not be prepared. Try again."). The statement count is constant (about 8).

**Created by.** The endpoint uses the caller. The script uses the oldest active member of each institution (below).

**`scripts/create_test_kit.py`** follows `seed_super_admin.py`: `sys.path` insert, `SessionLocal()`, `main()`, `try/except: rollback; raise/finally: close`, run with `python -m scripts.create_test_kit [institution_id]`.

- With an id: parse the UUID, check the institution exists, pick its oldest active member, call `ensure_test_kit`, print the group ids and sender addresses.
- Without an argument: one `SELECT DISTINCT ON (institution_id) institution_id, user_id FROM institution_memberships WHERE status = 'ACTIVE' ORDER BY institution_id, created_at, id`, then one `ensure_test_kit` per institution, each committing alone. An institution with no active member is skipped with a message. A failure on one institution is printed and the loop continues, and the exit code is 1 if any failed.

## Virtual Phone Endpoints

All routes are in `kit_router.py` (`prefix="/test-kit"`, under `/api/v1/messaging`), are admin only through `dependencies=[Security.permission("admin")]` on the router (an operator or a missing token gets the standard 401 with `local: "permission"`, as on the providers routes), use `get_member_identity`, take the institution id from the JWT, and return the Envelope. The reply route is a sync `def`, like the rest of the module. Errors use `_error_message`. New `MessagingError` subclasses: `InvalidDeviceError` ("Unknown device."), `UnknownSenderAddressError` ("Unknown sender address."), `ReplyNotRecordedError` ("The reply was not recorded."), `TestKitError`.

| Route                                  | `local`           | `data`                                                                   |
| -------------------------------------- | ----------------- | ------------------------------------------------------------------------ |
| `POST /test-kit/ensure`                | `test_kit_ensure` | `{group_test_id, group_test_2_id, devices: [{id, contact_name, phone}]}` |
| `GET /test-kit/devices/{device_id}`    | `test_kit_device` | `{device, threads: [{conversation_id, group_name, sender_address, messages: [{id, direction, body, created_at}]}]}` |
| `POST /test-kit/devices/{device_id}/reply` | `test_kit_reply` | the recorded message `{id, direction, body, created_at}`               |

**Device view (one query).** `device_id` outside `001`..`003` returns `success: false` before any query. The query selects the conversations of the kit contact with their group and the latest 50 messages per thread:

```python
ranked = (select(Message.id, Message.conversation_id, Message.direction, Message.body, Message.created_at,
                 func.row_number().over(partition_by=Message.conversation_id,
                                        order_by=(Message.created_at.desc(), Message.id.desc())).label("rn"))
          .where(or_(Message.direction == INBOUND, Message.delivery_status == DELIVERED))
          .subquery())
stmt = (select(Conversation.id, Group.name, Group.sender_address, Contact.full_name, Contact.phone, ranked.c...)
        .join(Contact, Contact.id == Conversation.contact_id)
        .join(Group, Group.id == Conversation.group_id)
        .outerjoin(ranked, and_(ranked.c.conversation_id == Conversation.id, ranked.c.rn <= 50))
        .where(Conversation.institution_id == institution_id,
               Conversation.contact_id == _kit_contact_id(institution_id, device_id),
               Group.sender_address.is_not(None))
        .order_by(Conversation.last_message_at.desc(), Conversation.id, ranked.c.created_at, ranked.c.id))
```

The rows are grouped into threads in one pass in Python. Threads without a sender address are skipped, because the phone could not reply to them. The phone shows only what the gateway accepted: inbound messages and outbound messages in `DELIVERED`, so a `PENDING` broadcast appears once the task has run. If the kit contact does not exist yet (the page always calls ensure first), the view is empty. `device.phone` comes from the same query, or from the kit constants when there is no row.

**Reply.** `prepare_device_reply(db, institution_id, device_id, sender_address, body)` runs two queries: the kit contact phone (the same `_kit_contact_id` expression) and `select Group.sender_address where sender_address = :a and institution_id = :institution_id`. A sender address that is unknown or belongs to another institution raises the same `UnknownSenderAddressError`, so the response does not reveal that it exists elsewhere. The body goes through `_clean_body`. The route then:

```python
phone, to = service.prepare_device_reply(db, identity.institution_id, device_id, payload.sender_address, payload.body)
db.rollback()                                                  # end the read transaction first
message_id = new_message_id()
raw = json.dumps({"from": phone, "to": to, "body": body, "message_id": message_id},
                 separators=(",", ":"), ensure_ascii=False).encode()
status, outcome = kit_service.post_inbound(request.app, raw, sign_body(raw))
recorded = kit_service.get_recorded_reply(db, identity.institution_id, message_id, to, phone)
if status != 200 or not outcome.get("success") or recorded is None:
    raise ReplyNotRecordedError()
return DataResponse(success=True, message="Reply sent.", local="test_kit_reply", data=recorded)
```

`post_inbound` runs `httpx.AsyncClient(transport=ASGITransport(app=app, raise_app_exceptions=False), base_url="http://kiola.internal")` through `anyio.from_thread.run(...)`, which uses the server's event loop from the route's worker thread. The request passes the middleware, routing, signature check, parsing and `record_inbound_message`, like any gateway call. Only the TCP hop is skipped, so it works in any deployment. `httpx` is already in `requirements.txt`. A blank `SMS_WEBHOOK_SIGNING_SECRET` makes `sign_body` raise `GatewayConfigurationError`, returned as an expected error.

**Landing check.** `get_recorded_reply` is one joined query: the `INBOUND` message with `provider_message_id = message_id` whose conversation has `institution_id` equal to the caller's, whose group has `sender_address = to` and whose contact has `phone = from`. It returns the message or `None`, so a reply that landed anywhere else is reported as not recorded. The address check already confines the webhook to the caller's institution, so this is a second, independent guard.

## Frontend

Note: the `TestKit` folder name (PascalCase) is a user-mandated deviation from the kebab-case/lowercase folder convention in `structure.md`.

- `helpers/menuItems.ts`: the top-level `Grupos` item is merged into `Mensagens`, a `GroupedMenuItem` (same `MessageSquare` icon) with the sub-links, in order, `Ver mensagens` → `/dashboard/messages`, `Listar grupos` → `/dashboard/groups/list`, `Criar grupo` → `/dashboard/groups/create` and `Testar` → `/dashboard/messages/test`. The `GROUPS` item is removed from `MENU_BY_ROLE`. `Testar` is shown only to the role `admin`; the `operator` sees the other three sub-links. `DashboardMenu` renders grouped items already.
- `app/dashboard/messages/test/page.tsx` (`"use client"`) renders `components/TestKit/TestKit.tsx`.
- `components/TestKit/TestKit.tsx`: on mount calls `ensureTestKit()`. While loading it shows "A preparar o kit de teste..."; on `success: false` it shows the message in the standard error banner with a text `Button` "Tentar novamente". Then it shows two toggle `Button`s ("Group Test 1" and "Group Test 2", `variant` primary or action, `aria-pressed`, the same pattern as the `Chats` filter) and `<Messages key={groupId} groupId={groupId} />` on the left. The key resets the component when the selector changes.
- Layout: `flex flex-col gap-6 xl:flex-row xl:items-start`. The operator view is `min-w-0 flex-1`. The phones are `<Phones devices={...} />`, a grid of `grid grid-cols-1 gap-6 md:grid-cols-2` with `xl:shrink-0` beside the operator view. Below `xl` the phones grid sits under the operator view. Inside the grid, the phones are one column stacked vertically below `md`, and two columns from `md`: phones 1 and 2 on the first row and phone 3 on the second row.
- `components/TestKit/Phones.tsx` (internal pieces in the same file):
  - `Phones({ devices })` holds `openCount` (1 to 3) and renders `Phone` for the first `openCount` devices inside the grid described under Layout.
  - `Phone({ device, onOpenAnother })`: a frame (`rounded-[2rem] border-8 border-secondary bg-white`, notch and header with the contact name and device id), a `ThreadList`, the message area and the composer. State: `threads`, `selectedAddress`, `text`, `sending`, `error`. The first load and every 3 s tick call `getTestKitDevice(id)`. The selected thread is kept by `sender_address` across polls and defaults to the first (most recent) thread.
  - `ThreadList`: one chip-like `Button` per thread (`variant` primary for the selected one), labelled `group_name` and `sender_address`, so two threads of the same contact are never mixed up.
  - Messages: inbound (typed on the phone) right-aligned, outbound (received) left-aligned, `text-body` for text and time. The area scrolls to the end when the message count changes (the `endRef` pattern of `Chat.tsx`).
  - Composer: `TextField` (`aria-label="Mensagem"`) and a primary `Button` "Enviar" with `loading`, disabled without a selected thread or text. It posts `{sender_address: selectedAddress, body}` to the reply endpoint, then refetches at once. A failure shows `message` under the composer.
  - Empty screen: when `threads` is empty the phone shows "Sem mensagens" and a hint to send a message from the operator view.
  - "Abrir outro": a `Button variant="text"` in phone 1 and 2 while the next phone is closed. It sets `openCount + 1`. Phone 3 has no `onOpenAnother`, so the chain stops at three.
- `hooks/usePolling.ts` (new): `usePolling(callback, intervalMs = 3000, active = true)`. It keeps the latest `callback` in a ref, runs a `setInterval` only while `active`, skips a tick while the previous call is still pending or `document.hidden` is true, and clears the timer on unmount. It does not call at once (the callers load first). Components make polled loads silent: no loading flag, and the list keeps its items.
- `components/groups/Messages.tsx`: the broadcast and recipient loads become functions that take a `silent` flag. The existing effects call them with `silent = false`. `usePolling` calls them with `silent = true` for the broadcasts and, if one is open, its recipients. The success `Snackbar` text becomes "Mensagem enviada ao grupo."
- `components/messages/Chats.tsx`: the list load takes the same `silent` flag, polled only while no chat is open. `components/messages/Chat.tsx`: `usePolling` increments the existing load (the load already shows no spinner after the first one). The text being typed and the scroll position are untouched, because the scroll effect depends on the message count only.
- `app/api/messaging/[...path]/route.ts`: `"test-kit"` is added to `ALLOWED_ROOTS`. No query key is needed. `POST` bodies are already forwarded. The webhook is not reachable: the proxy forwards only to `/messaging/**` and `webhooks` is not an allowed root.
- `lib/api/messaging.ts`: `ensureTestKit()`, `getTestKitDevice(deviceId)`, `replyFromDevice(deviceId, senderAddress, body)` through the existing `request<T>`. `types/messaging.ts`: `TestKit`, `DeviceInfo`, `DeviceThread`, `DeviceMessage`.
- Only `Button`, `TextField`, `Snackbar` and `ListItems` from `components/common` are used, with the tokens `text-title`, `text-body` and `text-button` (no `text-sm` and the like). No common component is added.

## Data Models

One column is added: `groups.sender_address` (see Sender Address). No other table changes. Existing `Message` columns are used as follows.

| Column                | Outbound message                                                              | Inbound message                               |
| --------------------- | ----------------------------------------------------------------------------- | --------------------------------------------- |
| `provider_message_id` | `SendResult.message_id` (`VG` + 32 hex), set by the task                       | `message_id` of the webhook body              |
| `delivery_status`     | `PENDING`, then `DELIVERED` (Virtual Gateway) or `SENT`, or `FAILED`          | empty                                         |
| `error`               | Gateway or eligibility error text (at most 255 characters) when `FAILED`      | empty                                         |

New Pydantic schemas in `schemas.py`:

```python
class DeviceInfo(BaseModel):     id: str; contact_name: str | None; phone: str
class TestKitData(BaseModel):    group_test_id: uuid.UUID; group_test_2_id: uuid.UUID; devices: list[DeviceInfo]
class DeviceMessage(BaseModel):  id: uuid.UUID; direction: MessageDirection; body: str; created_at: datetime
class DeviceThread(BaseModel):   conversation_id: uuid.UUID; group_name: str; sender_address: str; messages: list[DeviceMessage]
class DeviceViewData(BaseModel): device: DeviceInfo; threads: list[DeviceThread]
class DeviceReplyRequest(BaseModel): sender_address: str; body: str

TestKitResponse = DataResponse[TestKitData]         # local "test_kit_ensure"
DeviceViewResponse = DataResponse[DeviceViewData]   # local "test_kit_device"
DeviceReplyResponse = DataResponse[DeviceMessage]   # local "test_kit_reply"
```

The inbound webhook body is parsed by hand from the raw bytes (the signature needs them), with the fields `from`, `to`, `body` and `message_id`, all non-blank strings.

## Design Decisions

- **Sender address per group, resolved by (from, to).** It is the only way to route a reply correctly for a contact in two groups when the gateway echoes no group id.
- **Sequence for allocation.** Atomic, gap-tolerant, no locks, and a unique constraint as the last guard.
- **Signature over the raw body, no URL.** Behind a proxy the visible URL differs from the one a sender signed. A body-only HMAC avoids a public-URL setting and works for the in-process call too.
- **Reply endpoint goes through the real webhook.** One recording path for the demo and for a real gateway. The caller's address check and the landing check keep it inside the caller's institution.
- **Advisory lock plus unique indexes plus one retry for the kit.** The lock removes the common race, the indexes cover the rest, and the retry adopts the winner.
- **Dedupe by `provider_message_id` inside the conversation lock.** The lock serialises retries, and the global key survives a fallback resolution that moved.
- **`delivered` on `SendResult`.** The service never names a gateway; a gateway that cannot confirm delivery returns `False` and the message stays `SENT`.
- **One task, filtered by broadcast or message.** Both dispatch sites share one algorithm and one counter update.
- **Phone shows only `DELIVERED` outbound messages.** What the gateway accepted is what the citizen sees.

## Error Handling

| Situation                                                  | Behaviour                                                                                         |
| ---------------------------------------------------------- | ------------------------------------------------------------------------------------------------- |
| `SMS_GATEWAY` unsupported                                  | `GatewayConfigurationError` naming the value. The task logs it, messages stay `PENDING`.          |
| Broker unavailable on dispatch                             | Logged. Messages stay `PENDING`. The member route still returns `success: true`.                  |
| Gateway raises `GatewayError`                              | That message is `FAILED` with the text (at most 255 characters). The others continue.             |
| Contact inactive or opted out at send time                 | No gateway call, `FAILED` with "Contact is inactive or has opted out."                            |
| Webhook: bad, missing or unconfigured signature            | 403, nothing stored.                                                                              |
| Webhook: malformed body, unknown phone or address          | 200, `success: false`, nothing stored.                                                            |
| Webhook: repeated `message_id`                             | 200, `success: true`, "Message already recorded.", no second message.                             |
| Webhook: unexpected error                                  | 500, "Something went wrong: <ExceptionClassName>". Logged in full.                                |
| Kit endpoints: unknown device                              | `success: false`, "Unknown device.", no query.                                                    |
| Reply: sender address unknown or of another institution    | `success: false`, "Unknown sender address.", nothing created.                                     |
| Reply: blank body                                          | `success: false`, "Message body must not be blank."                                               |
| Reply: webhook answers other than 200 or `success: false`, or landing check finds nothing | `success: false`, "The reply was not recorded."                       |
| Reply: `SMS_WEBHOOK_SIGNING_SECRET` blank                  | `success: false`, "SMS_WEBHOOK_SIGNING_SECRET is not configured."                                 |
| Ensure: lost a race twice                                  | `success: false`, "The Test Kit could not be prepared. Try again."                                |
| Ensure: stored sender address is not E.164                 | `success: false`, "Sender address must be in E.164 format."                                       |
| Unexpected error in a member route                         | `success: false`, "Something went wrong: <detail>".                                               |
| Missing JWT, non-member JWT, or a role other than `admin` on a Test Kit route | Standard 401 with `local: "permission"`.                                       |

## Correctness Properties

*A property is a characteristic or behaviour that should hold true across all valid executions of a system. Properties are the bridge between the requirements and machine-verifiable guarantees.*

### Property 1: Virtual message ids

For any `to`, `from_`, `body` and `group_id`, `VirtualGateway.send` returns `delivered` true and a `message_id` that matches `^VG[0-9a-f]{32}$`, and ids from any number of calls are pairwise distinct.

**Validates: Requirements 1.2**

### Property 2: Unsupported gateway values are rejected

For any string whose stripped, lower-cased form is not `virtual`, `get_gateway()` raises `GatewayConfigurationError` and its message contains the value.

**Validates: Requirements 1.4**

### Property 3: Signature round trip and tamper detection

For any non-empty secret and any body bytes, `verify_signature(body, sign_body(body))` is true. For any change to the body, to the signature, or to the secret, verification is false, and for any blank secret or missing header verification is false.

**Validates: Requirements 4.2**

### Property 4: Rejected webhook requests change nothing

For any JSON body sent with a missing, random or wrongly keyed signature, the webhook answers 403 and the numbers of messages and conversations and the `last_message_at` of every conversation are unchanged.

**Validates: Requirements 4.2**

### Property 5: Inbound recording is idempotent

For any resolvable inbound payload delivered n ≥ 1 times (sequentially, or concurrently from several sessions), every delivery answers 200, exactly one inbound message with that `message_id` exists, and `last_message_at` and the contact's opt-out state equal the values after the first delivery.

**Validates: Requirements 4.3, 4.7**

### Property 6: Unresolvable requests are acknowledged and ignored

For any `from` and `to` that match no contact and no conversation, and for any malformed body with a valid signature, the webhook answers 200 with `success: false` and stores nothing.

**Validates: Requirements 4.4, 5.7**

### Property 7: STOP keywords opt the contact out

For any case, surrounding whitespace and trailing punctuation applied to `stop`, `stopall` or `unsubscribe`, recording the message from a contact sets `opted_out_at` once, and any other body leaves it unchanged.

**Validates: Requirements 4.7**

### Property 8: Resolution by (from, to)

For any set of institutions, groups with distinct sender addresses and contacts (including the same phone in several groups and several institutions), an inbound message with `to` equal to a group's sender address is stored in the conversation of that group and of the contact in the group's institution whose phone equals `from`, whatever the order and timing of earlier outbound messages. When that conversation does not exist, it is created only if the contact is an active member of the group, otherwise nothing is stored. No other conversation changes.

**Validates: Requirements 5.1, 5.6, 4.6**

### Property 9: Two-groups case

For any interleaving of broadcasts and replies in which one contact belongs to two groups with different sender addresses, a reply to the address of group A lands in the conversation of group A and a reply to the address of group B lands in the conversation of group B, even when the latest outbound message was sent by the other group.

**Validates: Requirements 5.1, 5.2**

### Property 10: Fallback follows the latest outbound message

For any history of outbound messages (including equal `created_at` values) and any `to` that matches no sender address, the inbound message lands in the conversation of the outbound message with the greatest `(created_at, id)` sent to a contact with the phone `from`, and in no conversation when there is none.

**Validates: Requirements 5.2**

### Property 11: Constant query count

For any number of groups, contacts, conversations and messages, `record_inbound_message`, `ensure_test_kit`, `get_device_view` and one chunk of `send_pending_messages` execute the same number of SQL statements.

**Validates: Requirements 5.5, 7.2, 10.2**

### Property 12: Sender address allocation

For any set of distinct sequence values, `format_sender_address` returns distinct strings that satisfy the E.164 pattern and start with `+9991`, none of which equals a kit contact phone. For any string, `validate_sender_address` accepts it if and only if it matches E.164. For any number of institutions running `ensure_test_kit`, all sender addresses are distinct.

**Validates: Requirements 3.1, 3.3, 3.4, 6.3**

### Property 13: Test Kit idempotency and adoption

For any initial state of an institution (no kit, a partial kit, groups and contacts with the kit names in any letter case, inactive or opted-out kit contacts), running `ensure_test_kit` once or twice yields the same rows: exactly one group per kit name (case-insensitive), no duplicate contact per kit phone or name, "Group Test 1" with the three kit contacts as active members, "Group Test 2" with "Test 1", and unchanged ids and sender addresses on the second run.

**Validates: Requirements 6.1, 6.2, 6.4, 6.9**

### Property 14: Tenant isolation of the kit and the virtual phones

For any two institutions, each with a Test Kit, the device view of one never contains a group, conversation or message of the other, and a reply naming a sender address of the other institution answers `success: false` and creates nothing. The kit rows of one institution never reference rows of the other.

**Validates: Requirements 6.5, 7.5, 7.6, 4.6**

### Property 15: Reply round trip

For any device, any non-blank body and any sender address of a kit group in the caller's institution, `POST .../reply` records exactly one inbound message with the trimmed body in the conversation of (the device's contact, that group). The operator's `list_messages` returns it under the contact's name, and the device view returns it in the thread of that sender address.

**Validates: Requirements 7.3, 9.5**

### Property 16: Unknown devices are rejected

For any `device_id` outside `{"001", "002", "003"}`, the device and reply routes answer `success: false` and run no query.

**Validates: Requirements 7.4**

### Property 17: Send chunks and counters are consistent

For any broadcast with k recipients, any mix of inactive and opted-out contacts, and any set of destinations on which a scripted gateway raises `GatewayError`: no chunk selects more than 10 messages (so there are ⌈k/10⌉ chunks plus one empty select), no message is left `PENDING`, ineligible contacts get no gateway call and end `FAILED`, failed sends do not stop the others, the gateway receives each message group's sender address as `from_`, every `VirtualGateway` message ends `DELIVERED` with a `VG` id, and the broadcast's `sent_count`, `delivered_count` and `failed_count` equal the sums of `_COUNTER_CONTRIBUTION` over its messages.

**Validates: Requirements 2.2, 2.3, 2.4, 2.5, 2.6, 2.7**

## Testing Strategy

The repository has no test runner yet (only `backend/tests/__init__.py`). The feature adds `pytest`, `pytest-mock` and `hypothesis` to `requirements-dev.txt`, and a `backend/pytest.ini` (`testpaths = tests`, a `concurrency` marker). Backend tests run from the host against the Compose PostgreSQL (`docker compose up -d db`, port 5432), because the Docker image does not install development requirements: `pytest` from `backend/`.

**Test database isolation.** `tests/conftest.py` sets `DATABASE_URL` to `TEST_DATABASE_URL` (default: the development URL with the database name `kiola_test` and the host `localhost`) before any `app` import, because `app.db.session` reads it at import. It aborts unless the database name ends with `_test`, so tests can never touch development data. A session fixture creates `kiola_test` if missing (an `AUTOCOMMIT` connection to `postgres`) and runs `alembic upgrade head` on it, which also exercises the new migration (`downgrade -1` and `upgrade head` once as a smoke test).

- **Per-test rollback.** A fixture opens a connection, begins an outer transaction and binds a `Session(join_transaction_mode="create_savepoint")`, so the `commit()` and `rollback()` calls inside the services only release or roll back savepoints. The outer transaction is rolled back at teardown. Hypothesis tests open the same context manager inside the test body (once per example), not as a function-scoped fixture.
- **API and webhook tests** override `get_db` with that session, so the in-process webhook call sees the test's uncommitted data. `app.dependency_overrides` is cleared afterwards.
- **Concurrency tests** (`@pytest.mark.concurrency`: duplicate deliveries from two sessions, `SKIP LOCKED`, the advisory lock) need real commits. They use their own sessions and `TRUNCATE ... CASCADE` the test database afterwards.
- Settings come from environment variables per test (`monkeypatch`): `SMS_GATEWAY`, `SMS_WEBHOOK_SIGNING_SECRET`. Statement counts use a `before_cursor_execute` listener on the test engine.

**Property tests** (Hypothesis, `max_examples=100`, `deadline=None`) cover Properties 1 to 17. Each carries the tag `Feature: test-kit, Property N: <title>`. Pure properties (1, 2, 3) and the formatting and validation part of Property 12 need no database. The others, including the `ensure_test_kit` part of Property 12, use generated institutions, groups, contacts and message histories on the rollback session.

**No mocks for the gateway.** `VirtualGateway` is deterministic and needs no network, so tests use it directly. Only the error path of Property 17 uses a small scripted gateway that raises `GatewayError` for chosen destinations and records its calls. `pytest-mock` patches `celery_app.send_task` to check dispatch (Requirement 2.1) and the service in the 500 case (Requirement 4.5).

**Example tests** cover: factory returns `VirtualGateway` for `virtual`; `.env.example` keys; the webhook is not under `/api/v1` and needs no JWT; the 500 envelope; the ensure response shape and `local` values; the script with and without an id (oldest active member as `created_by`); the Envelope keys on every route; an operator and a missing token get the 401 `permission` envelope on the three Test Kit routes; the migration upgrade and downgrade.

**Frontend** has no test runner and is verified manually with the demo flow: sign in as `admin` and open Mensagens > Testar; send to "Group Test 1" and see the message on phones 1 to 3 within 3 s; reply from phone 2 and see it under "Test 2" in the operator view; open phone 3 through the chain and confirm phone 3 has no "Abrir outro"; switch to "Group Test 2" and confirm only phone 1 has a thread for it; check the layout below `md` (one column), from `md` to below `xl` (two-column phones grid under the operator view) and from `xl` (operator view and phones side by side); check `/api/messaging/webhooks/sms/inbound` answers 404; sign in as `operator` and confirm `Mensagens` has no `Testar` link and the Test Kit endpoints answer 401 with `local: "permission"`.
