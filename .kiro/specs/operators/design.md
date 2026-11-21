# Design Document

## Overview

The routes live in the `institutions` module (`/institutions/operators/...`), except the name search, which lives in `users` (`/users/search`). The `invitations` table stores invitations; the token is random and only its hash is stored, so the registration route finds the invitation by hashing the received token.

## Architecture

```mermaid
sequenceDiagram
    participant A as Admin (browser)
    participant API as FastAPI
    participant DB as PostgreSQL
    participant Q as Celery
    participant O as Operator
    A->>API: POST /operators/invite
    API->>DB: existence check, expire old, bulk insert (one transaction)
    API->>Q: one email task per invitation
    Q-->>O: email with ?token=
    O->>API: POST /operators/register (token)
    API->>DB: lock invitation, create user + membership, mark used
    API-->>O: access_token
```

## Components and Interfaces

Backend:

- `users/service.py`: `generate_invitation_token()` (`secrets.token_urlsafe(32)`), `hash_invitation_token()` (SHA-256), `normalize_emails()`, `verify_user_existence()` (one `email IN (...)` query), `search_users()`.
- `institutions/service.py`: `invite_operators`, `register_operator`, `set_operator_status`, `list_operators`.
- `institutions/router.py`: `invite`, `list_operators`, `register_operator`, `activate_operator`, `deactivate_operator`.
- `users/router.py`: `search_users`.

Frontend:

- Pages `app/dashboard/operators/list` and `app/register/operator`; components `OperatorInvitationForm`, `OperatorDetailsForm`, `SearchUserDialog`.
- API client `lib/api/operators.ts`; route handlers under `app/api/institutions/operators/**` and `app/api/users/search`.

## Data Models

`invitations`: email, `code_hash` (unique, 64 characters), `valid_till`, status, institution id. A partial unique index on (email, institution id) where status is pending allows at most one pending invitation per email and institution. `users.contact` holds the operator contact. A trigram GIN index on `users.full_name` supports the search.

## Design Decisions

- **SHA-256, not argon2.** The token has 256 bits of entropy, and a fast unsalted hash lets the row be found by hash.
- **Institution from the JWT.** No route accepts an institution id from the client.
- **Row lock.** `register_operator` loads the invitation `FOR UPDATE`, so a token can only be used once.
- **Same message for bad tokens.** Unknown, used, inactive and expired tokens are indistinguishable.
- **Commit before email.** Invitations are committed before tasks are queued; if queueing fails the admin can invite again.
- **Page, not dialog, for the list.** Dialogs are only used for short forms.

## Error Handling

Business failures return the envelope with `success: false`. Malformed requests (bad email, missing field) use the FastAPI validation response. Unexpected errors return "Something went wrong: <detail>" and roll back.
