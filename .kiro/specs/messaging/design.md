# Design Document

## Overview

The `messaging` backend module (`backend/app/modules/messaging/`) adds groups, contacts, broadcasts, conversations and messages. A **Conversation** exists once per `(contact, group)` and holds many **Messages**. Its status (`solved` or `unsolved`) tells operators which threads need attention. Every row is scoped by `institution_id`, taken from the caller's JWT.

The module follows the existing layout (`enums.py`, `models.py`, `schemas.py`, `service.py`, `router.py`) and is registered in `app/api_router.py`. SMS sending, the Africa's Talking webhook, the AI/RAG flow and the frontend are out of scope. The service layer exposes the functions they will call (inbound recording, delivery reports, status changes).

## Architecture

Three layers, as in the other modules: `router.py` (JWT identity, envelope mapping), `service.py` (business rules, queries, transactions) and `models.py` (SQLAlchemy). Routers never query the database. The service receives `institution_id` from the caller's JWT, never from the request. Inbound SMS, delivery reports and the AI flow call the same service layer later, without a router of their own.

```mermaid
flowchart LR
    Client[Member: admin or operator] --> Router[router.py /messaging]
    Router --> Service[service.py]
    Service --> DB[(PostgreSQL)]
    Webhook[Africa's Talking webhook - later] --> Service
    AI[Celery AI task - later] --> Service
```

## Enums

Defined in `enums.py` as `str, enum.Enum`, stored as VARCHAR with `Enum(X, native_enum=False, length=20)`. Like the other modules, the database stores the member **name** (`'ACTIVE'`), so SQL conditions use upper case.

| Enum                 | Members                                  |
| -------------------- | ---------------------------------------- |
| `GroupStatus`        | `ACTIVE`, `INACTIVE`                     |
| `ConversationStatus` | `SOLVED`, `UNSOLVED`                     |
| `MessageDirection`   | `INBOUND`, `OUTBOUND`                    |
| `SenderType`         | `CONTACT`, `PERSON`, `AI`                |
| `DeliveryStatus`     | `PENDING`, `SENT`, `DELIVERED`, `FAILED` |

`GroupMember` and `Contact` use a boolean `is_active`, as required by Requirements 3.5 and 4.5.

## Data Models

Primary keys use `UUIDPrimaryKeyMixin`. `TimestampMixin` adds `created_at` and `updated_at`, `CreatedAtMixin` only `created_at`. All FKs are `UUID(as_uuid=True)`.

### `groups` (`Group`: `UUIDPrimaryKeyMixin`, `TimestampMixin`)

| Column                     | Type         | Null | Notes                           |
| -------------------------- | ------------ | ---- | ------------------------------- |
| `id`                       | UUID         | no   | PK                              |
| `institution_id`           | UUID         | no   | FK `institutions.id`            |
| `name`                     | VARCHAR(255) | no   |                                 |
| `description`              | TEXT         | yes  |                                 |
| `status`                   | VARCHAR(20)  | no   | `GroupStatus`, default `ACTIVE` |
| `created_by`               | UUID         | no   | FK `users.id`                   |
| `created_at`, `updated_at` | timestamptz  | no   | server default `now()`          |

- Unique index `uq_groups_institution_lower_name` on `(institution_id, lower(name))` (case-insensitive name per institution, Req 2.3).
- Unique constraint `uq_groups_id_institution` on `(id, institution_id)` (target of composite FKs, see `conversations`).
- Index `ix_groups_institution_status_name` on `(institution_id, status, name)`.

### `contacts` (`Contact`: `UUIDPrimaryKeyMixin`, `TimestampMixin`)

| Column                     | Type         | Null | Notes                                         |
| -------------------------- | ------------ | ---- | --------------------------------------------- |
| `id`                       | UUID         | no   | PK                                            |
| `institution_id`           | UUID         | no   | FK `institutions.id`                          |
| `phone`                    | VARCHAR(16)  | no   | E.164: `+` and 8 to 15 digits                 |
| `full_name`                | VARCHAR(255) | yes  |                                               |
| `notes`                    | TEXT         | yes  |                                               |
| `is_active`                | BOOLEAN      | no   | server default `true`                         |
| `opted_out_at`             | timestamptz  | yes  | set by STOP, applies to the whole institution |
| `created_by`               | UUID         | no   | FK `users.id`                                 |
| `created_at`, `updated_at` | timestamptz  | no   | server default `now()`                        |

- Unique constraint `uq_contacts_institution_phone` on `(institution_id, phone)`.
- Unique constraint `uq_contacts_id_institution` on `(id, institution_id)`.
- Index `ix_contacts_phone` on `(phone)`: inbound SMS resolution has only the phone number, not the institution.
- GIN trigram indexes `ix_contacts_full_name_trgm` and `ix_contacts_phone_trgm` for the `search` filter (same technique as `ix_users_full_name_trgm`).

### `group_members` (`GroupMember`: `UUIDPrimaryKeyMixin`)

