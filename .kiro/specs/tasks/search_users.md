# Search Users (Operators) by Name

## Overview

"Operadores" → "Pesquisar" opens a dialog that asks for a name. The name is
sent to a new `search_users` route, and the matching operators of the caller's
institution are listed on the operators page, with the same "Ativar" /
"Desativar" actions as the full list (`list_operators.md`).

Project rules that apply: responses use the `{success, message, local}`
envelope, no N+1 queries, frontend reuses `components/common` and the font
tokens in `globals.css`, all code and comments in English.

## Decisions

| #   | Decision                                                                                                                                                                                                                                                                                                |
| --- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| D1  | **Route.** `GET /api/v1/users/search?name=<text>` in the users module (`users/router.py`), function `search_users`. Only `role=admin` with a `normal` JWT may call it. The institution comes from the JWT (`get_caller_institution_id`).                                                                |
| D2  | **Only operators.** The search returns users with an `operator` membership in the caller's institution. Admins are excluded, because the "Ativar" / "Desativar" actions only work on operators (`set_operator_status`).                                                                                 |
| D3  | **Extra field.** Each result also has `status_membership` (`active` / `inactive`). It was not in the original field list, but the action buttons need it to choose between "Ativar" and "Desativar".                                                                                                    |
| D4  | **Match rule.** Case-insensitive "contains" match on `users.full_name` (`ILIKE '%name%'`). `%`, `_` and `\` typed by the user are escaped, so they are matched literally.                                                                                                                               |
| D5  | **Index.** A plain B-tree index on `full_name` does not speed up a "contains" search (`%name%`), only a prefix search. The index is therefore a **GIN trigram index** (`pg_trgm`, `gin_trgm_ops`) on `users.full_name`, which supports `ILIKE '%name%'`. The migration enables the `pg_trgm` extension. |
| D6  | **Where the dialog lives.** `components/institutions/SearchUserDialog.tsx`. It is specific to operators of an institution, so it does not go in `components/common` (reserved for generic pieces like `Button`). "institutions" matches the backend module name.                                        |
| D7  | **Dialog and results.** The dialog only captures the name. On "Pesquisar" it closes, and the operators page shows the results with `ListItems`, a title with the searched text, and a "Mostrar todos" button that goes back to the full list.                                                           |
| D8  | **Menu link.** "Pesquisar" points to `/dashboard/operators/list?action=search` (same pattern as `action=add`). The page `/dashboard/operators/search`, which did not exist, is no longer used.                                                                                                          |
| D9  | **Name length.** `name` is required, 1 to 150 characters after trimming.                                                                                                                                                                                                                                |

## Requirements

### Requirement 1: `search_users` route

**User Story:** As an institution admin, I want to search my operators by name, so that I can find one quickly.

Route: `GET /api/v1/users/search?name=<text>` (JWT `role=admin`, `type=normal`)

#### Acceptance Criteria

1. THE route SHALL be protected with `Security.permission("admin")` and SHALL read the institution id from the JWT with `get_caller_institution_id`. It SHALL NOT accept an institution id from the client.
2. THE route SHALL require the query parameter `name` (1–150 characters after trimming, D9). A missing or empty value SHALL be rejected by FastAPI validation (HTTP 422).
3. THE route SHALL return only users with an `operator` membership in the caller's institution whose `full_name` contains `name`, ignoring case (D2, D4), ordered by `full_name`.
4. THE route SHALL read the data with one query that joins `users` and `institution_memberships`.
5. THE response SHALL be the envelope with `local = "search_users"` and `data: [{id, name, contact, registered_at, status_membership}]`. `registered_at` is `users.created_at` in ISO 8601. A search without matches returns `success = true` and `data = []`.
6. IF an unexpected error occurs, THEN THE route SHALL return `success = false` with the message "Something went wrong: <detail>" and `data = null`.

### Requirement 2: Index on `users.full_name`

#### Acceptance Criteria

1. THE `User` model SHALL declare a GIN index `ix_users_full_name_trgm` on `full_name` with `gin_trgm_ops` (D5).
2. A new Alembic revision (after `b7e41c9a2d10`) SHALL run `CREATE EXTENSION IF NOT EXISTS pg_trgm` and create the index. Its `downgrade()` SHALL drop the index.

### Requirement 3: Search dialog

**User Story:** As an institution admin, I want a small dialog where I type a name, so that I can search without leaving the operators area.

#### Acceptance Criteria

1. WHEN the operators page is loaded with `action=search`, THE page SHALL show `SearchUserDialog` (D8).
2. THE dialog SHALL be a centered modal with the title "Pesquisar operador", one `TextField` with the hint "Insira o nome", a "Pesquisar" button and an "X" close control, styled like `OperatorInvitationForm`.
3. THE "Pesquisar" button SHALL be disabled while the field is empty (after trimming). Pressing Enter in the field SHALL submit the form.
4. WHEN the user submits, THE dialog SHALL call `GET /api/users/search?name=<text>` (proxy) and show the loading state on the button.
5. WHEN the call succeeds, THE dialog SHALL pass the name and the results to the page and close (D7). WHEN it fails, THE dialog SHALL stay open and show the backend `message` as an error.
6. THE dialog SHALL reuse `Button` and `TextField` from `components/common`.

### Requirement 4: Search results with activate/deactivate

**User Story:** As an institution admin, I want to activate or deactivate an operator from the search results, so that I do not need to go back to the full list.

#### Acceptance Criteria

1. WHEN the dialog returns results, THE page SHALL replace the full list with the results, rendered with `ListItems`, under the title "Resultados para “<name>”" and a "Mostrar todos" button (D7).
2. EACH row SHALL show Nome, Contacto (or "-"), "Registado em" (date) and Estado ("Ativo" / "Inativo").
3. THE row buttons SHALL behave exactly like the full list (`list_operators.md`, Requirement 3): "Desativar" for `active`, "Ativar" for `inactive`, `Confirmation` first, then `PATCH /api/institutions/operators/{id}/deactivate` or `.../activate`, update the row on success, show the backend `message` on failure.
4. WHEN there are no results, THE page SHALL show "Nenhum operador encontrado.".
5. WHEN the user clicks "Mostrar todos", THE page SHALL clear the search and show the full list again.

### Requirement 5: Authenticated proxy route

#### Acceptance Criteria

1. THE system SHALL provide the route handler `GET /api/users/search`, which reads the JWT with `getSessionToken()`, returns the 401 envelope when there is none, forwards `name` to the backend with `Authorization: Bearer <token>`, and returns the backend response unchanged.

## Files

Backend (`backend/`):

- `app/modules/users/models.py` — GIN index on `full_name`.
- `app/modules/users/schemas.py` — `SearchedUser`, `SearchUsersResponse`.
- `app/modules/users/service.py` — `search_users`.
- `app/modules/users/router.py` — `GET /users/search`.
- `alembic/versions/<new>_add_users_full_name_trgm_index.py`.
- `docs/development_endpoints.md`.

Frontend (`frontend/src/`):

- `types/institutions.ts` — `SearchedUser`, `SearchUsersResponse`.
- `lib/api/operators.ts` — `searchUsers`.
- `app/api/users/search/route.ts` (new).
- `components/institutions/SearchUserDialog.tsx` (new).
- `helpers/menuItems.ts` — "Pesquisar" link.
- `app/dashboard/operators/list/page.tsx` — dialog and results.

## Tasks

- [x] 1. Backend: GIN trigram index on `users.full_name` (model and migration)
- [x] 2. Backend: `search_users` (schemas, service, router)
- [x] 3. Frontend: types, `searchUsers` API client and `GET /api/users/search` proxy
- [x] 4. Frontend: `SearchUserDialog`
- [x] 5. Frontend: menu link and operators page (dialog, results, activate/deactivate)
- [x] 6. Docs and end-to-end check against the running backend
