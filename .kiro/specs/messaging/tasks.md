# Implementation Plan: Messaging

## Overview

Backend only (`backend/app/modules/messaging/`). The order is enums and security, models and migration, schemas, then the service in slices (groups and contacts, members, conversations and messages, broadcasts, inbound), and finally the router and its registration. Property tests use Hypothesis against a rolled-back PostgreSQL transaction and carry the tag `Feature: messaging, Property <n>: <title>`. Test files live in `backend/tests/messaging/`.

## Tasks

- [x] 1. Foundations
  - [x] 1.1 Create `enums.py`
    - `GroupStatus`, `ConversationStatus`, `MessageDirection`, `SenderType`, `DeliveryStatus` as `str, enum.Enum`, stored by name
    - _Requirements: 2.1, 5.1, 6.1, 7.2, 11.1_
  - [x] 1.2 Add `get_member_identity` to `app/core/jwt.py`
    - Accept `admin` and `operator` with an institution id; otherwise raise the standard 401 envelope with `local: "permission"`
    - _Requirements: 1.2_
  - [x] 1.3 Set up the test infrastructure
    - Add `pytest` and `hypothesis` to `requirements-dev.txt`
    - `tests/messaging/conftest.py`: test database session in a rolled-back transaction, `before_cursor_execute` statement counter, factories for institutions, users, groups, contacts and conversations
    - Delivered in a shared form: `pytest`, `hypothesis` and the rolled-back test database session live in `backend/tests/conftest.py`, and the messaging service is exercised by `test_seed_demo.py` and the AI tests. The statement counter and the factories were not built
    - _Requirements: 11.1_
  - [ ]\* 1.4 Write example tests for member access
    - Admin and operator accepted; `admin_major`, missing token and invalid token get the 401 envelope
    - _Requirements: 1.2_

- [x] 2. Models and migration
  - [x] 2.1 Create `models.py`
    - `Group`, `Contact`, `GroupMember`, `Broadcast`, `Conversation`, `Message` with the mixins, unique constraints, composite FKs, indexes and check constraints from the design
    - Viewonly `Conversation.contact` and `.group`; no `sender_name` column; no changes to the `User` or `Institution` models
    - _Requirements: 3.5, 4.5, 5.1, 5.2, 5.5, 6.1, 6.2, 6.3, 6.4, 6.6, 7.4, 11.2_
  - [x] 2.2 Create the Alembic migration
    - Generate with `alembic revision --autogenerate`, then hand-review: `down_revision = 'd4f1a8b6c2e9'`, `lower(name)` unique index, trigram GIN indexes, check constraints, composite FKs, VARCHAR enums, `server_default` values
    - Write `downgrade()` that drops the indexes and the tables in reverse order and keeps `pg_trgm`
    - _Requirements: 11.2, 11.3, 11.4, 11.5, 11.6, 11.7_
  - [ ]\* 2.3 Write migration example tests
    - Round trip `upgrade head`, `downgrade -1`, `upgrade head` on a scratch database
    - Check tables, UUID keys, VARCHAR enums, constraints, indexes and the absence of a `sender_name` column
    - _Requirements: 6.6, 11.2, 11.3, 11.4, 11.5, 11.6, 11.7_
  - [ ]\* 2.4 Write property test for conversation consistency
    - **Property 12: Conversations are consistent with their institution**
    - **Validates: Requirements 5.5**
  - [ ]\* 2.5 Write property test for the message sender invariant
    - **Property 13: Message sender invariant**
    - **Validates: Requirements 6.2, 6.3, 6.4**

- [x] 3. Checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 4. Schemas
  - [x] 4.1 Create `schemas.py`
    - Request models, including `ContactUpdateRequest` read through `model_fields_set` so `opted_out_at: null` clears the opt-out
    - Response models and the list and detail envelopes with `pagination`; `MessageResponse.sender_name` is derived, never stored
    - _Requirements: 1.5, 1.6, 3.7, 6.5, 6.6_

