# List Operators

## Overview

"Operadores" → "Listar" opens a page that lists the operators of the caller's
institution, with "Ativar" / "Desativar" actions.

This feature was already built as part of `operator_registration.md`
(Requirements 2, 4 and 5). This file records it as its own spec and the
checks done on it. No code change was needed.

## Decisions

| #   | Decision                                                                                                                                                                                                                     |
| --- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| D1  | **Page, not dialog.** The list is the page `/dashboard/operators/list`. A list that grows with the number of operators fits a page. Dialogs are used only for short forms (`OperatorInvitationForm`) and for `Confirmation`. |
| D2  | **Confirmation first.** Clicking "Ativar" / "Desativar" opens the common `Confirmation` modal; the endpoint is called only after the user confirms (same pattern as the countries list).                                     |
| D3  | **Browser never sees the JWT.** The page calls Next.js proxy routes, which attach the JWT from the httpOnly cookie.                                                                                                          |

## Requirements

### Requirement 1: Menu entry

#### Acceptance Criteria

1. WHEN the session role is `admin`, THE "Operadores" → "Listar" sub-link SHALL point to `/dashboard/operators/list`.

### Requirement 2: Operator listing

**User Story:** As an institution admin, I want to see the operators of my institution, so that I can manage them.

#### Acceptance Criteria

1. WHEN the page loads, THE page SHALL call `GET /api/institutions/operators` (proxy of `GET /institutions/operators`, the `list_operators` route).
2. THE page SHALL render the result with the common `ListItems` component, one row per operator.
3. EACH row SHALL show: Nome, Email, Contacto (or "-") and Estado ("Ativo" / "Inativo").
4. WHEN there are no operators, THE page SHALL show "Nenhum operador encontrado.".
5. WHEN the call fails, THE page SHALL show the backend `message` as an error.

### Requirement 3: Activate / deactivate

**User Story:** As an institution admin, I want to activate or deactivate an operator, so that I control who can use the platform.

#### Acceptance Criteria

1. WHEN `status_membership` is `active`, THE row SHALL have the button "Desativar". WHEN it is `inactive`, THE row SHALL have the button "Ativar".
2. WHEN the user clicks the button, THE page SHALL open `Confirmation` with "Este operador será desativado." or "Este operador será ativado." (D2).
3. WHEN the user confirms "Desativar", THE page SHALL call `PATCH /api/institutions/operators/{user_id}/deactivate`. WHEN the user confirms "Ativar", THE page SHALL call `PATCH /api/institutions/operators/{user_id}/activate`.
4. WHEN the call succeeds, THE page SHALL update that row's status and button without reloading the list.
5. WHEN the call fails, THE page SHALL show the backend `message` as an error and leave the row unchanged.
6. WHILE a call runs, THE row button SHALL show its loading state.

## Files (all existing)

Backend: `institutions/router.py` (`list_operators`, `activate_operator`, `deactivate_operator`), `institutions/service.py` (`list_operators`, `set_operator_status`).

Frontend: `app/dashboard/operators/list/page.tsx`, `lib/api/operators.ts`, `app/api/institutions/operators/route.ts`, `.../[id]/activate/route.ts`, `.../[id]/deactivate/route.ts`, `components/common/ListItems.tsx`, `components/common/Confirmation.tsx`, `helpers/menuItems.ts`.

## Verification

Run against the local Docker stack with the test admin `instituition1@gmail.com`:

- `GET /api/v1/institutions/operators` returned `success = true` and the operator "Abilio Zeca" with `status_membership = active`.
- `PATCH .../deactivate` returned "Operator deactivated successfully!" and the list then showed `inactive`.
- `PATCH .../activate` returned "Operator activated successfully!" and the list showed `active` again (the operator was left active).

## Tasks

- [x] 1. Menu: "Operadores" → "Listar" points to `/dashboard/operators/list`
- [x] 2. Backend: `GET /institutions/operators` (`list_operators`)
- [x] 3. Frontend: list page with `ListItems` showing the operators
- [x] 4. Frontend: "Ativar" / "Desativar" buttons with `Confirmation` calling `activate` / `deactivate`
- [x] 5. Verified the three endpoints against the running backend
