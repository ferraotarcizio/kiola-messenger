# Design Document

## Overview

Backend modules `users`, `institutions` and `admin` hold the data and routes. Shared JWT and permission helpers live in `app/core`. The frontend keeps the JWT in an httpOnly cookie set by a Next.js route handler.

## Architecture

```mermaid
sequenceDiagram
    participant B as Browser
    participant N as Next.js (route handlers)
    participant A as FastAPI
    participant D as PostgreSQL
    B->>A: POST /users/email-verification
    A->>D: store code hash
    A-->>B: code sent by email (Celery)
    B->>A: POST /institutions/institution-registration
    A->>D: user + institution + membership (one transaction)
    A-->>B: access_token
    B->>N: POST /api/auth/session
    N-->>B: httpOnly cookie
```

## Components and Interfaces

Backend:

- `app/core/security.py`: `create_access_token`, `decode_access_token`, `Security.permission`, `Security.optional_role`.
- `app/core/jwt.py`: `jwt_extract_fields`, `get_caller_institution_id`, `get_caller_identity` (`CallerIdentity(user_id, role, institution_id)`).
- `users/service.py`: Turnstile validation, code generation (6 digits) and hashing (argon2), `authenticate_user`, `generate_login_jwt`.
- `institutions/service.py`: `validate_password` (returns an error message or `None`), `verify_email_code`, `create_institution`, `generate_jwt`.
- `integrations/email` and `integrations/turnstile`, with the Celery task in `app/workers/email_tasks.py`.

Frontend:

- Pages `app/register` and `app/login`; components `EmailVerificationForm`, `VerificationCodeDialog`, `InstitutionDetailsForm`, `LoginForm`, `LoginSideBar`.
- Hooks `useEmailVerification`, `useInstitutionRegistration`, `useLogin`; API clients in `lib/api`.
- `app/api/auth/session/route.ts` sets the cookie; `proxy.ts` redirects `/` to `/login`.

## Data Models

| Table                     | Key columns                                                                   |
| ------------------------- | ----------------------------------------------------------------------------- |
| `users`                   | id, full_name, email (unique), password_hash, contact, is_active, is_verified |
| `institutions`            | id, name, type, country_id, description, status                               |
| `institution_memberships` | user_id, institution_id (unique pair), role, status                           |
| `admins`                  | user_id (unique), role, status                                                |
| `verifications`           | email, verification_code_hash, status, valid_till                             |

## Design Decisions

- **Code hash.** Argon2 is salted, so the verification row is looked up by email and the code is then verified against the hash.
- **No client-side token.** The JWT only exists in the httpOnly cookie. The frontend decodes it on the server for display and never verifies the signature, because the secret exists only on the backend.
- **Platform admin has no membership.** `admin_major` exists only through the `admins` table.
- **Country by id.** Registration takes `institution_country_id` and checks that the country exists before inserting.

## Error Handling

Every failure returns the envelope with its own `local` (`email_verification`, `institution_registration`, `login`, `permission`). Unexpected errors return "Something went wrong: <detail>". Registration writes happen in one transaction with rollback.