- [x] 5. Groups and contacts service
  - [x] 5.1 Create `service.py` foundations and the group functions
    - Service exceptions, UUID parsing ("<Entity> not found!"), input validation, duplicate-name handling with `IntegrityError` conversion, commit and rollback helper
    - `create_group`, `list_groups` (correlated member count, one query), `update_group`, `deactivate_group`, `reactivate_group` (`FOR UPDATE`)
    - _Requirements: 1.1, 1.3, 1.4, 1.6, 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 2.8, 2.9, 2.10_
  - [ ]\* 5.2 Write property test for group names
    - **Property 3: Group names are unique per institution, ignoring case**
    - **Validates: Requirements 2.1, 2.3, 2.6**
  - [ ]\* 5.3 Write property test for group status transitions
    - **Property 4: Group status transitions**
    - **Validates: Requirements 2.7, 2.8, 2.9**
  - [x] 5.4 Add the contact functions to `service.py`
    - `create_contact` (E.164 check, duplicate check), `list_contacts` (`group_id` EXISTS, `is_active`, escaped `search`), `update_contact`, `opt_out_contact`
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8_
  - [ ]\* 5.5 Write property test for phone validation
    - **Property 5: Phone validation**
    - **Validates: Requirements 3.1, 3.2, 3.3**
  - [ ]\* 5.6 Write property test for contact uniqueness
    - **Property 6: Contact phone is unique per institution**
    - **Validates: Requirements 3.4**

- [x] 6. Group members service
  - [x] 6.1 Add the member functions to `service.py`
    - `add_group_members` (three statements, `ON CONFLICT DO UPDATE`, all-or-nothing, rejects an inactive group), `remove_group_member`, `list_group_members` (`contains_eager`)
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7_
  - [ ]\* 6.2 Write property test for adding members
    - **Property 8: Adding members is idempotent and atomic**
    - **Validates: Requirements 4.1, 4.2, 4.3**
  - [ ]\* 6.3 Write property test for removing members
    - **Property 9: Removing a member keeps the conversation**
    - **Validates: Requirements 4.6**

- [x] 7. Checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 8. Conversations and messages service
  - [x] 8.1 Add the conversation and message functions to `service.py`
    - `get_or_create_conversations` (`ON CONFLICT DO NOTHING`), `list_conversations` (preview subquery), `get_conversation`, `set_conversation_status` (`FOR UPDATE`, rollback), `assign_conversation` (member check), `reply_to_conversation`, `list_messages`
    - Update `last_message_at` whenever a message is added
    - _Requirements: 5.1, 5.3, 5.4, 9.1, 9.2, 9.3, 9.4, 9.5, 9.6, 9.7, 9.8, 9.9, 9.10, 10.1, 10.2, 10.3, 10.4, 10.5_
  - [ ]\* 8.2 Write property test for get-or-create
    - **Property 10: Get-or-create conversation is idempotent**
    - **Validates: Requirements 5.3**
  - [ ]\* 8.3 Write property test for conversation status rules
    - **Property 20: Conversation status rules**
    - **Validates: Requirements 9.5, 9.6, 9.7, 9.8**
  - [ ]\* 8.4 Write property test for assignment
    - **Property 21: Assignment requires a member**
    - **Validates: Requirements 9.9**
  - [ ]\* 8.5 Write property test for replies
    - **Property 22: Replies require a messageable contact**
    - **Validates: Requirements 10.4, 10.5**

- [x] 9. Broadcasts and delivery reports service
  - [x] 9.1 Add the broadcast functions to `service.py`
    - `create_broadcast` (`FOR SHARE` on the group, eligible recipients, batch conversations, bulk message insert, single transaction), `list_broadcasts`, `get_broadcast`
    - `apply_delivery_report` with the allowed transitions and one atomic counter `UPDATE`
    - _Requirements: 3.8, 7.1, 7.2, 7.3, 7.4, 7.5, 7.6, 7.7, 7.8, 7.9, 7.10_
  - [ ]\* 9.2 Write property test for broadcast recipients
    - **Property 15: Broadcast reaches exactly the eligible members**
    - **Validates: Requirements 3.8, 7.1, 7.2, 7.3, 7.4**
  - [ ]\* 9.3 Write property test for failed broadcasts
    - **Property 16: Failed broadcasts persist nothing**
    - **Validates: Requirements 7.5, 7.6, 7.7**
  - [ ]\* 9.4 Write property test for delivery reports
    - **Property 17: Delivery reports keep counters consistent**
    - **Validates: Requirements 7.8**

