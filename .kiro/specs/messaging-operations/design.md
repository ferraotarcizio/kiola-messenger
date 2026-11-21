# Design Document

## Overview

This feature adds the Dashboard screens for groups, contacts, broadcasts and conversations on top of the existing `/api/v1/messaging` API, plus three small backend additions. UI labels are in Portuguese, code and comments in English. Sending through Africa's Talking is out of scope: "Enviar" only stores `pending` messages.

Backend additions (all in `backend/app/modules/messaging/`):

1. `POST /messaging/contacts/bulk` (Requirements 10).
2. `group_id` filter on `GET /messaging/broadcasts` (Requirements 11).
3. Two small gaps found while reading the code, both additive and without extra queries, and both confirmed by the user:
   - `GET /messaging/groups/{group_id}` returns one group (name and description for Requirements 4.1 and 4.2; there is no get-by-id route today).
   - `MessageResponse` gains `contact_name` and `contact_phone`, taken from the already loaded `conversation.contact`. Requirement 4.5 (status per recipient) and 9.1 (contact titled with name and phone) cannot be met with `sender_name` alone, because that field holds the operator's name for outbound messages.

## Architecture

The browser never holds the JWT. As in the operators pages, components call a Next.js route under `app/api`, which reads the httpOnly session cookie with `getSessionToken()` and forwards the request to FastAPI.

```mermaid
flowchart LR
    Page[Page / component] --> Client[lib/api/messaging.ts]
    Client --> Proxy[app/api/messaging/...path/route.ts]
    Proxy -->|Bearer JWT| API[FastAPI /messaging]
```

## Menu (`helpers/menuItems.ts`)

- New `CONTACTS: GroupedMenuItem` (icon `Contact` or `BookUser` from lucide-react), label "Contactos", sub-links "Adicionar" `/dashboard/contacts/add`, "Pesquisar" `/dashboard/contacts/search`, "Listar" `/dashboard/contacts/list`.
- `MESSAGES` becomes a `SimpleMenuItem` to `/dashboard/messages`.
- `operator`: `[PROFILE, GROUPS, CONTACTS, MESSAGES, DOCUMENTS, LOGOUT]`. `admin`: same plus `OPERATORS` before `LOGOUT`. `admin_major`: `MESSAGES` is removed.

## Components and Interfaces

This section lists the frontend routes, components, API layer and screen behaviour.

### Routes and Components

Pages are thin `"use client"` files that render one component. Component files are PascalCase, in domain folders.

| Route (`app/dashboard/...`)       | Component (folder)                  | Notes                                                         |
| --------------------------------- | ----------------------------------- | ------------------------------------------------------------- |
| `groups/create`                   | `CreateGroup` (`groups`)            | Create form.                                                  |
| `groups/list`                     | `ListGroups` (`groups`)             | `ListItems`, opens `CreateGroup` as a modal to edit.          |
| `groups/[groupId]/messages`       | `Messages` (`groups`)               | Group title, broadcast list, send box.                        |
| `groups/[groupId]/contacts`       | `ListContacts` (`contacts`)         | Members of the group, `ContactPicker` to add existing ones.           |
| `contacts/add`                    | `AddContact` (`contacts`)           | Rows dialog, no group; "X" and a full success clear it and go to `/dashboard`.                                          |
| `contacts/search`                 | `SearchContacts` (`contacts`)       | Search box and results.                                       |
| `contacts/list`                   | `ListContacts` (`contacts`)         | All contacts.                                                 |
| `messages`                        | `Chats` (`messages`)                | Conversation list with filter, opens `Chat` in the same page. |
| (inside `Chats`)                  | `Chat` (`messages`)                 | Message thread, reply box, status button.                     |
| (common)                          | `Dialogo` (`common/Dialogo.tsx`)    | Modal with text and "Ok".                                     |

- `CreateGroup` takes an optional `group` (prefilled from the list item, so no fetch is needed) and an optional `onClose`. With `group` the button reads "Actualizar" and the form calls `PATCH`. With `onClose` it renders as a modal overlay, as `OperatorInvitationForm` does.
- `ListContacts` takes an optional `groupId`. With it, it lists `GET /groups/{id}/members` and shows "Remover" and "Adicionar" (opens `ContactPicker` with the current members selected; "Concluído" saves the choice with `applyMemberChanges`, "X" discards it). Without it, it lists `GET /contacts`.
- `Dialogo` props: `open`, `title?`, `text`, `onClose`. It closes on "Ok" or backdrop click, using the same overlay classes as `Confirmation`.
- All components reuse `Button`, `ListItems`, `Confirmation`, `Snackbar`, `TextField`, `Dropdown` and the font tokens (`text-title`, `text-body`, `text-button`). No new button or list component is created.
- Chat is a section of `/dashboard/messages` (selected conversation held in state, `?c=<id>` is not needed). On small screens the list and the chat are shown one at a time, with a "Voltar" button.

