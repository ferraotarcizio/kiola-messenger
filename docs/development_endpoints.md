# Kiola Messenger — Local Development Endpoints

Services exposed by `docker-compose.yml` for local development.

## API / Swagger

- URL: http://localhost:8000/docs
- Alternative (ReDoc): http://localhost:8000/redoc

## API Routes (v1)

### Users — `app/modules/users/`

- `POST /api/v1/users/email-verification`
  - Body: `{"email": "user@example.com", "turnstile_code": "<cloudflare-turnstile-token>"}`
  - Response: `{"success": bool, "message": str, "local": "email_verification"}`
  - Validates the Turnstile token, generates a 6-digit verification code, stores its hash
    (table `verifications`), and dispatches the email asynchronously via Celery.
  - Turnstile validation is currently commented out in the router (bypassed for local testing).
  - Sent emails can be viewed in Mailpit at http://localhost:8025.

- `GET /api/v1/users/me` (JWT `role=admin`, `operator` or `admin_major`)
  - Profile of the logged-in user. Response: `{"success", "message", "local": "get_profile", "data": {"full_name", "email", "contact", "institution_name", "institution_description", "institution_status", "country_name", "admin_status", "editable_fields"}}` (fields that do not apply to the role are `null`).
- `PATCH /api/v1/users/me` (same roles)
  - Body: any of `{"contact", "institution_description"}`. A field outside the role's `editable_fields` answers `"Unauthorised action!"` (`local: "update_profile"`).

### Institutions / Operators — `app/modules/institutions/`

- `POST /api/v1/institutions/operators/invite` (JWT `role=admin`)
  - Body: `{"email": "a@x.com"}` or `{"email": ["a@x.com", "b@x.com"]}` (max 20).
  - Response: `{"success", "message", "local": "operator_invitation", "invited": [...], "already_exists": [...]}`
  - Creates invitations (valid 24h) for emails without a User and emails
    `<OPERATOR_INVITATION_URL>?token=<token>` via Celery. Only the token SHA-256 is stored.
- `GET /api/v1/institutions/operators` (JWT `role=admin`)
  - Response: `{"success", "message", "local": "list_operators", "data": [{"user_id", "full_name", "email", "contact", "status_membership"}]}`
- `POST /api/v1/institutions/operators/register` (public)
  - Body: `{"token", "name", "contact", "password", "confirm_password"}`
  - Response: `{"success", "message", "local": "operator_registration", "access_token"}`
- `PATCH /api/v1/institutions/operators/{user_id}/activate` (JWT `role=admin`)
  - Response: `{"success", "message", "local": "operator_activation"}`
- `PATCH /api/v1/institutions/operators/{user_id}/deactivate` (JWT `role=admin`)
  - Response: `{"success", "message", "local": "operator_deactivation"}`

- `GET /api/v1/users/search?name=<text>` (JWT `role=admin`)
  - Case-insensitive "contains" search over the operators of the caller's institution
    (institution from the JWT; GIN trigram index `ix_users_full_name_trgm`).
  - Response: `{"success", "message", "local": "search_users", "data": [{"id", "name", "contact", "registered_at", "status_membership"}]}`

## Mailpit (local SMTP catcher)

- SMTP (used by the backend/worker): host `mailpit`, port `1025` — no real emails are sent.
- Web UI (view captured emails): http://localhost:8025

## pgAdmin

- URL: http://localhost:5050
- Login: `admin@kiola.com` / `kiola`
- To connect to the database from inside pgAdmin, use host `kiola-database`
  (container name, not `localhost`), port `5432`, database `kiola`,
  user `kiola`, password `kiola`.

## MinIO Console

- URL: http://localhost:9001
- Login: `minioadmin` / `minioadmin`
