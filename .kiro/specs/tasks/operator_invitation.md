# Operator Invitation Dialog and Snackbar

## Overview

Follow-up to `operators.md` and `operator_registration.md`. It adds the
invitation dialog opened by "Operadores" → "Adicionar" (the item left out of
scope in `operator_registration.md`, D8) and a reusable `Snackbar` component
that shows the result.

Project rules that apply: reuse `components/common` (`Button`, `TextField`),
use the font tokens in `globals.css`, all code and comments in English.

## Decisions

| #   | Decision                                                                                                                                                                                                                                |
| --- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| D1  | **Entry point.** The menu link stays `/dashboard/operators/list?action=add`. The list page opens the dialog while the query param `action=add` is present. Closing the dialog removes the param, so the menu link can open it again.    |
| D2  | **Maximum emails.** The dialog allows at most **20** emails, the same limit as `invite` in `operators.md` (Requirement 5). The user mentioned 25 in the request; the backend limit was kept to avoid a request that is always rejected. |
| D3  | **Snackbar name.** The component is `Snackbar` (`components/common/Snackbar.tsx`), with types `success`, `error` and `warning`, and a 4-second auto-dismiss.                                                                            |
| D4  | **Snackbar owner.** The list page owns the Snackbar, not the dialog, so the message stays visible after the dialog closes.                                                                                                              |
| D5  | **Result mapping.** `success` and no `already_exists` → success "Operators invited successfully!". `success` with `already_exists` → warning with the backend message. `success = false` → error with the backend message.              |
| D6  | **Invalid requests.** Responses without the Envelope (FastAPI 422 for a malformed email, or the 401 `detail` wrapper) are mapped to `success = false` by the API client, so the Snackbar always receives a message.                     |
| D7  | **Hints.** The first field has the hint "Insira o email". The next fields have "Insira o email do segundo operador", "... terceiro operador", and so on, using Portuguese ordinals up to the twentieth.                                 |

## Requirements

### Requirement 1: Invitation dialog

**User Story:** As an institution admin, I want to open a dialog from "Operadores" → "Adicionar" and type the emails to invite, so that I can invite several operators at once.

#### Acceptance Criteria

1. WHEN the operators list page is loaded with `action=add`, THE page SHALL show the `OperatorInvitationForm` dialog (D1).
2. THE dialog SHALL be a centered modal with the title "Convidando operadores", styled like the other dialogs (`text-base font-bold text-blue-900` title, "X" close control).
3. THE dialog SHALL start with one `TextField` (type email) with the hint "Insira o email".
4. THE dialog SHALL have an icon button "+" (`Plus` icon) that adds one more `TextField`, with the hint from D7.
5. THE "+" button SHALL be disabled when the dialog already has 20 fields (D2).
6. THE "Adicionar" button SHALL be disabled until at least one field has text. WHEN clicked, THE dialog SHALL call `POST /institutions/operators/invite` (through the proxy) with the non-empty, trimmed emails, in order.
7. WHILE the request runs, THE "Adicionar" button SHALL show its loading state.
8. WHEN the result is `success`, THE dialog SHALL close. WHEN it is an error, THE dialog SHALL stay open with the typed emails.
9. THE dialog SHALL be closable with the "X" control, which removes `action=add` from the URL (D1).
10. THE dialog SHALL reuse `Button` and `TextField` from `components/common`.

### Requirement 2: Snackbar component

**User Story:** As a user, I want a short message that disappears by itself, so that I see the result of an action without a blocking dialog.

#### Acceptance Criteria

1. THE `Snackbar` component SHALL accept `open`, `message`, `type` (`success` | `error` | `warning`), `onClose` and an optional `duration` (default 4000 ms).
2. WHEN `open` is true, THE component SHALL show the message at the center of the screen (horizontally and vertically), with a style and icon for its `type`.
3. WHEN `open` stays true for `duration` milliseconds, THE component SHALL call `onClose`.
4. THE component SHALL NOT have a close control; it closes only through the auto-dismiss timer.
5. THE component SHALL use the font token `text-body` and the colour tokens `success` and `error`. The `warning` type SHALL use the Tailwind `amber` palette, because there is no warning token.
6. THE component SHALL use `role="status"` (or `role="alert"` for `error`) and SHALL NOT take focus.

### Requirement 3: Invitation result handling

**User Story:** As an institution admin, I want to see whether my invitations were sent, so that I know who still needs attention.

#### Acceptance Criteria

1. THE operators list page SHALL render one `Snackbar` and SHALL set its message and type from the invitation result (D4, D5).
2. WHEN the result has `success = true` and `already_exists` is empty, THE Snackbar SHALL show "Operators invited successfully!" with type `success`.
3. WHEN the result has `success = true` and `already_exists` is not empty, THE Snackbar SHALL show the backend `message` with type `warning`.
4. WHEN the result has `success = false`, THE Snackbar SHALL show the backend `message` with type `error`.
5. WHEN the request itself fails (network error), THE Snackbar SHALL show the error message with type `error`.

### Requirement 4: Authenticated proxy and API client

**User Story:** As a developer, I want the invite call proxied through Next.js, so that the httpOnly session JWT is attached server-side.

#### Acceptance Criteria

1. THE system SHALL provide the route handler `POST /api/institutions/operators/invite`, which reads the JWT with `getSessionToken()`, returns the 401 envelope when there is none, forwards the body to the backend with `Authorization: Bearer <token>`, and returns the backend response unchanged.
2. THE `inviteOperators(emails: string[])` function in `lib/api/operators.ts` SHALL call the proxy and return `OperatorInviteResponse`.
3. WHEN the response has no `success` field (D6), THE function SHALL return `success = false` with the message from `detail.message` when present, or "Invalid request. Check the emails." otherwise.

## Files

Frontend (`frontend/src/`):

- `types/institutions.ts` — `OperatorInviteResponse`.
- `lib/api/operators.ts` — `inviteOperators`.
- `app/api/institutions/operators/invite/route.ts` (new) — `POST` proxy.
- `components/common/Snackbar.tsx` (new).
- `components/registration/OperatorInvitationForm.tsx` (new).
- `app/dashboard/operators/list/page.tsx` — dialog and Snackbar wiring, `Suspense` for `useSearchParams`.

## Tasks

- [x] 1. Frontend: `OperatorInviteResponse` type and `inviteOperators` API client
- [x] 2. Frontend: `POST /api/institutions/operators/invite` proxy route
- [x] 3. Frontend: `Snackbar` common component
- [x] 4. Frontend: `OperatorInvitationForm` dialog
- [x] 5. Frontend: wire the dialog and the Snackbar into `/dashboard/operators/list`