### API Layer

**Proxy** `app/api/messaging/[...path]/route.ts` exports `GET`, `POST`, `PATCH` and `DELETE`. It rejects paths whose first segment is not in `groups | contacts | broadcasts | conversations | messages`, forwards only the query keys `page, page_size, status, group_id, is_active, search`, passes the JSON body through, and answers `401` with the standard envelope (`local: "messaging_proxy"`) when there is no session. The response body and status code of the backend are returned unchanged.

**Client** `lib/api/messaging.ts` has one private `request<T>(method, path, body?)` and one exported function per endpoint (`listGroups`, `createGroup`, `updateGroup`, `getGroup`, `setGroupActive`, `listGroupMembers`, `removeGroupMember`, `addGroupMembers`, `createContactsBulk`, `listContacts`, `listBroadcasts`, `createBroadcast`, `getBroadcast`, `listConversations`, `getConversation`, `setConversationStatus`, `replyToConversation`). `request` follows `operators.ts`: when the body has no boolean `success` (FastAPI 422 or the 401 `detail` wrapper), it returns `{ success: false, message, local: "messaging", data: null, pagination: null }`. Network errors are caught by the caller, which shows `err.message`.

**UI helpers** `helpers/messaging.ts` holds pure functions: `deliveryIndicator(status)`, `conversationBadge(status)` and `pendingCount(broadcast)`.

### Screen State and Data Flow

Every screen keeps `items`, `pagination`, `loading`, `error` and a `Snackbar` state, as `operators/list/page.tsx` does. Loads run in `useEffect` with a `cancelled` flag. A failed envelope shows `message` in the red error box next to the content (Requirements 2.4, 4.7, 9.6). Write actions show a success `Snackbar`.

| Screen         | Load                                                       | Actions                                                                                                         |
| -------------- | ---------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------- |
| `CreateGroup`  | none                                                       | `POST /groups` or `PATCH /groups/{id}`. On success, clear (create) or call `onDone` (edit).                      |
| `ListGroups`   | `GET /groups?page=`                                        | "Desativar" (after `Confirmation`) and "Ativar" call `PATCH .../deactivate` or `.../reactivate`, then patch the item in state. "Mensagens" and "Contactos" use `router.push`. |
| `Messages`     | `GET /groups/{id}` once, `GET /broadcasts?group_id=&page=` | Group name opens `Dialogo` with the description. "Enviar" calls `POST /broadcasts`, then reloads page 1. A broadcast row opens `GET /broadcasts/{id}` (page of recipients with `contact_name`, `contact_phone` and the tick). |
| `ListContacts` | `GET /contacts?page=` or `GET /groups/{id}/members?page=`  | "Remover" calls `DELETE .../members/{contactId}` then reloads. The picker's "Concluído" applies the changes, then reloads.                    |
| `AddContact`   | none                                                       | One `POST /contacts/bulk` with all rows (see below).                                                            |
| `SearchContacts` | none                                                     | `GET /contacts?search=&page=`. An empty result shows the empty-state text from `ListItems`.                      |
| `Chats`        | `GET /conversations?status=&page=`                         | The filter "Todas" or "Por resolver" (`status=unsolved`) resets the page to 1.                                  |
| `Chat`         | `GET /conversations/{id}`                                  | "Enviar" calls `POST /conversations/{id}/messages`, then reloads the conversation. The status button calls `PATCH .../status` with `solved` or `unsolved` and updates the badge. |

`AddContact` keeps `rows: {key, phone, full_name, notes}[]` (at least one row; "Adicionar linha" is enabled only once the last row has a phone; "Remover linha") and `results: ContactBulkResult[] | null`. On submit it sends the non-empty rows and, from the response, writes `results[i]` next to the row with the same index. A row whose status is `created` or `duplicate` is shown as done, an `invalid` row shows its message and stays editable. Resubmitting sends only the rows that are not done. A request-level failure (`success: false`) shows the message and leaves the rows unchanged. The 200-row limit is also checked in the form.

Operators see no realtime updates: the list and thread reload after each action and when the page is opened.

### Contact picker in the group form (Requirement 12)