| Column       | Type        | Null | Notes                  |
| ------------ | ----------- | ---- | ---------------------- |
| `id`         | UUID        | no   | PK                     |
| `group_id`   | UUID        | no   | FK `groups.id`         |
| `contact_id` | UUID        | no   | FK `contacts.id`       |
| `is_active`  | BOOLEAN     | no   | server default `true`  |
| `joined_at`  | timestamptz | no   | server default `now()` |

- Unique constraint `uq_group_members_group_contact` on `(group_id, contact_id)`. Its leading column also serves the "members of a group" queries.
- Index `ix_group_members_contact_active_joined` on `(contact_id, is_active, joined_at)` for the inbound fallback.
- Same-institution consistency is enforced by the service, which only accepts contacts loaded with the caller's `institution_id` and a group loaded the same way.

### `broadcasts` (`Broadcast`: `UUIDPrimaryKeyMixin`, `TimestampMixin`)

| Column                     | Type        | Null | Notes                                                 |
| -------------------------- | ----------- | ---- | ----------------------------------------------------- |
| `id`                       | UUID        | no   | PK                                                    |
| `institution_id`           | UUID        | no   | FK `institutions.id`                                  |
| `group_id`                 | UUID        | no   | composite FK `(group_id, institution_id)` -> `groups` |
| `body`                     | TEXT        | no   |                                                       |
| `sent_by`                  | UUID        | no   | FK `users.id`                                         |
| `recipient_count`          | INTEGER     | no   | server default `0`; set once to the messages created  |
| `sent_count`               | INTEGER     | no   | server default `0`                                    |
| `delivered_count`          | INTEGER     | no   | server default `0`                                    |
| `failed_count`             | INTEGER     | no   | server default `0`                                    |
| `created_at`, `updated_at` | timestamptz | no   | server default `now()`                                |

- Index `ix_broadcasts_institution_created` on `(institution_id, created_at DESC)`.
- Index `ix_broadcasts_group_id` on `(group_id)`.

### `conversations` (`Conversation`: `UUIDPrimaryKeyMixin`, `TimestampMixin`)

| Column                     | Type        | Null | Notes                                                                             |
| -------------------------- | ----------- | ---- | --------------------------------------------------------------------------------- |
| `id`                       | UUID        | no   | PK                                                                                |
| `institution_id`           | UUID        | no   | FK `institutions.id`                                                              |
| `contact_id`               | UUID        | no   | composite FK `(contact_id, institution_id)` -> `contacts`                         |
| `group_id`                 | UUID        | no   | composite FK `(group_id, institution_id)` -> `groups`                             |
| `status`                   | VARCHAR(20) | no   | `ConversationStatus`, default `SOLVED`                                            |
| `assigned_user_id`         | UUID        | yes  | FK `users.id`                                                                     |
| `last_message_at`          | timestamptz | no   | server default `now()`; a conversation is created together with its first message |
| `created_at`, `updated_at` | timestamptz | no   | server default `now()`                                                            |

- Unique constraint `uq_conversations_contact_group` on `(contact_id, group_id)` (Req 5.2).
- Index `ix_conversations_institution_status_last` on `(institution_id, status, last_message_at)` (Req 11.5).
- Index `ix_conversations_group_id` on `(group_id)`.
- The two composite FKs make the database reject a Conversation whose Contact, Group and `institution_id` differ (Req 5.5). `Conversation.contact` and `Conversation.group` are `viewonly=True` relationships because both FKs share `institution_id`. Rows are written with ids by the service, so nothing needs to be written through them.

### `messages` (`Message`: `UUIDPrimaryKeyMixin`, `CreatedAtMixin`)

| Column                | Type         | Null | Notes                                                         |
| --------------------- | ------------ | ---- | ------------------------------------------------------------- |
| `id`                  | UUID         | no   | PK                                                            |
| `conversation_id`     | UUID         | no   | FK `conversations.id`                                         |
| `direction`           | VARCHAR(20)  | no   | `MessageDirection`                                            |
| `sender_type`         | VARCHAR(20)  | no   | `SenderType`                                                  |
| `sender_user_id`      | UUID         | yes  | FK `users.id`; only for `PERSON`                              |
| `body`                | TEXT         | no   |                                                               |
| `broadcast_id`        | UUID         | yes  | FK `broadcasts.id`                                            |
| `provider_message_id` | VARCHAR(100) | yes  | Africa's Talking message id                                   |
| `delivery_status`     | VARCHAR(20)  | yes  | `DeliveryStatus`; null for inbound messages                   |
| `error`               | VARCHAR(255) | yes  | failure reason from the delivery report                       |
| `created_at`          | timestamptz  | no   | server default `now()`; the service always sets it explicitly |

- Index `ix_messages_conversation_created` on `(conversation_id, created_at)` (Req 11.6).
- Index `ix_messages_provider_message_id` on `(provider_message_id)` (Req 11.6).
- Index `ix_messages_broadcast_id` on `(broadcast_id)`.
- Check `ck_messages_sender_user`: `(sender_type = 'PERSON') = (sender_user_id IS NOT NULL)` (Req 6.2, 6.3).
- Check `ck_messages_inbound_sender`: `(direction = 'INBOUND') = (sender_type = 'CONTACT')`. This covers Req 6.4. The converse (a `CONTACT` message is always inbound) is added because a contact cannot send an outbound SMS.
- There is no `sender_name` column (Req 6.6).

