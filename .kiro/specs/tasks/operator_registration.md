# Operator Registration and Operator List

## Overview

Follow-up to `operators.md`. It adds the public operator registration page
(opened from the invitation email), the operators list page with
activate/deactivate actions, a `list_operators` route, and a `contact` field
in the institution registration.

Project rules that apply: responses use the `{success, message, local}`
envelope, no N+1 queries, frontend reuses `components/common` and the font
tokens in `globals.css`, all code and comments in English.

## Decisions

| #   | Decision                                                                                                                                                                                                                     |
| --- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| D1  | **Invitation link.** `OPERATOR_INVITATION_URL` is the real registration page, `http://localhost:3000/register/operator`. The email link is `<OPERATOR_INVITATION_URL>?token=<token>` (unchanged format from `operators.md`). |
| D2  | **Contact field position.** In the institution registration form, "Contacto" goes right after "Nome completo", as plain text. It does not depend on the selected country, so no country phone code is applied.               |
| D3  | **Contact is required** in `POST /institutions/institution-registration` (1–30 characters after trimming), because the project is not in production and no backward compatibility is kept.                                   |
| D4  | **List field name.** The membership status is returned as `status_membership` (`active` or `inactive`).                                                                                                                      |
| D5  | **Registration page layout.** Same layout as `/register` (top `Menu`, centered card, footer), but the menu has no "Register" or "Login" link.                                                                                |
| D6  | **Token source.** The page reads `token` from the URL query string. The user never types it. If it is missing, the form is replaced by an error message.                                                                     |
| D7  | **After registration.** The returned `access_token` is stored with `POST /api/auth/session` and the user is redirected to `/dashboard`, as in the institution registration.                                                  |
| D8  | **Scope.** The invite dialog (the "Adicionar" menu entry for operators) is still out of scope. `/dashboard/operators/list?action=add` loads the list page and the query param is ignored for now.                            |

## Requirements

### Requirement 1: `contact` in institution registration

**User Story:** As a new institution admin, I want to give my contact when I register, so that it is saved on my user.

#### Acceptance Criteria

1. THE `InstitutionRegistrationRequest` schema SHALL have a required `contact` field (1–30 characters after trimming).
2. WHEN the institution is registered, THE `create_institution` service SHALL save `contact` on the new `User`.
3. THE institution registration form SHALL show a "Contacto" text field immediately after "Nome completo" (D2), and the "Registrar" button SHALL stay disabled until it is filled.
4. THE frontend request type `InstitutionRegistrationRequest` SHALL include `contact: string`, and the form SHALL send it.

### Requirement 2: `list_operators` route

**User Story:** As an institution admin, I want to list the operators of my institution, so that I can activate or deactivate them.

Route: `GET /api/v1/institutions/operators` (JWT `role=admin`, `type=normal`)

#### Acceptance Criteria

1. THE route SHALL be protected with `Security.permission("admin")` and SHALL read the institution id from the JWT with `get_caller_institution_id`. It SHALL NOT accept an institution id from the client.
2. THE route SHALL return only memberships with `role = operator` for that institution, ordered by `full_name`.
3. THE route SHALL read the data with one query that joins `institution_memberships` and `users`.
4. THE response SHALL be the envelope with `local = "list_operators"` and `data: [{user_id, full_name, email, contact, status_membership}]`. An institution without operators returns `success = true` and `data = []`.
5. IF an unexpected error occurs, THEN THE route SHALL return `success = false` with the message "Something went wrong: <detail>" and `data = null`.

### Requirement 3: Operator registration page

**User Story:** As an invited person, I want to open the link from my email and fill in a short form, so that I become an operator.

Route: `/register/operator?token=<token>`

#### Acceptance Criteria

1. THE page SHALL use the common `Menu` component with the links "Funcionalidades", "Tutoriais" and "Contacto" only, with no "Registrar" or "Login" link (D5).
2. THE page SHALL render the new `OperatorDetailsForm` component (`components/registration/OperatorDetailsForm.tsx`) in a centered card with the title "Registar operador".
3. THE form SHALL ask for "Nome completo", "Contacto", "Senha" and "Confirmar senha". The email comes from the invitation and is not asked.
4. THE form SHALL read `token` from the URL (D6). IF the token is missing, THEN THE form SHALL show "Convite inválido." and no fields.
5. THE "Registrar" button SHALL be disabled until all four fields are filled. WHEN clicked, THE form SHALL call `POST /institutions/operators/register` with `{token, name, contact, password, confirm_password}`.
6. WHEN the call succeeds, THE form SHALL store the `access_token` through `POST /api/auth/session` and redirect to `/dashboard` (D7).
7. WHEN the call fails, THE form SHALL show the backend `message` as an error.
8. THE page SHALL wrap the form in `<Suspense>`, because `useSearchParams` is used while `cacheComponents` is enabled.
9. THE form SHALL reuse `Button` and `TextField` from `components/common`.