`ContactPicker` (`components/contacts`) is a modal over the form. It takes the selected ids and an `onToggle`, lists `GET /contacts` with `ListItems` (20 per page, search box) and shows "+" or "-" per contact. Nothing is saved while the Member toggles. `CreateGroup` keeps `selectedIds` and the known server membership `memberIds` (empty on create; in edit it is loaded once from `GET /groups/{id}/members?page_size=100`, active members only). On submit it saves the group (POST or PATCH), then calls `POST /groups/{id}/members` for the contacts to add and `DELETE /groups/{id}/members/{contactId}` for the ones to remove. If the group is saved but the members step fails, the saved group is remembered, the form stays open and a retry updates that group instead of creating another one. After full success the form calls `onDone`; the create page then goes to the group list. `ListItems` actions get an optional `ariaLabel` so "+" and "-" are readable by screen readers. No backend change is needed.

## Data Models

This section holds the frontend types and the backend schemas added or changed by this feature.

### Frontend types

`types/messaging.ts` mirrors the backend schemas: `Group`, `Contact`, `GroupMember`, `Broadcast`, `Conversation`, `ConversationDetail`, `Message`, the string unions `GroupStatus`, `ConversationStatus`, `DeliveryStatus`, `ContactBulkRow`, `ContactBulkResult`, and generic `ApiResponse<T>` (`success, message, local, data`) and `ListResponse<T>` (adds `pagination: Pagination | null`, reusing `types/pagination.ts`). `BroadcastDetailResponse` also has `messages` and `pagination`.

### Backend schemas

```python
class ContactBulkRow(BaseModel):
    phone: str
    full_name: str | None = None
    notes: str | None = None

class ContactBulkRequest(BaseModel):
    rows: list[ContactBulkRow]
    group_id: str | None = None

class ContactBulkResult(BaseModel):
    index: int                                  # position in the request
    status: Literal["created", "duplicate", "invalid"]
    contact_id: uuid.UUID | None = None         # set for created and duplicate
    message: str | None = None                  # set for invalid and duplicate

ContactBulkResponse = ListResponse[ContactBulkResult]   # no pagination
```

`MessageResponse` gains `contact_name` and `contact_phone`, taken from the already loaded `conversation.contact`. `GET /messaging/groups/{group_id}` returns one group using the existing group response schema.

## Status Mappings

| Delivery status      | Indicator (lucide)                       | Colour token         |
| -------------------- | ---------------------------------------- | -------------------- |
| `pending`, `sent`    | `Check` (one tick)                       | `text-neutral-500`   |
| `delivered`          | `CheckCheck` (two ticks)                 | `text-success`       |
| `failed`             | `AlertCircle` (with `error` as `title`)  | `text-error`         |

| Conversation status | Card outline                           | Label           |
| ------------------- | -------------------------------------- | --------------- |
| `unsolved`          | `border-error`                         | "Por resolver"  |
| `solved`            | `border-success`                       | "Resolvida"     |

Each indicator has an `aria-label` (for example "Entregue"), and the conversation label is text, so colour is never the only signal. `pendingCount(b) = b.recipient_count - b.delivered_count - b.failed_count`, shown as "Pendentes". "Entregues" is `delivered_count` and "Falhadas" is `failed_count`.

In `Chat`, outbound messages are aligned right and contact messages left. The title of a message is `contact_name` and `contact_phone` for `sender_type = contact`, otherwise `sender_name` (operator name or "Kiola").

## Backend: Bulk Contact Creation

`POST /messaging/contacts/bulk`, `local: "contact_bulk_create"`, same `get_member_identity` dependency and `institution_id` from the JWT. The request and result schemas are in Data Models.

`service.create_contacts_bulk(db, institution_id, user_id, rows, group_id)` runs in one `_write` transaction:

1. Reject an empty list or more than `MAX_BULK_ROWS = 200` rows with `InvalidInputError` (nothing is created).
2. If `group_id` is given, load the group with `_get_group(..., lock="share")`. An unknown or foreign id raises `GroupNotFoundError`, an inactive group raises `GroupInactiveError`.
3. Validate each row in memory with the existing `PHONE_PATTERN` and `_clean_optional` rules. A row that fails is `invalid` with the reason. A phone already seen earlier in the request is `duplicate` (the first occurrence wins).
4. One `SELECT id, phone FROM contacts WHERE institution_id = :inst AND phone IN (...)` finds existing phones. Those rows are `duplicate` with their `contact_id`.
5. One `INSERT ... ON CONFLICT ON CONSTRAINT uq_contacts_institution_phone DO NOTHING RETURNING id, phone` creates the rest. Returned rows are `created`. A row missing from `RETURNING` lost a race with a concurrent request. It becomes `duplicate`, and a second `SELECT` (only in that rare case) gets its id.
6. If `group_id` is given, one `INSERT INTO group_members ... ON CONFLICT ON CONSTRAINT uq_group_members_group_contact DO UPDATE SET is_active = true` adds every distinct created and duplicate contact id, the same upsert as `add_group_members`.