### ER diagram

```mermaid
erDiagram
    institutions ||--o{ groups : owns
    institutions ||--o{ contacts : owns
    institutions ||--o{ conversations : scopes
    institutions ||--o{ broadcasts : scopes
    users ||--o{ groups : created_by
    users ||--o{ contacts : created_by
    users ||--o{ broadcasts : sent_by
    users ||--o{ conversations : assigned_user_id
    users ||--o{ messages : sender_user_id
    groups ||--o{ group_members : has
    contacts ||--o{ group_members : joins
    groups ||--o{ conversations : "group_id"
    contacts ||--o{ conversations : "contact_id"
    groups ||--o{ broadcasts : receives
    conversations ||--o{ messages : holds
    broadcasts ||--o{ messages : "broadcast_id"

    groups {
        uuid id PK
        uuid institution_id FK
        varchar name
        varchar status
        uuid created_by FK
    }
    contacts {
        uuid id PK
        uuid institution_id FK
        varchar phone
        bool is_active
        timestamptz opted_out_at
    }
    group_members {
        uuid id PK
        uuid group_id FK
        uuid contact_id FK
        bool is_active
        timestamptz joined_at
    }
    conversations {
        uuid id PK
        uuid institution_id FK
        uuid contact_id FK
        uuid group_id FK
        varchar status
        uuid assigned_user_id FK
        timestamptz last_message_at
    }
    messages {
        uuid id PK
        uuid conversation_id FK
        varchar direction
        varchar sender_type
        uuid sender_user_id FK
        uuid broadcast_id FK
        varchar provider_message_id
        varchar delivery_status
    }
    broadcasts {
        uuid id PK
        uuid institution_id FK
        uuid group_id FK
        uuid sent_by FK
        int recipient_count
        int sent_count
        int delivered_count
        int failed_count
    }
```

### Model conventions

`models.py` uses `Mapped[]` typing and `Enum(X, native_enum=False, length=N)`. `User` and `Institution` are imported under `TYPE_CHECKING`, as in `institutions/models.py`. No relationship is added to the `User` or `Institution` models, so those modules stay untouched. Relationships: `Group.members`, `GroupMember.contact` and `.group`, `Conversation.contact`, `.group`, `.assigned_user` and `.messages` (ordered by `created_at, id`), `Message.conversation`, `.sender_user` and `.broadcast`, `Broadcast.group` and `.sender`.

## Components and Interfaces

### Security

`Security.permission(...)` accepts a single role, but this module allows both `admin` and `operator`. All routes therefore use a new dependency in `app/core/jwt.py`:

```python
def get_member_identity(identity: CallerIdentity = Depends(get_caller_identity)) -> CallerIdentity:
    """Return the caller's identity if the role is admin or operator. Raises the standard 401 envelope."""
    if identity.role not in INSTITUTION_ROLES or identity.institution_id is None:
        raise HTTPException(401, detail={"success": False, "message": "Unauthorised access.", "local": "permission"})
    return identity
```

`admin_major`, a missing token and an invalid token get the standard 401 with `local: "permission"`. As in the existing routers, the JWT is trusted until it expires (login already blocks inactive memberships). `identity.institution_id` and `identity.user_id` feed every service call, so no route accepts an institution id from the client.

### Router (`router.py`, prefix `/messaging`)

| Method and path                                          | Service function          | `local`               |
| -------------------------------------------------------- | ------------------------- | --------------------- |
| `POST /groups`                                           | `create_group`            | `group_create`        |
| `GET /groups?status=`                                    | `list_groups`             | `group_list`          |
| `PATCH /groups/{group_id}`                               | `update_group`            | `group_update`        |
| `PATCH /groups/{group_id}/deactivate`                    | `deactivate_group`        | `group_deactivate`    |
| `PATCH /groups/{group_id}/reactivate`                    | `reactivate_group`        | `group_reactivate`    |
| `POST /groups/{group_id}/members`                        | `add_group_members`       | `group_member_add`    |
| `GET /groups/{group_id}/members`                         | `list_group_members`      | `group_member_list`   |
| `DELETE /groups/{group_id}/members/{contact_id}`         | `remove_group_member`     | `group_member_remove` |
| `POST /contacts`                                         | `create_contact`          | `contact_create`      |
| `GET /contacts?group_id=&is_active=&search=`             | `list_contacts`           | `contact_list`        |
| `PATCH /contacts/{contact_id}`                           | `update_contact`          | `contact_update`      |
| `POST /broadcasts`                                       | `create_broadcast`        | `broadcast_create`    |
| `GET /broadcasts`                                        | `list_broadcasts`         | `broadcast_list`      |
| `GET /broadcasts/{broadcast_id}`                         | `get_broadcast`           | `broadcast_detail`    |
| `GET /conversations?status=&group_id=&assigned_user_id=` | `list_conversations`      | `conversation_list`   |
| `GET /conversations/{conversation_id}`                   | `get_conversation`        | `conversation_detail` |
| `PATCH /conversations/{conversation_id}/status`          | `set_conversation_status` | `conversation_status` |
| `PATCH /conversations/{conversation_id}/assign`          | `assign_conversation`     | `conversation_assign` |
| `POST /conversations/{conversation_id}/messages`         | `reply_to_conversation`   | `message_reply`       |
| `GET /messages?direction=&conversation_id=&group_id=`    | `list_messages`           | `message_list`        |

