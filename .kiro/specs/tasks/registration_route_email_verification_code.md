Request code to verify email — Task 2 (Email Verification)

Router 1: Email Verification
Location: app/modules/users/router.py
Endpoint: POST /users/email-verification

Request schema (schemas.py):

- email: EmailStr (validated via Pydantic, not manual regex)
- turnstile_code: str

Flow (service.py):

1. Pydantic validates `email` format at the schema level (EmailStr).
   - If invalid -> FastAPI returns 422 automatically (no custom service call needed).
2. service.validate_turnstile_code(turnstile_code)
   - Calls Cloudflare Turnstile siteverify API (app/integrations/turnstile/).
   - If invalid -> error response:
     {"success": false, "message": "Invalid turnstile code!", "local": "email_verification"}
3. service.invalidate_pending_verifications(email)
   - Sets status=inactive on any existing pending Verification for this email.
4. service.generate_verification_code()
   - Returns a random 6-digit numeric string, zero-padded, e.g. "004213".
5. service.hash_verification_code(code)
   - One-way hash (argon2 via pwdlib). No decode — verification is done by
     re-hashing the incoming code and comparing, never by "decoding" the stored hash.
6. Create Verification row:
   - email, verification_code_hash, status=pending, valid_till=now()+10min, created_at
7. Enqueue Celery task to send the email asynchronously (app/workers/).
8. Return: {"success": true, "message": "Verification code sent!", "local": "email_verification"}

Model: Verification (models.py, app/modules/users/)
Table: verifications

- id: UUID PRIMARY KEY
- email: VARCHAR(255) NOT NULL
- verification_code_hash: VARCHAR(255) NOT NULL
- status: VARCHAR(20) NOT NULL DEFAULT 'pending' [pending, used, inactive] (Python enum, native_enum=False)
- valid_till: TIMESTAMPTZ NOT NULL
- created_at: TIMESTAMPTZ NOT NULL

Note: verification_code is NOT stored in plaintext. Only the hash is persisted.

Service functions (app/modules/users/service.py):

- validate_turnstile_code(token: str) -> bool
- invalidate_pending_verifications(email: str) -> None
- generate_verification_code() -> str (6 digits, zero-padded, numeric)
- hash_verification_code(code: str) -> str
- verify_verification_code(code: str, code_hash: str) -> bool

Reusable email integration (app/integrations/email/):

- send_email(to: list[str], subject: str, content: str) -> None
- Called from a Celery task in app/workers/ (async dispatch, not called directly from the router).

Email content (English, UK spelling):

- Subject: "Kiola Messenger — Email Verification Code"
- Content:
  "Kiola Messenger

  Use this code to activate your institution's account and start using Kiola Messenger.

  {code}

  This code expires in 10 minutes. If you did not request this, please ignore this email."

Turnstile integration (app/integrations/turnstile/):

- Cloudflare Turnstile siteverify endpoint.
- Secret key and site key stored in .env / .env.example as TURNSTILE_SECRET_KEY and
  TURNSTILE_SITE_KEY (test keys for now, to be replaced with production keys later).
- Site key is also required on the frontend widget (to be documented in frontend .env.example).

Verification code re-request rule:

- If a pending, non-expired Verification already exists for the same email, it is
  invalidated (status -> inactive) before creating the new pending one.

## Status

- [x] `Verification` model and migration
- [x] Service functions (`validate_turnstile_code`, `invalidate_pending_verifications`, code generation, hash and verify)
- [x] `POST /users/email-verification`
- [x] Email integration (`app/integrations/email/`) and Celery task (`app/workers/email_tasks.py`)
- [x] Turnstile integration (`app/integrations/turnstile/`)