The statement count is constant (at most five reads and writes) whatever the number of rows. Results are built by index, so they are in request order. The route returns `success: true` with a message such as "3 created, 1 duplicate, 1 invalid." even if every row is invalid, because the request itself was valid. The route is declared as `POST /contacts/bulk` before any `/contacts/{id}` route, so the path is not captured as an id.

## Backend: Broadcast Filter

`list_broadcasts(db, institution_id, params, group_id: str | None = None)`. When `group_id` is given, `_get_group(db, institution_id, group_id)` validates it (one primary-key lookup, only on the filtered path). An invalid UUID or a group of another institution raises `GroupNotFoundError` ("Group not found!"). Then `.where(Broadcast.group_id == group.id)` is added to the existing query, which already uses `ix_broadcasts_group_id` and orders by `created_at DESC, id DESC`. The route gets `group_id: str | None = None`.

## Design Decisions

- **One catch-all proxy** instead of one route file per endpoint. The existing pages use one file each, but this feature has about 17 endpoints. The path allowlist and query-key allowlist keep the same safety as the per-endpoint files.
- **Group edit as a modal over the list.** The group data is already in the list item, so no get-by-id call is needed for editing. Only the group messages page needs `GET /groups/{id}`.
- **Chat inside `/dashboard/messages`** (no separate route), because the requirements define one "Mensagens" link and no chat URL.
- **Row results by index**, not by phone, so repeated or invalid phones still map to exactly one request row.
- **Bulk duplicates join the group** (Assumptions): the Member's intent is to have that contact in the group.
- **No realtime or polling.** Not required, and SMS delivery is not wired yet.

## Error Handling

| Situation                                                  | Behaviour                                                                                          |
| ---------------------------------------------------------- | -------------------------------------------------------------------------------------------------- |
| No session in the proxy                                    | 401 envelope, `local: "messaging_proxy"`. The client returns it as `success: false`.               |
| FastAPI 422 or 401 `detail` wrapper                        | Normalised by `request` to `success: false` with a readable message.                               |
| Business error (duplicate name, inactive group, no recipients, opted-out contact) | The backend message is shown in the error box next to the form or thread.            |
| Bulk request over 200 rows, empty, inactive or unknown group | `success: false`, nothing created, rows kept in the form.                                         |
| Bulk row invalid or duplicate                              | Per-row result, the other rows are still created.                                                  |
| `group_id` filter invalid or foreign                       | `success: false`, "Group not found!". `Messages` shows it in the error box.                        |
| Network failure                                            | `catch` shows `err.message`, loading flags are reset in `finally`.                                 |

## Correctness Properties

*A property is a characteristic or behaviour that should hold across all valid executions of the system.*

### Property 1: Bulk results keep request order and never block valid rows

For any list of 1 to 200 rows, the response contains exactly one result per row, `results[i].index = i`, and every row with a valid phone that is neither repeated in the request nor already in the institution has status `created`, whatever the other rows contain.

**Validates: Requirements 6.3, 10.1, 10.4**

### Property 2: Bulk group membership

For any active group and any bulk request with that `group_id`, every contact with status `created` or `duplicate` is an active member of the group afterwards. For any inactive or unknown group, the request fails and no contact or membership is created.

**Validates: Requirements 10.2, 10.3**

### Property 3: Pending count

For any broadcast with `delivered_count + failed_count <= recipient_count`, `pendingCount` is non-negative and `delivered + pending + failed = recipient_count`.

**Validates: Requirements 4.4**

### Property 4: Status mapping is total

For any delivery status there is exactly one indicator (`pending` and `sent` map to one grey tick, `delivered` to two green ticks, `failed` to a red icon), and for any conversation status exactly one outline and label.

**Validates: Requirements 8.3, 9.3**

### Property 5: Broadcast filter

For any `group_id` of the caller's institution, every returned broadcast has that `group_id` and the list is ordered newest first. For any invalid or foreign `group_id`, the response is `success: false` with "Group not found!".

**Validates: Requirements 11.1, 11.2**

## Testing Strategy

- Backend: pytest with example tests for each error row above, plus property tests for Properties 1, 2 and 5 (random rows with valid, malformed and repeated phones) with at least 100 iterations each. A query-count check confirms the bulk statement count does not grow with the number of rows.
- Frontend: the repository has no test runner. The pure functions in `helpers/messaging.ts` (Properties 3 and 4) are tested once a runner is added. Until then the screens are checked manually against the acceptance criteria.
