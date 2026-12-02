# Implementation Plan: Test Kit

## Overview

The plan follows the design order: configuration and test infrastructure, migration, gateway shell, messaging service changes, Celery task, signed webhook, Test Kit service and endpoints, script, then the frontend. Backend paths are relative to `backend/` and frontend paths to `frontend/src/`. Property tests (the design's 17 correctness properties) and unit tests are optional sub-tasks marked with `*`.

## Tasks

- [x] 1. Configuration, dependencies and test infrastructure
  - [x] 1.1 Update settings and dependencies
    - `.env.example`: remove `AT_USERNAME` and `AT_API_KEY`; add `SMS_GATEWAY=virtual` and `SMS_WEBHOOK_SIGNING_SECRET=dev-signing-secret`
    - `requirements-dev.txt`: add `pytest`, `pytest-mock`, `hypothesis`
    - `pytest.ini`: `testpaths = tests` and the `concurrency` marker
    - _Requirements: 1.5_
  - [x] 1.2 Create `tests/conftest.py`
    - Set `DATABASE_URL` from `TEST_DATABASE_URL` (default: development URL with database `kiola_test` on `localhost`) before any `app` import
    - Abort unless the database name ends with `_test` (the `kiola_test` guard)
    - Session fixture: create `kiola_test` if missing, run `alembic upgrade head`
    - Per-test rollback `Session(join_transaction_mode="create_savepoint")`, a reusable context manager for Hypothesis, a `get_db` override and a statement counter (`before_cursor_execute`)
    - _Requirements: 10.2_
  - [ ]* 1.3 Write unit tests for configuration
    - `.env.example` defines the two new keys and no Africa's Talking variable
    - The conftest guard rejects a database name that does not end with `_test`
    - _Requirements: 1.5_

- [x] 2. Alembic migration
  - [x] 2.1 Add `Group.sender_address` and the migration
    - `modules/messaging/models.py`: `sender_address` (`String(16)`, nullable), `uq_groups_sender_address`, `ck_groups_sender_address_e164`; reword the `provider_message_id` comment to "gateway message id"
    - `alembic/versions/a7d2e9c4b318_add_groups_sender_address.py` with `down_revision = "f6c3d8b2a115"`: column, constraints and `group_sender_address_seq` (`START 1 MAXVALUE 9999999 NO CYCLE`); the downgrade drops them all
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 1.6_
  - [ ]* 2.2 Write unit tests for the migration
    - `downgrade -1` then `upgrade head` succeeds; duplicate and non-E.164 addresses are rejected; several `NULL` values coexist
    - _Requirements: 3.1, 3.2, 3.3_

- [x] 3. Gateway shell
  - [x] 3.1 Create the gateway package files
    - `integrations/sms/base.py`: `SmsGateway`, `SendResult(message_id, delivered)`, `GatewayError`, `GatewayConfigurationError`
    - `integrations/sms/virtual.py`: `VirtualGateway`, `new_message_id()` (`VG` + 32 hex)
    - `integrations/sms/factory.py`: `get_gateway()` reads `SMS_GATEWAY` at call time, strips and lower-cases it, supports only `virtual`
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.6_
  - [x] 3.2 Create `integrations/sms/signature.py`
    - `SIGNATURE_HEADER`, `sign_body()` (raises `GatewayConfigurationError` on a blank secret), `verify_signature()` (`hmac.compare_digest` on bytes; false on a blank secret or header)
    - _Requirements: 4.2, 7.6_
  - [ ]* 3.3 Write property test for virtual message ids
    - **Property 1: Virtual message ids**
    - **Validates: Requirements 1.2**
  - [ ]* 3.4 Write property test for unsupported gateway values
    - **Property 2: Unsupported gateway values are rejected**
    - **Validates: Requirements 1.4**
  - [ ]* 3.5 Write property test for the signature
    - **Property 3: Signature round trip and tamper detection**
    - **Validates: Requirements 4.2**
  - [ ]* 3.6 Write unit tests for the factory
    - `virtual` and an unset variable return `VirtualGateway`; the error message names the value
    - _Requirements: 1.3, 1.4_

- [x] 4. Messaging service changes
  - [x] 4.1 Add errors and address helpers to `modules/messaging/service.py`
    - New errors: `InvalidDeviceError`, `UnknownSenderAddressError`, `ReplyNotRecordedError`, `TestKitError`; change `NoConversationForPhoneError` to "No conversation found for this message."
    - `format_sender_address(n)` (`+9991{n:07d}`), `validate_sender_address(value)` (E.164, raises `InvalidInputError`), `SMS_SEND_CHUNK_SIZE = 10`
    - _Requirements: 3.3, 3.4, 5.4, 5.7, 7.4_
  - [x] 4.2 Replace `record_inbound_message`
    - New signature `(db, from_phone, to_address, body, provider_message_id)` with no `group_id`
    - Address rule in one joined query, active membership required to create a conversation; fallback to the latest outbound `(created_at, id)`; otherwise `NoConversationForPhoneError`
    - Lock the conversation `FOR UPDATE`, dedupe by `provider_message_id` and direction, return `duplicate=True` without side effects; insert, set `last_message_at`, apply STOP
    - Remove the previous phone-only lookup and membership fallback
    - _Requirements: 4.3, 4.4, 4.6, 4.7, 5.1, 5.2, 5.3, 5.4, 5.5, 5.6, 5.7, 10.2, 10.3_
  - [x] 4.3 Implement `send_pending_messages(db, gateway, *, broadcast_id=None, message_id=None)`
    - Chunks of 10 with one joined select (`FOR UPDATE SKIP LOCKED OF messages`), eligibility check, `GatewayError` handling, `from_` from `Group.sender_address`
    - `_apply`: one bulk `update(Message)` and one `update(Broadcast)` per chunk using `_COUNTER_CONTRIBUTION`; `DELIVERED` when `SendResult.delivered`, else `SENT`
    - Reword the `apply_delivery_report` docstring to "gateway"
    - _Requirements: 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 1.6, 10.2_
  - [x] 4.4 Add `_dispatch_send` to `create_broadcast` and `reply_to_conversation`
    - After the `_write` block commits: `celery_app.send_task("send_pending_sms_task", kwargs=..., retry=False)` inside `try/except Exception` that logs
    - _Requirements: 2.1_
  - [ ]* 4.5 Write property test for STOP keywords
    - **Property 7: STOP keywords opt the contact out**
    - **Validates: Requirements 4.7**
  - [ ]* 4.6 Write property test for resolution by (from, to)
    - **Property 8: Resolution by (from, to)**
    - **Validates: Requirements 5.1, 5.6, 4.6**
  - [ ]* 4.7 Write property test for the two-groups case
    - **Property 9: Two-groups case**
    - **Validates: Requirements 5.1, 5.2**
  - [ ]* 4.8 Write property test for the fallback
    - **Property 10: Fallback follows the latest outbound message**
    - **Validates: Requirements 5.2**
  - [ ]* 4.9 Write property test for idempotent recording
    - **Property 5: Inbound recording is idempotent**
    - Include a `concurrency` case with two sessions
    - **Validates: Requirements 4.3, 4.7**
  - [ ]* 4.10 Write property test for send chunks and counters
    - **Property 17: Send chunks and counters are consistent**
    - Use a scripted gateway that raises `GatewayError` for chosen destinations
    - **Validates: Requirements 2.2, 2.3, 2.4, 2.5, 2.6, 2.7**
  - [ ]* 4.11 Write unit tests for dispatch
    - With `pytest-mock`: both create paths call `send_task` once after commit; a broker failure is logged and the request still succeeds
    - _Requirements: 2.1_

- [x] 5. Celery task
  - [x] 5.1 Create `workers/sms_tasks.py`
    - `send_pending_sms_task(broadcast_id=None, message_id=None)`: open `SessionLocal()`, `get_gateway()`, `send_pending_messages`, close the session; log `GatewayConfigurationError`; not `acks_late`
    - Add the module to `include` in `workers/celery_app.py`
    - _Requirements: 2.1, 2.8, 1.4_
  - [ ]* 5.2 Write unit tests for the task
    - An unsupported `SMS_GATEWAY` leaves messages `PENDING`; the session is always closed
    - _Requirements: 1.4, 2.1, 2.8_

- [x] 6. Inbound webhook
  - [x] 6.1 Create `modules/messaging/webhooks.py` and mount it
    - `router = APIRouter(prefix="/webhooks/sms")`, `POST /inbound`, `async def` reading the raw body; order: signature (403), parse (200, `success: false`), service call via `run_in_threadpool`
    - Envelope with `local: "sms_inbound"`; 500 with "Something went wrong: <ExceptionClassName>", logged in full
    - `main.py`: `app.include_router(webhooks_router)` outside `/api/v1`
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 5.4, 10.1_
  - [ ]* 6.2 Write property test for rejected requests
    - **Property 4: Rejected webhook requests change nothing**
    - **Validates: Requirements 4.2**
  - [ ]* 6.3 Write property test for unresolvable requests
    - **Property 6: Unresolvable requests are acknowledged and ignored**
    - **Validates: Requirements 4.4, 5.7**
  - [ ]* 6.4 Write unit tests for the webhook
    - Path is not under `/api/v1` and needs no JWT; repeated `message_id` answers "Message already recorded."; the 500 envelope (patched service); Envelope keys
    - _Requirements: 4.1, 4.3, 4.5, 10.1_

- [x] 7. Test Kit service and endpoints
  - [x] 7.1 Add kit schemas to `modules/messaging/schemas.py`
    - `DeviceInfo`, `TestKitData`, `DeviceMessage`, `DeviceThread`, `DeviceViewData`, `DeviceReplyRequest` and the three `DataResponse` aliases
    - _Requirements: 7.1, 7.2, 7.3_
  - [x] 7.2 Create `modules/messaging/kit_service.py` with `ensure_test_kit`
    - Constants `KIT_GROUPS`, `KIT_DEVICES`, `KIT_MEMBERS`; `_kit_contact_id` scalar subquery
    - One `_write` block: advisory lock, adopt or create groups and contacts, allocate sender addresses from `group_sender_address_seq`, upsert the four memberships; retry once on `IntegrityError`, then `TestKitError`
    - Validate an adopted group's stored sender address
    - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5, 6.9, 6.10, 3.3, 3.4, 10.2_
  - [x] 7.3 Add device functions to `kit_service.py`
    - `get_device_view` (one joined query, latest 50 messages per thread, inbound and `DELIVERED` outbound only), `prepare_device_reply` (two queries, `_clean_body`), `post_inbound` (`httpx.AsyncClient` with `ASGITransport` through `anyio.from_thread.run`), `get_recorded_reply` (landing check)
    - Reject device ids outside `001` to `003` before any query
    - _Requirements: 7.2, 7.3, 7.4, 7.5, 7.6, 10.2_
  - [x] 7.4 Create `modules/messaging/kit_router.py` and include it
    - `prefix="/test-kit"`: `POST /ensure`, `GET /devices/{device_id}`, `POST /devices/{device_id}/reply`, with `Security.permission("admin")` on the router (operators get 401 with `local: "permission"`), `get_member_identity`, `_error_message` and the `local` values `test_kit_ensure`, `test_kit_device`, `test_kit_reply`
    - Reply route: `db.rollback()`, `new_message_id()`, sign, `post_inbound`, `get_recorded_reply`, `ReplyNotRecordedError` on failure
    - Include the router at the end of `messaging/router.py`
    - _Requirements: 7.1, 7.2, 7.3, 7.4, 7.5, 7.6, 7.7, 10.1_
  - [ ]* 7.5 Write property test for sender address allocation
    - **Property 12: Sender address allocation**
    - **Validates: Requirements 3.1, 3.3, 3.4, 6.3**
  - [ ]* 7.6 Write property test for kit idempotency and adoption
    - **Property 13: Test Kit idempotency and adoption**
    - **Validates: Requirements 6.1, 6.2, 6.4, 6.9**
  - [ ]* 7.7 Write property test for tenant isolation
    - **Property 14: Tenant isolation of the kit and the virtual phones**
    - **Validates: Requirements 6.5, 7.5, 7.6, 4.6**
  - [ ]* 7.8 Write property test for the reply round trip
    - **Property 15: Reply round trip**
    - **Validates: Requirements 7.3, 9.5**
  - [ ]* 7.9 Write property test for unknown devices
    - **Property 16: Unknown devices are rejected**
    - **Validates: Requirements 7.4**
  - [ ]* 7.10 Write property test for constant query count
    - **Property 11: Constant query count**
    - **Validates: Requirements 5.5, 7.2, 10.2**
  - [ ]* 7.11 Write unit tests for the kit endpoints
    - Ensure response shape and `local` values; blank body; blank signing secret; Envelope keys on every route; an operator and a missing token answer 401 with `local: "permission"` on the three routes
    - _Requirements: 7.1, 7.2, 7.3, 7.6, 7.7, 10.1_

- [x] 8. Test Kit script
  - [x] 8.1 Create `scripts/create_test_kit.py`
    - Follow `seed_super_admin.py`; `python -m scripts.create_test_kit [institution_id]`
    - With an id: check the institution, use its oldest active member, print group ids and sender addresses
    - Without an argument: one `DISTINCT ON (institution_id)` query, one commit per institution, skip institutions with no active member, continue after a failure, exit code 1 if any failed
    - _Requirements: 6.6, 6.7, 6.8_
  - [ ]* 8.2 Write unit tests for the script
    - With and without an id; `created_by` is the oldest active member
    - _Requirements: 6.6, 6.7_

- [x] 9. Checkpoint - Backend complete
  - Ensure all tests pass, ask the user if questions arise.

- [x] 10. Frontend
  - [x] 10.1 Allow the `test-kit` proxy root
    - `app/api/messaging/[...path]/route.ts`: add `"test-kit"` to `ALLOWED_ROOTS`; do not add `webhooks`
    - _Requirements: 8.5_
  - [x] 10.2 Add types and API helpers
    - `types/messaging.ts`: `TestKit`, `DeviceInfo`, `DeviceThread`, `DeviceMessage`
    - `lib/api/messaging.ts`: `ensureTestKit()`, `getTestKitDevice(deviceId)`, `replyFromDevice(deviceId, senderAddress, body)` through the existing `request<T>`
    - _Requirements: 7.1, 7.2, 7.3_
  - [x] 10.3 Create `hooks/usePolling.ts`
    - `usePolling(callback, intervalMs = 3000, active = true)`: latest callback in a ref, skip while a call is pending or `document.hidden`, clear on unmount, no immediate call
    - _Requirements: 9.2, 9.6_
  - [x] 10.4 Turn `Mensagens` into a group in `helpers/menuItems.ts`
    - `GroupedMenuItem` with `Ver mensagens` (`/dashboard/messages`), `Listar grupos` (`/dashboard/groups/list`), `Criar grupo` (`/dashboard/groups/create`) and `Testar` (`/dashboard/messages/test`), in this order; the top-level `Grupos` item is merged into it and removed
    - Show `Testar` only to the `admin` role
    - _Requirements: 8.1, 8.7_
  - [x] 10.5 Create `components/TestKit/Phones.tsx`
    - `Phones`, `Phone`, `ThreadList` with polling every 3 s, thread kept by `sender_address`, composer, empty screen "Sem mensagens", "Abrir outro" on phones 1 and 2 only
    - Phones grid `grid grid-cols-1 gap-6 md:grid-cols-2`: one column below `md`, two columns from `md` (phones 1 and 2 on the first row, phone 3 on the second)
    - Use `Button`, `TextField` and the font tokens only
    - _Requirements: 9.1, 9.2, 9.3, 9.4, 9.5, 9.7, 9.8_
  - [x] 10.6 Create the Test page
    - `components/TestKit/TestKit.tsx`: ensure on mount, loading and error states with "Tentar novamente", two toggle `Button`s with `aria-pressed`, `<Messages key={groupId} groupId={groupId} />` and `<Phones />`, layout `flex flex-col gap-6 xl:flex-row xl:items-start` (operator view and phones side by side only from `xl`; below `xl` the phones grid sits under the operator view)
    - `app/dashboard/messages/test/page.tsx` (`"use client"`) renders it
    - _Requirements: 8.2, 8.3, 8.4, 9.7_
  - [x] 10.7 Poll in `components/groups/Messages.tsx`
    - Broadcast and recipient loads take a `silent` flag; `usePolling` refreshes the broadcasts and the open recipients silently
    - _Requirements: 9.6_
  - [x] 10.8 Poll in `components/messages/Chats.tsx`
    - List load takes a `silent` flag, polled only while no chat is open
    - _Requirements: 9.6_
  - [x] 10.9 Poll in `components/messages/Chat.tsx`
    - `usePolling` calls the existing load; typed text and scroll position stay untouched
    - _Requirements: 9.6_
  - [x] 10.10 Update the snackbar text in `components/groups/Messages.tsx`
    - Replace "Mensagem registada. O envio por SMS será feito em breve." with "Mensagem enviada ao grupo."
    - _Requirements: 8.6_

- [x] 11. Final checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for a faster MVP. The optional test tasks were not written before the submission deadline, so they stay unchecked. The Test Kit is verified by using it (virtual phones, webhook, AI worker) rather than by automated tests.
- Backend tests run from `backend/` with `pytest` against the Compose PostgreSQL (`docker compose up -d db`); `kiola_test` is created automatically.
- The frontend has no test runner. Verify it manually:
  - Sign in as `admin`, open Mensagens > Testar, send to "Group Test 1" and see the message on phones 1 to 3 within 3 s.
  - Reply from phone 2 and see it under "Test 2" in the operator view.
  - Open phone 3 through the "Abrir outro" chain and confirm it has no such button.
  - Switch to "Group Test 2" and confirm only phone 1 has a thread for it.
  - Check the layout below `md` (phones in one column), from `md` to below `xl` (two-column phones grid under the operator view) and from `xl` (operator view and phones side by side).
  - Confirm `/api/messaging/webhooks/sms/inbound` answers 404.
  - Sign in as `operator` and confirm `Mensagens` has no `Testar` link and the Test Kit endpoints answer 401 with `local: "permission"`.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["1.2", "2.1"] },
    { "id": 2, "tasks": ["1.3", "2.2", "3.1", "3.2"] },
    { "id": 3, "tasks": ["3.3", "3.4", "3.5", "4.1"] },
    { "id": 4, "tasks": ["3.6", "4.2"] },
    { "id": 5, "tasks": ["4.3", "4.5", "4.6", "4.7", "4.8", "4.9"] },
    { "id": 6, "tasks": ["4.4", "4.10", "5.1", "6.1", "7.1", "7.2"] },
    { "id": 7, "tasks": ["4.11", "5.2", "6.2", "6.3", "6.4", "7.3", "7.5", "7.6", "8.1"] },
    { "id": 8, "tasks": ["7.4", "8.2"] },
    { "id": 9, "tasks": ["7.7", "7.8", "7.9", "7.10", "7.11"] },
    { "id": 10, "tasks": ["9"] },
    { "id": 11, "tasks": ["10.1", "10.2", "10.3", "10.4"] },
    { "id": 12, "tasks": ["10.5", "10.7", "10.8", "10.9"] },
    { "id": 13, "tasks": ["10.6", "10.10"] },
    { "id": 14, "tasks": ["11"] }
  ]
}
```