### Requirement 4: Operators list page with activate/deactivate

**User Story:** As an institution admin, I want to see my operators and change their status, so that I control who can use the platform.

Route: `/dashboard/operators/list`

#### Acceptance Criteria

1. THE page SHALL load the operators through the proxy `GET /api/institutions/operators` and render them with `ListItems`.
2. EACH row SHALL show: Nome, Email, Contacto and Estado.
3. WHEN `status_membership` is `active`, THE row action SHALL be "Desativar". WHEN it is `inactive`, THE row action SHALL be "Ativar".
4. WHEN the user clicks the action, THE page SHALL open the `Confirmation` modal ("Este operador será desativado." / "Este operador será ativado.").
5. WHEN the user confirms, THE page SHALL call `PATCH /api/institutions/operators/{id}/deactivate` or `.../activate`, and on success SHALL update that row's `status_membership` and action.
6. WHEN a call fails, THE page SHALL show the backend `message` as an error and leave the row unchanged.

### Requirement 5: Authenticated proxy routes

**User Story:** As a developer, I want the admin calls proxied through Next.js, so that the httpOnly session JWT is attached server-side.

#### Acceptance Criteria

1. THE system SHALL provide Next.js route handlers for `GET /api/institutions/operators`, `PATCH /api/institutions/operators/[id]/activate` and `PATCH /api/institutions/operators/[id]/deactivate`.
2. EACH handler SHALL read the JWT with `getSessionToken()`, return the 401 envelope when there is none, forward the request to the backend with `Authorization: Bearer <token>`, and return the backend response unchanged.
3. THE operator registration call SHALL go directly to the backend (public route), like `registerInstitution`.

### Requirement 6: Invitation link configuration

#### Acceptance Criteria

1. THE variable `OPERATOR_INVITATION_URL` in `backend/.env.example` and `backend/.env` SHALL be `http://localhost:3000/register/operator` (D1).

## Files

Backend (`backend/app/modules/institutions/`):

- `schemas.py` — `contact` in `InstitutionRegistrationRequest`; `OperatorItem`, `OperatorListResponse`.
- `service.py` — `contact` in `create_institution`; `list_operators`.
- `router.py` — pass `contact`; `GET /operators`.
- `.env.example`, `.env` — `OPERATOR_INVITATION_URL`.

Frontend (`frontend/src/`):

- `types/auth.ts` — `contact`; `OperatorRegistrationRequest/Response`.
- `types/institutions.ts` (new) — `Operator`, `OperatorListResponse`, `OperatorStatusResponse`.
- `lib/api/institutions.ts` — `registerOperator`.
- `lib/api/operators.ts` (new) — `listOperators`, `activateOperator`, `deactivateOperator`.
- `hooks/useOperatorRegistration.ts` (new).
- `components/registration/InstitutionDetailsForm.tsx` — "Contacto" field.
- `components/registration/OperatorDetailsForm.tsx` (new).
- `app/register/operator/page.tsx` (new).
- `app/dashboard/operators/list/page.tsx` (new).
- `app/api/institutions/operators/route.ts`, `[id]/activate/route.ts`, `[id]/deactivate/route.ts` (new).

## Tasks

- [x] 1. Backend: `contact` in institution registration (schema, service, router)
- [x] 2. Backend: `GET /institutions/operators` (schemas, service, router)
- [x] 3. Config: `OPERATOR_INVITATION_URL` in `.env.example` and `.env`
- [x] 4. Frontend: types and API clients (`auth.ts`, `institutions.ts`, `operators.ts`)
- [x] 5. Frontend: "Contacto" field in `InstitutionDetailsForm`
- [x] 6. Frontend: `useOperatorRegistration`, `OperatorDetailsForm` and `/register/operator` page
- [x] 7. Frontend: proxy routes for list, activate and deactivate
- [x] 8. Frontend: `/dashboard/operators/list` page with `ListItems` and `Confirmation`
- [x] 9. Docs: `development_endpoints.md`