There is no `DELETE /groups/{id}` route (Req 2.10). Path ids are plain `str` and are parsed in the service, so an invalid UUID returns the envelope "not found" message instead of a 422. List routes use `pagination_params` and return `pagination` from `build_page`. Each route catches the service errors listed under Error Handling and returns the envelope. Unexpected exceptions return `"Something went wrong: <detail>"` with the route's `local`, as the other modules do.

### Service (`service.py`)

All functions take `db: Session` and the caller's `institution_id` first.

- **Groups**: `create_group`, `list_groups`, `update_group`, `deactivate_group` and `reactivate_group` (one `_change_group_status` helper with `SELECT ... FOR UPDATE`).
- **Contacts**: `create_contact`, `list_contacts`, `update_contact`, `opt_out_contact` (shared by STOP handling).
- **Members**: `add_group_members`, `remove_group_member`, `list_group_members`.
- **Broadcasts**: `create_broadcast`, `list_broadcasts`, `get_broadcast`, `apply_delivery_report(db, provider_message_id, status, error)`.
- **Conversations**: `get_or_create_conversations(db, institution_id, group_id, contact_ids)`, `list_conversations`, `get_conversation`, `set_conversation_status`, `assign_conversation`, `reply_to_conversation`, `list_messages`.
- **Inbound**: `record_inbound_message(db, phone, body, provider_message_id=None)`. It has no `institution_id` argument, because it is resolved from the phone number.

Input checks (trim, blank, E.164, body length) live in the service and raise `InvalidInputError`, so invalid input returns the envelope and not a FastAPI 422. Phones must match `^\+[1-9]\d{7,14}$`. The message body must not be blank, with a maximum of 1,600 characters (about ten SMS segments). The limit is a design choice, not a stated requirement.

### Schemas (`schemas.py`)

Each response follows the envelope `{success, message, local, data?, pagination?}`.

- Requests: `GroupCreateRequest(name, description)`, `GroupUpdateRequest(name, description)`, `ContactCreateRequest(phone, full_name, notes)`, `ContactUpdateRequest(full_name, notes, is_active, opted_out_at: None)`. In the update request, the service applies only fields present in `model_fields_set`, so `opted_out_at: null` clears the opt-out and an absent field changes nothing. The remaining requests are `AddMembersRequest(contact_ids: list[str])`, `BroadcastCreateRequest(group_id: str, body)`, `ReplyRequest(body)`, `ConversationStatusRequest(status)` and `AssignRequest(assigned_user_id: str | None)`.
- `GroupResponse`: `id, name, description, status, member_count | None, created_at`.
- `ContactResponse`: `id, phone, full_name, notes, is_active, opted_out_at, created_at`.
- `GroupMemberResponse`: `contact: ContactResponse, is_active, joined_at`.
- `MessageResponse`: `id, conversation_id, direction, sender_type, sender_user_id, sender_name, body, broadcast_id, provider_message_id, delivery_status, error, created_at`.
- `ConversationResponse`: `id, status, group_id, group_name, contact: ContactResponse, assigned_user_id, last_message_at, last_message_preview`. `ConversationDetailResponse` adds `messages: list[MessageResponse]`.
- `BroadcastResponse`: `id, group_id, group_name, body, sent_by, sender_name, recipient_count, sent_count, delivered_count, failed_count, created_at`. The detail response adds a page of `MessageResponse` and its own `pagination`.
- List envelopes (`GroupListResponse`, `ContactListResponse`, ...) carry `data` and `pagination`. Detail envelopes (`GroupDetailResponse`, ...) carry one `data` object.

**Derived `sender_name`** is computed in the router helper `_to_message_response(message)`, in the same way as `_to_institution_response` in the admin router, and is never stored:

```python
def _sender_name(message: Message) -> str:
    if message.sender_type is SenderType.PERSON:
        return message.sender_user.full_name
    if message.sender_type is SenderType.AI:
        return "Kiola"
    contact = message.conversation.contact
    return contact.full_name or contact.phone
```

The queries below load `sender_user` and `conversation.contact` together with the messages, so the helper never triggers a lazy load.

## Query Strategy (no N+1)

