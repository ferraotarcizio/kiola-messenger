# Implementation Plan: Messaging Operations

## Overview

Backend first (`backend/app/modules/messaging/`), then the frontend (`frontend/src/`). The repository has no test runner, backend or frontend, so all test sub-tasks are optional and include adding the runner. The two extra backend additions in the design (`GET /messaging/groups/{group_id}` and `contact_name` / `contact_phone` on `MessageResponse`) are confirmed by the user.

## Tasks

- [x] 1. Backend additions
  - [x] 1.1 Add bulk contact creation
    - `ContactBulkRow`, `ContactBulkRequest`, `ContactBulkResult` in `schemas.py`; `create_contacts_bulk` in `service.py` (200-row limit, constant statement count, optional group upsert); `POST /messaging/contacts/bulk` declared before the `/contacts/{id}` routes, `local: "contact_bulk_create"`
    - _Requirements: 6.2, 6.3, 6.4, 10.1, 10.2, 10.3, 10.4, 10.5_
  - [x] 1.2 Add the broadcast filter, group lookup and message contact fields
    - `group_id` filter on `list_broadcasts` and `GET /messaging/broadcasts` ("Group not found!" when invalid or foreign)
    - `GET /messaging/groups/{group_id}` returning one group
    - `contact_name` and `contact_phone` on `MessageResponse`, read from the loaded `conversation.contact` without extra queries
    - _Requirements: 4.1, 4.2, 4.4, 4.5, 9.1, 11.1, 11.2_
  - [ ]\* 1.3 Add pytest and Hypothesis and write backend tests
    - Add the runner and a rolled-back transaction fixture, then write the tests below
    - **Property 1: Bulk results keep request order and never block valid rows**
    - **Property 2: Bulk group membership**
    - **Property 5: Broadcast filter**
    - Example tests for the error table (over 200 rows, inactive or unknown group) and a statement-count check on the bulk route
    - **Validates: Requirements 6.3, 10.1, 10.2, 10.3, 10.4, 11.1, 11.2**

- [x] 2. Checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 3. Frontend foundations
  - [x] 3.1 Create `types/messaging.ts` and `helpers/messaging.ts`
    - Types as listed in the design (`Group`, `Contact`, `GroupMember`, `Broadcast`, `Conversation`, `ConversationDetail`, `Message`, status unions, bulk types, `ApiResponse<T>`, `ListResponse<T>`)
    - Pure functions `deliveryIndicator`, `conversationBadge` and `pendingCount`
    - _Requirements: 4.4, 8.3, 9.3_
  - [x] 3.2 Create `lib/api/messaging.ts` and the proxy `app/api/messaging/[...path]/route.ts`
    - Proxy: `GET`, `POST`, `PATCH`, `DELETE`; path and query-key allowlists; session token from `getSessionToken()`; 401 envelope with `local: "messaging_proxy"`
    - Client: private `request<T>` that normalises non-envelope bodies, plus one function per endpoint, including `getGroup` and `createContactsBulk`
    - _Requirements: 2.4, 4.7, 9.6_
  - [x] 3.3 Create `components/common/Dialogo.tsx` and update `helpers/menuItems.ts`
    - `Dialogo` with props `open`, `title?`, `text`, `onClose`; closes on "Ok" or backdrop, same overlay classes as `Confirmation`
    - Add `CONTACTS`, make `MESSAGES` a simple link to `/dashboard/messages`, update the role lists (`admin_major` loses `MESSAGES`)
    - _Requirements: 1.1, 1.2, 1.3, 4.3_
  - [ ]\* 3.4 Add a frontend test runner and test the helpers
    - **Property 3: Pending count**
    - **Property 4: Status mapping is total**
    - **Validates: Requirements 4.4, 8.3, 9.3**

- [x] 4. Frontend screens
  - [x] 4.1 Create `CreateGroup` and `ListGroups` with their pages
    - `groups/create` and `groups/list`; `CreateGroup` with optional `group` and `onClose` (modal edit, "Actualizar"); `ListGroups` with `ListItems`, "Mensagens", "Contactos", "Editar", "Desativar" (after `Confirmation`) and "Ativar"
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 3.1, 3.2, 3.3, 3.4, 3.5_
  - [x] 4.2 Create the `Messages` component and `groups/[groupId]/messages` page
    - Group name opens `Dialogo` with the description; broadcast list filtered by `group_id` with "Entregues", "Pendentes", "Falhadas"; recipient detail with delivery ticks; send box that creates a broadcast
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7_
  - [x] 4.3 Create `ListContacts`, `AddContact` and `SearchContacts` with their pages
    - `contacts/add`, `contacts/search`, `contacts/list` and `groups/[groupId]/contacts`
    - `ListContacts` with optional `groupId` ("Remover", "Adicionar" opening `ContactPicker`); `AddContact` rows form with per-row results by index and the 200-row check; `SearchContacts` with empty-state text
    - _Requirements: 5.1, 5.2, 5.3, 5.4, 6.1, 6.2, 6.3, 6.4, 7.1, 7.2, 7.3_
  - [x] 4.4 Create `Chats` and `Chat` with the `messages` page
    - `Chats`: conversation list, "Todas" / "Por resolver" filter, red and green outlines with text labels, "Voltar" on small screens
    - `Chat`: messages in time order with titles from `contact_name` / `contact_phone` or `sender_name`, delivery ticks, reply box, "Marcar como resolvida" / "Reabrir"
    - _Requirements: 8.1, 8.2, 8.3, 8.4, 9.1, 9.2, 9.3, 9.4, 9.5, 9.6_
  - [x] 4.5 Add the contact picker to the group form
    - `ContactPicker` with "+" / "-" and search; `CreateGroup` saves the group, then adds and removes members; close on success; `addGroupMembers` in `lib/api/messaging.ts`
    - _Requirements: 12.1, 12.2, 12.3, 12.4, 12.5, 12.6_

- [x] 5. Final checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for a faster MVP. The two optional test tasks (1.3 and 3.4) were skipped before the submission deadline and stay unchecked because the tests do not exist. The backend suite (`backend/tests/`) now exists for other modules, and the frontend has a Vitest runner
- Each task references specific requirements for traceability
- Tasks 1.1 and 1.2 sit in separate waves because both edit `schemas.py`, `service.py` and `router.py`
- Sending through Africa's Talking is out of scope: "Enviar" only stores `pending` messages
- UI labels are in Portuguese, code and comments in English

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1", "3.1", "3.3"] },
    { "id": 1, "tasks": ["1.2", "3.2"] },
    { "id": 2, "tasks": ["1.3", "3.4", "4.1", "4.2", "4.3", "4.4"] },
    { "id": 3, "tasks": ["4.5"] }
  ]
}
```