- [x] 10. Inbound messages service
  - [x] 10.1 Add `record_inbound_message` to `service.py`
    - Latest outbound, then latest active membership, otherwise `NoConversationForPhoneError`; store the inbound message without changing the status; STOP keywords call `opt_out_contact`
    - _Requirements: 8.1, 8.2, 8.3, 8.4, 8.5, 8.6_
  - [ ]\* 10.2 Write property test for inbound resolution
    - **Property 18: Inbound resolution**
    - **Validates: Requirements 8.1, 8.2, 8.3, 8.6**
  - [ ]\* 10.3 Write property test for inbound storage and STOP
    - **Property 19: Inbound storage and STOP**
    - **Validates: Requirements 8.4, 8.5**
  - [ ]\* 10.4 Write property test for `last_message_at`
    - **Property 11: `last_message_at` follows the newest message**
    - **Validates: Requirements 5.4, 10.4**

- [x] 11. Checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 12. Router and registration
  - [x] 12.1 Create `router.py`
    - Prefix `/messaging`, the 20 routes of the design with `Depends(get_member_identity)`, `pagination_params` and `build_page`, no group delete route
    - Map service errors to the envelope with each route's `local`; generic errors return "Something went wrong: <detail>"
    - `_to_message_response` derives `sender_name` without lazy loads
    - _Requirements: 1.2, 1.3, 1.5, 1.6, 2.10, 6.5_
  - [x] 12.2 Register the router in `app/api_router.py`
    - _Requirements: 11.1_
  - [ ]\* 12.3 Write property test for the derived sender name
    - **Property 14: Derived sender name**
    - **Validates: Requirements 6.5**
  - [ ]\* 12.4 Write property test for tenant isolation
    - **Property 1: Tenant isolation**
    - **Validates: Requirements 1.1, 1.3, 1.4**
  - [ ]\* 12.5 Write property test for pagination
    - **Property 2: Pagination partitions the ordered set**
    - **Validates: Requirements 1.6, 2.4, 3.6, 7.9, 9.1, 10.1**
  - [ ]\* 12.6 Write property test for list filters
    - **Property 7: List filters return exactly the matching rows**
    - **Validates: Requirements 2.5, 3.6, 9.2, 9.3, 10.2, 10.3**
  - [ ]\* 12.7 Write property test for statement counts
    - **Property 23: Constant statement count**
    - **Validates: Requirements 2.4, 4.1, 4.7, 7.2, 7.9, 9.1, 9.4, 10.1**
  - [ ]\* 12.8 Write route and smoke example tests
    - Envelope shape and `local` values, no group delete route, module files and router registration, rollback on an injected failure
    - _Requirements: 1.5, 2.10, 7.7, 9.10, 11.1_

- [x] 13. Final checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- The optional test tasks marked with `*` (property and example tests for this module) were not written before the submission deadline. The behaviour they describe is exercised through the Test Kit and the AI answering tests, but the tasks stay unchecked because the tests do not exist

- Tasks marked with `*` are optional and can be skipped for a faster MVP
- Each task references specific requirements for traceability
- Each property test is its own sub-task and cites the property number from the design
- Tasks that edit `service.py` sit in separate waves so they never write the same file at once
- SMS sending, the Africa's Talking webhook, the AI flow and the frontend are out of scope

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1", "1.2"] },
    { "id": 1, "tasks": ["1.3", "2.1"] },
    { "id": 2, "tasks": ["1.4", "2.2", "4.1"] },
    { "id": 3, "tasks": ["2.3", "2.4", "2.5", "5.1"] },
    { "id": 4, "tasks": ["5.2", "5.3", "5.4"] },
    { "id": 5, "tasks": ["5.5", "5.6", "6.1"] },
    { "id": 6, "tasks": ["6.2", "6.3", "8.1"] },
    { "id": 7, "tasks": ["8.2", "8.3", "8.4", "8.5", "9.1"] },
    { "id": 8, "tasks": ["9.2", "9.3", "9.4", "10.1"] },
    { "id": 9, "tasks": ["10.2", "10.3", "10.4", "12.1"] },
    { "id": 10, "tasks": ["12.2", "12.3", "12.4", "12.5", "12.6", "12.7"] },
    { "id": 11, "tasks": ["12.8"] }
  ]
}
```