| Operation            | Strategy                                                                                                                                                                                                                        |
| -------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `list_groups`        | One query. `member_count` is a correlated scalar subquery (`count(group_members.id)` where `is_active`), so pagination needs no `GROUP BY`. Ordered by `name, id`.                                                              |
| `list_contacts`      | One query. `group_id` filter is an `EXISTS` on active `group_members`. `search` uses `ILIKE` on name and phone with `%`, `_` and `\` escaped, served by the trigram indexes. Ordered by `full_name NULLS LAST, id`.             |
| `list_group_members` | One query: `GroupMember` joined to `Contact` with `contains_eager(GroupMember.contact)`.                                                                                                                                        |
| `add_group_members`  | Query 1 loads the group. Query 2 loads the requested contacts with `id IN (...) AND institution_id = :inst` and compares counts. Query 3 is one `INSERT ... ON CONFLICT (group_id, contact_id) DO UPDATE SET is_active = true`. |
| `create_broadcast`   | Constant number of statements, whatever the group size (see below).                                                                                                                                                             |
| `list_broadcasts`    | One query with `joinedload(Broadcast.group)` and `joinedload(Broadcast.sender)`, ordered by `created_at DESC, id DESC`.                                                                                                         |
| `get_broadcast`      | Query 1: the broadcast with `joinedload` group and sender. Query 2: one page of messages with `contains_eager` conversation and contact, filtered by `broadcast_id`.                                                            |
| `list_conversations` | One query: `Conversation` joined to `Contact` and `Group` with `contains_eager`, plus the preview as a correlated scalar subquery (`left(body, 120)` of the newest message, using `ix_messages_conversation_created`).          |
| `get_conversation`   | One query: `joinedload` contact, group and assigned user, plus `joinedload(Conversation.messages).joinedload(Message.sender_user)`. The collection is ordered by `created_at, id`. Only the messages multiply the rows.         |
| `list_messages`      | One query: `Message` joined to `Conversation` (institution filter) and `Contact`, `contains_eager` on both, `joinedload(Message.sender_user)`, ordered by `created_at DESC, id DESC`.                                           |

### `create_broadcast`

One transaction, a fixed number of statements, rolled back on any failure:

1. Load the group with `with_for_update(read=True, of=Group)` (`FOR SHARE`). A concurrent deactivation waits, and concurrent broadcasts to the same group do not block each other.
2. Select eligible contact ids: `group_members JOIN contacts` where `gm.group_id = :g AND gm.is_active AND contacts.is_active AND contacts.opted_out_at IS NULL AND contacts.institution_id = :inst`. If empty, raise `NoEligibleRecipientsError`.
3. One `INSERT ... ON CONFLICT (contact_id, group_id) DO NOTHING` creates the missing conversations.
4. One `SELECT contact_id, id FROM conversations WHERE group_id = :g AND contact_id IN (...)` maps contacts to conversations.
5. Insert the `Broadcast` with `recipient_count = len(recipients)` and flush for its id.
6. One bulk `insert(Message)` (executemany with SQLAlchemy's batched insert) writes the outbound messages. All use one Python timestamp `now` as `created_at`, with `sender_type = PERSON`, `delivery_status = PENDING` and `broadcast_id`.
7. One `UPDATE conversations SET last_message_at = GREATEST(last_message_at, :now) WHERE id IN (...)`.
8. Commit.

## Inbound-SMS Resolution

`record_inbound_message(db, phone, body, provider_message_id)` finds the conversation from the phone number alone, in at most five statements, whatever the history size:

1. **Latest outbound**: select `Message.conversation_id` from `messages JOIN conversations JOIN contacts` where `contacts.phone = :phone AND direction = 'OUTBOUND'`, ordered by `messages.created_at DESC, messages.id DESC LIMIT 1`. The conversation of that message is, by definition, the one for the group of the most recent outbound message (Req 8.1).
2. **Fallback**: if step 1 finds nothing, select `(group_members.group_id, contacts.id, contacts.institution_id)` for `contacts.phone = :phone AND group_members.is_active`, ordered by `joined_at DESC, group_members.id DESC LIMIT 1`. Then call `get_or_create_conversations` for that pair (Req 8.2).
3. If neither exists, raise `NoConversationForPhoneError` and store nothing (Req 8.3).
4. Lock the conversation (`FOR UPDATE`, `joinedload` contact), insert the inbound `Message` (`direction INBOUND`, `sender_type CONTACT`, `delivery_status` null) and set `last_message_at`. The status is not touched (Req 8.4).
5. If the normalised body (trimmed, case-folded, trailing punctuation removed) is in `STOP_KEYWORDS = {"stop", "stopall", "unsubscribe"}`, call `opt_out_contact`, which sets `opted_out_at = now()` when it is null (Req 8.5). The keyword set is one constant and is easy to extend.

The phone is validated as E.164 first, so an invalid number follows step 3.

## Status Rules

**Conversation status.** A conversation starts `SOLVED` and any value can be set at any time. Setting the current value succeeds without change. The service function `set_conversation_status(db, institution_id, conversation_id, status)` is used by the Member route and later by the AI flow. It locks the row (`with_for_update(of=Conversation)`), updates, commits and rolls back on failure.

| Event                                  | Resulting status    |
| -------------------------------------- | ------------------- |
| First message creates the conversation | `solved`            |
| Inbound message from the contact       | unchanged           |
| Operator reply                         | unchanged           |
| Member calls `PATCH .../status`        | the given value     |
| AI escalates to an operator            | `unsolved`          |
| AI says it was already forwarded       | unchanged (no call) |
| AI resolves the question               | `solved`            |

**Group status.**

| Service            | From       | To         |
| ------------------ | ---------- | ---------- |
| `deactivate_group` | `ACTIVE`   | `INACTIVE` |
| `reactivate_group` | `INACTIVE` | `ACTIVE`   |

Any other transition raises `InvalidGroupStatusError` and changes nothing.

**Delivery status.** `apply_delivery_report` locks the message by `provider_message_id` (`FOR UPDATE`) and accepts only `PENDING -> SENT`, `PENDING -> DELIVERED`, `PENDING -> FAILED`, `SENT -> DELIVERED` and `SENT -> FAILED`. Any other report (repeated or out of order) succeeds as a no-op, so redelivered reports are idempotent. Each status contributes to the broadcast counters as `(sent, delivered, failed)`: `PENDING (0,0,0)`, `SENT (1,0,0)`, `DELIVERED (1,1,0)`, `FAILED (0,0,1)`. The broadcast row is updated with one atomic `UPDATE ... SET sent_count = sent_count + :ds, ...` using the difference between the new and old contribution. The counters therefore always equal the sum of the contributions of the broadcast's messages.

## Future AI Integration

`Conversation.institution_id` and `Conversation.group_id` are the retrieval scope. After `record_inbound_message` returns the conversation and message, a Celery task (out of scope here) will:

1. Load the conversation history from `messages` ordered by `(conversation_id, created_at)`, using `ix_messages_conversation_created`.
2. Query the document chunks (pgvector) with `institution_id = conversation.institution_id`, and narrow by `conversation.group_id` where documents are linked to a group. This prevents cross-tenant leakage.
3. Store the answer as an outbound `Message` with `sender_type = AI`, `sender_user_id` null and `delivery_status = PENDING`. `sender_name` then resolves to "Kiola".
4. Call `set_conversation_status` with `UNSOLVED` (escalation) or `SOLVED` (resolved), or make no call when it only repeats that the question was forwarded.

No schema change is needed for this.

## Design Decisions

- **One Conversation per `(contact, group)`.** The same citizen can be in several groups (campaigns). A reply must keep the context of the campaign that triggered it, and the AI retrieves documents by `group_id`. A thread per contact would mix campaigns, and a thread per broadcast would split one dialogue into many. The unique constraint makes get-or-create safe under concurrency (`ON CONFLICT DO NOTHING`).
- **`sender_type` is `contact`, `person` or `ai`.** Three senders need three behaviours: `sender_user_id` is only set for `person`, the AI has no user row, and the contact is identified by the conversation. A boolean "is_ai" or a nullable user id alone could not tell a contact from an AI message. The check constraints keep the combinations valid in the database.
- **Contact is unique per institution and linked by `GroupMember`.** The same phone can belong to two institutions without leaking data between them. Inside an institution one Contact row carries `is_active`, `opted_out_at` and notes once, and groups only reference it. Opt-out therefore applies to every group of the institution, and removing a contact from a group (`GroupMember.is_active = false`) keeps its conversation history.
- **Status lives on the conversation.** Operators work on the thread, not on single messages, and the AI changes the state of the whole question. One column with the index `(institution_id, status, last_message_at)` gives the "unsolved" list in one indexed query.
- **Composite FKs for tenant consistency.** `(id, institution_id)` unique constraints on `groups` and `contacts` let `conversations` and `broadcasts` reject mismatched institutions in the database (Req 5.5), in addition to the service filters.
- **`messages` has no `institution_id`.** The institution comes from the conversation. This avoids a column that could disagree with it, and costs one join in `list_messages`.
- **Inbound routing by phone only.** Without a shared shortcode per institution, the latest outbound message wins across institutions. If a citizen replies to an older campaign, the reply lands in the most recent conversation. A dedicated number per institution would remove this ambiguity later.
- **Inbound and delivery reports have no route.** They are service functions for the future Africa's Talking webhook and Celery tasks, because the requirements define no route for them.
- **`provider_message_id` has a plain index.** The requirement asks for an index, and a unique one could fail on a gateway that repeats ids.
- **Business identifiers parsed in the service.** As in `admin`, ids and inputs are validated in the service so errors use the envelope.

## Error Handling

Service exceptions are mapped by the router to the envelope with `success: false` and the route's `local`. Authorisation failures return the standard 401 with `local: "permission"`.

| Exception                     | Message                                                                                        |
| ----------------------------- | ---------------------------------------------------------------------------------------------- |
| `GroupNotFoundError`          | `Group not found!`                                                                             |
| `ContactNotFoundError`        | `Contact not found!` (also for any foreign or unknown id in `contact_ids`, with nothing added) |
| `ConversationNotFoundError`   | `Conversation not found!`                                                                      |
| `BroadcastNotFoundError`      | `Broadcast not found!`                                                                         |
| `MessageNotFoundError`        | `Message not found!` (delivery report)                                                         |
| `DuplicateGroupNameError`     | `A group with this name already exists.`                                                       |
| `DuplicateContactError`       | `A contact with this phone number already exists.`                                             |
| `InvalidInputError`           | The failed rule, e.g. `Phone must be in E.164 format.`                                         |
| `InvalidGroupStatusError`     | `Group cannot be <deactivated/reactivated> from its current status.`                           |
| `GroupInactiveError`          | `Group is inactive.`                                                                           |
| `NoEligibleRecipientsError`   | `The group has no eligible recipients.`                                                        |
| `ContactNotMessageableError`  | `Contact is inactive or has opted out.`                                                        |
| `AssigneeNotMemberError`      | `User is not a member of this institution.`                                                    |
| `NoConversationForPhoneError` | `No conversation found for this phone number.`                                                 |

Duplicate checks run before the insert, and the unique indexes catch the race: an `IntegrityError` on `uq_groups_institution_lower_name` or `uq_contacts_institution_phone` is converted to the same duplicate error after a rollback. Every write service commits on success and calls `db.rollback()` before raising, so a failed broadcast leaves no broadcast, conversation or message behind.

## Alembic Migration Plan

One revision, `create messaging tables`, hand-reviewed after autogenerate (autogenerate does not render the functional index, trigram indexes or check constraints reliably). It follows `d4f1a8b6c2e9` (`down_revision = 'd4f1a8b6c2e9'`). The new revision id is generated by `alembic revision`.

`upgrade()`:

1. `CREATE EXTENSION IF NOT EXISTS pg_trgm` (idempotent, already created by `c3a9d5e17f42`).
2. `groups`, then its unique constraint `(id, institution_id)`, the unique index on `(institution_id, lower(name))` (`sa.text('lower(name)')`) and the status index.
3. `contacts`, with `uq_contacts_institution_phone`, `uq_contacts_id_institution`, `ix_contacts_phone` and the two GIN trigram indexes (`gin_trgm_ops`).
4. `group_members`, with the unique constraint and the `(contact_id, is_active, joined_at)` index.
5. `broadcasts`, with the composite FK to `groups`, the counters (`server_default='0'`) and its two indexes.
6. `conversations`, with both composite FKs, `uq_conversations_contact_group` and the two indexes.
7. `messages`, with its three indexes and the two check constraints.

Enum columns use `sa.Enum('ACTIVE', 'INACTIVE', name='groupstatus', native_enum=False, length=20)`, which creates VARCHAR(20) with no Postgres enum type, like the earlier migrations. Timestamps use `server_default=sa.text('now()')`.

`downgrade()` drops the tables in reverse order (`messages`, `conversations`, `broadcasts`, `group_members`, `contacts`, `groups`), dropping the named indexes first. It does not drop `pg_trgm`, which `c3a9d5e17f42` depends on. A round trip `upgrade head`, `downgrade -1`, `upgrade head` on a scratch database validates it.

## Correctness Properties

_A property is a characteristic or behavior that should hold true across all valid executions of a system-essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees._

### Property 1: Tenant isolation

For any two institutions A and B with arbitrary groups, contacts, conversations, messages and broadcasts, and any service call made as A, no row of B is returned, and any lookup by an id of B, by an unknown id or by a string that is not a UUID fails with the "<Entity> not found!" error.

**Validates: Requirements 1.1, 1.3, 1.4**

### Property 2: Pagination partitions the ordered set

For any set of rows and any `page_size`, the pages of a list route are disjoint, each page has at most `page_size` rows, `has_next` is true exactly when a later page exists, and concatenating the pages gives the documented order (name for groups and contacts, `created_at` descending for broadcasts and messages, `last_message_at` descending for conversations).

**Validates: Requirements 1.6, 2.4, 3.6, 7.9, 9.1, 10.1**

### Property 3: Group names are unique per institution, ignoring case

For any group name and any change of its letter case, creating or renaming a second group of the same institution to it is rejected and the number of groups is unchanged, while the same name in another institution is accepted.

**Validates: Requirements 2.1, 2.3, 2.6**

### Property 4: Group status transitions

For any group status and any action in {deactivate, reactivate}, the result follows the transition table (`ACTIVE -> INACTIVE`, `INACTIVE -> ACTIVE`). Every other combination is rejected and the status is unchanged.

**Validates: Requirements 2.7, 2.8, 2.9**

### Property 5: Phone validation

For any string, `create_contact` accepts the phone if and only if it matches `^\+[1-9]\d{7,14}$`, stores it unchanged, and creates nothing otherwise.

**Validates: Requirements 3.1, 3.2, 3.3**

### Property 6: Contact phone is unique per institution

For any phone and any institution, creating a second contact with that phone in the same institution is rejected, while the same phone in a different institution is accepted.

**Validates: Requirements 3.4**

### Property 7: List filters return exactly the matching rows

For any data set and any combination of filters (`status` of groups and conversations, `group_id`, `is_active` and `search` of contacts, `group_id` and `assigned_user_id` of conversations, `direction`, `conversation_id` and `group_id` of messages), the returned rows equal the rows that a plain in-memory filter of the same data selects.

**Validates: Requirements 2.5, 3.6, 9.2, 9.3, 10.2, 10.3**

### Property 8: Adding members is idempotent and atomic

For any set of contact ids of the group's institution, adding them twice gives the same members as adding them once, and a previously inactive member becomes active. For any request containing at least one id that is unknown or belongs to another institution, no member is added.

**Validates: Requirements 4.1, 4.2, 4.3**

### Property 9: Removing a member keeps the conversation

For any member with a conversation, removing the member sets `is_active` to false and leaves the Conversation and all its Messages unchanged.

**Validates: Requirements 4.6**

### Property 10: Get-or-create conversation is idempotent

For any contact and group of one institution, calling get-or-create any number of times yields exactly one Conversation, always with the same id.

**Validates: Requirements 5.3**

### Property 11: `last_message_at` follows the newest message

For any sequence of messages added to a conversation (broadcast, reply or inbound), `last_message_at` equals the maximum `created_at` of its messages.

**Validates: Requirements 5.4, 10.4**

### Property 12: Conversations are consistent with their institution

For any contact, group and `institution_id` that do not all belong to the same institution, inserting the Conversation is rejected.

**Validates: Requirements 5.5**

### Property 13: Message sender invariant

For any combination of `direction`, `sender_type` and presence of `sender_user_id`, a Message is accepted if and only if `sender_user_id` is present exactly when `sender_type` is `PERSON`, and the direction is `INBOUND` exactly when `sender_type` is `CONTACT`.

**Validates: Requirements 6.2, 6.3, 6.4**

### Property 14: Derived sender name

For any Message, `sender_name` equals the sender user's `full_name` for `PERSON`, "Kiola" for `AI`, and the contact's `full_name`, or its phone when it has no name, for `CONTACT`.

**Validates: Requirements 6.5**

### Property 15: Broadcast reaches exactly the eligible members

For any group with members whose group membership, contact `is_active` and `opted_out_at` vary, a broadcast creates one outbound `PERSON` Message with `PENDING` status per member that is active and whose contact is active and not opted out, and no other Message. Each recipient ends with exactly one Conversation for the group (existing ones are reused), and `recipient_count` equals the number of Messages created.

**Validates: Requirements 3.8, 7.1, 7.2, 7.3, 7.4**

### Property 16: Failed broadcasts persist nothing

For any group that is inactive or has no eligible recipient, and for any failure injected during the write, `create_broadcast` creates no Broadcast, Conversation or Message.

**Validates: Requirements 7.5, 7.6, 7.7**

### Property 17: Delivery reports keep counters consistent

For any sequence of delivery reports applied to a broadcast's messages, in any order and with repeats, each message only follows the allowed transitions, and `sent_count`, `delivered_count` and `failed_count` equal the counts derived from the final message statuses. Applying the same report again changes nothing.

**Validates: Requirements 7.8**

### Property 18: Inbound resolution

For any history of outbound messages and group memberships of a phone number, an inbound SMS is stored in the Conversation of the group of the most recent outbound message. When there is no outbound message, it goes to the group of the most recent active membership. When there is neither, nothing is stored and the call fails. The number of SQL statements does not depend on the size of the history.

**Validates: Requirements 8.1, 8.2, 8.3, 8.6**

### Property 19: Inbound storage and STOP

For any conversation status and any inbound body, the stored Message is `INBOUND` from `CONTACT` and the conversation status is unchanged. The contact's `opted_out_at` becomes set if and only if the body is a STOP keyword after trimming, case-folding and removing trailing punctuation.

**Validates: Requirements 8.4, 8.5**

### Property 20: Conversation status rules

For any conversation and any target status, `set_conversation_status` sets exactly that status, an AI escalation results in `UNSOLVED`, an AI resolution results in `SOLVED`, and an "already forwarded" answer leaves the status unchanged.

**Validates: Requirements 9.5, 9.6, 9.7, 9.8**

### Property 21: Assignment requires a member

For any user id, assigning a conversation succeeds if and only if the user is a Member of the same institution (or the id is null, which clears the assignment).

**Validates: Requirements 9.9**

### Property 22: Replies require a messageable contact

For any contact with any `is_active` and `opted_out_at` values, a reply is accepted if and only if the contact is active and not opted out. An accepted reply is stored as an outbound `PERSON` Message from the caller with `PENDING` status.

**Validates: Requirements 10.4, 10.5**

### Property 23: Constant statement count

For any number of groups, contacts, members, conversations or messages, the number of SQL statements executed by `list_groups`, `list_group_members`, `add_group_members`, `list_broadcasts`, `list_conversations`, `get_conversation`, `list_messages` and `create_broadcast` is the same, independent of that number.

**Validates: Requirements 2.4, 4.1, 4.7, 7.2, 7.9, 9.1, 9.4, 10.1**

## Testing Strategy

- **Property tests** (Hypothesis, at least 100 examples each) run the service layer against a test PostgreSQL database inside a rolled-back transaction. Statement counts use a SQLAlchemy `before_cursor_execute` listener. Each test carries the tag `Feature: messaging, Property <n>: <title>`.
- **Example and smoke tests** cover the remaining criteria: route permissions per role (1.2), envelope shape and `local` values (1.5), no group delete route (2.10), module files and router registration (11.1), the Alembic round trip and the schema checks for tables, VARCHAR enums, constraints and indexes (11.2 to 11.7), the absence of a `sender_name` column (6.6), and rollback on an injected failure (7.7, 9.10).
