# Requirements Document

## Introduction

This feature lets an institution `admin` invite operators by email, lets an
invited person register as an `operator` of that institution, and lets the
`admin` activate or deactivate operators.

- Frontend: an "Adicionar" entry in the "Operadores" menu, visible only to
  the `admin` role.
- Backend: four routes (`invite`, `register_operator`, `activate_operator`,
  `deactivate_operator`) plus a new `users.contact` column and the migration
  that creates the `invitations` table.

Rules inherited from the project steering files:

- Every route returns the envelope `{success, message, local}` (see `response_pattern.md`).
- No N+1 queries: use batching, joins and bulk statements (see `rules.md`).
- No backward-compatibility code: the project is not in production.
- Frontend uses the font tokens in `frontend/src/app/globals.css` and reuses `frontend/src/components/common`.

## Findings From the Existing Code

These findings drive several decisions below.

1. `Verification` (`users/models.py`) has no institution column, so it cannot
   store the `institution` the user asked for. The `Invitation` model
   (`institutions/models.py`) already has `email`, `code_hash`, `valid_till`,
   `status` and `institution_id`. It is not used anywhere and has no Alembic
   migration, so the `invitations` table does not exist yet.
2. `Invitation` has `email` declared `unique=True` plus a composite
   `UniqueConstraint(email, institution_id)`. Together they would block
   re-inviting an email after the first invitation expires, and block
   inviting the same email from two institutions.
3. `hash_verification_code` uses argon2, which is salted. The same code
   produces a different hash each time, so a row cannot be found by hashing
   the received token. Argon2 verification needs the row to be loaded first
   (the existing flow loads it by `email`).
4. `generate_verification_code` returns a 6-digit number (1,000,000 values).
   `register_operator` receives only the token, so the token must identify
   the invitation on its own. A 6-digit number would collide between
   invitations and could be brute-forced.
5. `User.password_hash` is `NOT NULL`, but `register_operator` receives only
   `token`, `name` and `contact`. The operator needs a password to log in
   through `POST /users/login`.
6. `Security.permission("admin")` only checks the `role` claim. It does not
   return the claims, so the institution id has to be read separately.
7. `institutions.service.generate_jwt` does not add the `"type": "normal"`
   claim that `users.service.generate_login_jwt` adds.
8. `institutions/service.py` imports `users/service.py`, so the reverse
   import would be circular.

## Decisions and Assumptions

| #   | Decision / assumption                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| --- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| D1  | **Table.** Invitations are stored in the existing `Invitation` model (table `invitations`), not in `Verification` (finding 1).                                                                                                                                                                                                                                                                                                                                         |
| D2  | **Token.** The token is a plain, high-entropy, URL-safe random string produced by `secrets.token_urlsafe(32)`. It is sent by email and never stored. The database stores only its SHA-256 hex digest in `invitations.code_hash`. `register_operator` hashes the received token with SHA-256 and looks the row up by `code_hash` (unique column). This answers the open question: plain token in the email, hash in the database, lookup by hashing the received token. |
| D3  | **Why not `generate_verification_code`.** Findings 3 and 4 make the 6-digit code with argon2 unusable for a token-only lookup. A new `generate_invitation_token()` and `hash_invitation_token()` are added to `users/service.py`. The existing verification-code functions are left unchanged. SHA-256 is acceptable because the token has 256 bits of entropy, so a salted slow hash adds nothing.                                                                    |
| D4  | **Module placement.** The routes live in the `institutions` module (`/institutions/operators/...`). The data they touch (`Invitation`, `InstitutionMembership`) belongs to `institutions`, and `institutions.service` already imports `users.service` (finding 8). `verify_user_existence`, `contact` and the token helpers live in `users`, because they work on the `User` model.                                                                                    |
| D5  | **Password.** `register_operator` also receives `password` and `confirm_password` (finding 5). The existing `institutions.service.validate_password` rules apply (6–20 characters, at least one special character, both values equal).                                                                                                                                                                                                                                 |
| D6  | **Authorization.** Only a caller whose JWT has `role == "admin"` and `type == "normal"` can call `invite`, `activate_operator` and `deactivate_operator`. The institution is always read from the JWT (`institution_details.id`), never from the request body. `admin_major` (platform admin) is not allowed because it has no institution.                                                                                                                            |
| D7  | **Public route.** `register_operator` is public. The invitation token is the credential.                                                                                                                                                                                                                                                                                                                                                                               |
| D8  | **Activation scope.** `activate_operator` and `deactivate_operator` affect only memberships with `role = operator` in the caller's institution. An admin membership (including the caller's own) cannot be changed with these routes.                                                                                                                                                                                                                                  |
| D9  | **Expiry.** An invitation is valid for 24 hours. `valid_till` is computed in UTC in the service, not with the model's naive `datetime.now()` default.                                                                                                                                                                                                                                                                                                                  |
| D10 | **Re-invite.** Inviting an email that already has a pending invitation for the same institution marks the old one `inactive` and creates a new one.                                                                                                                                                                                                                                                                                                                    |
| D11 | **Link base.** The registration link base comes from the environment variable `OPERATOR_INVITATION_URL` (placeholder value in `.env.example`; the real value is provided later). The link is `<OPERATOR_INVITATION_URL>?token=<token>`. The base must not contain a query string.                                                                                                                                                                                      |
| D12 | **Email normalisation.** Emails are stripped and lower-cased, and duplicates inside one request are removed, before any check.                                                                                                                                                                                                                                                                                                                                         |
| D13 | **Contact format.** `contact` is free text, trimmed, 1–30 characters. No phone-number format is enforced.                                                                                                                                                                                                                                                                                                                                                              |
| D14 | **Verified flag.** An operator created through an invitation is created with `is_active = true` and `is_verified = true`, because receiving the invitation email proves the address.                                                                                                                                                                                                                                                                                   |
| D15 | **Institution status.** The institution status (`pending`, `approved`, ...) does not block invitations or registration.                                                                                                                                                                                                                                                                                                                                                |
| D16 | **Stale JWTs.** Deactivating an operator does not revoke JWTs already issued. They remain valid until they expire (30 minutes). The existing login check blocks new logins only.                                                                                                                                                                                                                                                                                       |
| D17 | **Email delivery failure.** The invitation row is committed before the Celery tasks are queued. If queueing fails, the response is still produced from the committed state. The admin can re-invite (D10).                                                                                                                                                                                                                                                             |
| D19 | **Validation errors.** Request-shape validation failures (malformed email, missing field, invalid UUID) use the FastAPI default validation error, not the Envelope. Business-rule failures always use the Envelope.                                                                                                                                                                                                                                                    |
| D18 | **Frontend scope.** Only the menu entry is in scope (Requirement 1). The invite dialog, the operators list page, the registration page and the Next.js proxy routes are follow-up specs.                                                                                                                                                                                                                                                                               |

## Glossary

- **Operator_API**: The set of FastAPI routes under `/api/v1/institutions/operators` defined by this spec.
- **Invitation**: A row in `invitations` that lets one email register as an operator of one institution.
- **Invitation_Token**: The plain random string sent in the registration link (D2).
- **Token_Hash**: The SHA-256 hex digest of an Invitation_Token, stored in `invitations.code_hash`.
- **Caller**: The authenticated user making a request, identified by the JWT in the `Authorization: Bearer` header.
- **Caller_Institution_Id**: `institution_details.id` from the Caller's JWT.
- **Institution_Admin**: A Caller whose JWT has `role = "admin"` and `type = "normal"`.
- **Envelope**: The response shape `{success, message, local}`; it may be extended with extra fields when there is a payload.
- **Dashboard_Menu**: The component `frontend/src/components/dashboard/DashboardMenu.tsx`, fed by `frontend/src/helpers/menuItems.ts`.

## Requirements

### Requirement 1: "Adicionar" entry in the Operators menu

**User Story:** As an institution admin, I want an "Adicionar" entry in the "Operadores" menu, so that I can start inviting a new operator.

#### Acceptance Criteria

1. WHEN the session role is `admin`, THE Dashboard_Menu SHALL show the sub-links "Adicionar", "Pesquisar" and "Listar", in that order from first to last, under "Operadores", in both the desktop dropdown and the mobile accordion.
2. WHEN an `admin` selects the "Adicionar" sub-link, THE Dashboard_Menu SHALL navigate to `/dashboard/operators/list?action=add`, following the pattern of "Países" → "Adicionar" in `countries.md`.
3. IF the session role is `operator`, `admin_major`, any other value not listed in this requirement, or there is no session role, THEN THE Dashboard_Menu SHALL render neither the "Operadores" group nor any of its sub-links ("Adicionar", "Pesquisar", "Listar").
4. THE `GroupedMenuItem.subLinks` type in `menuItems.ts` SHALL accept a list of two or more sub-links instead of the fixed two-element tuple.
5. THE "Adicionar" sub-link SHALL reuse the existing sub-link rendering and text classes of `DashboardMenu` (desktop dropdown and mobile accordion), so the font tokens in `globals.css` stay in use and no new text class is introduced for it.
6. THE destination page content for `/dashboard/operators/list?action=add` SHALL NOT be implemented in this spec (D18, and Requirement 5 of `menu.md`).

### Requirement 2: Data model and migration

**User Story:** As a developer, I want the schema to support operator contact data and invitations, so that the routes have the storage they need.

#### Acceptance Criteria

1. THE `User` model SHALL have a column `contact` of type `VARCHAR(30)`, nullable, with no default value, because admins created earlier have no contact. The database SHALL reject a `contact` value longer than 30 characters.
2. THE `Invitation` model SHALL have these columns:
   - `id`: UUID primary key.
   - `email`: `VARCHAR(255)`, not null.
   - `code_hash`: `VARCHAR(64)`, not null, unique.
   - `valid_till`: `TIMESTAMPTZ`, not null.
   - `status`: `VerificationStatus`, not null, default `pending`. It is stored as `VARCHAR(20)`, like `verifications.status`.
   - `institution_id`: FK to `institutions.id`, not null, with no cascading delete.
   - `created_at`: `TIMESTAMPTZ`, not null, populated automatically on insert.
3. THE `Invitation` model SHALL NOT declare `unique=True` on `email` and SHALL NOT declare `UniqueConstraint(email, institution_id)`, so that the database accepts two `invitations` rows with the same `email` and `institution_id` when at most one of them has status `pending`.
4. THE `invitations` table SHALL have a partial unique index on `(email, institution_id)` for rows whose `status` is pending, so that an institution has at most one pending invitation per email. The index predicate SHALL use the value SQLAlchemy persists for the enum (member name `PENDING`, as in the existing migrations). Inserting a second pending row with the same `email` and `institution_id` SHALL fail with a unique-violation error. Inserting a pending row SHALL succeed when the only other rows with the same `email` and `institution_id` have status `used` or `inactive`, or when the same `email` is pending for a different `institution_id`.
5. THE `invitations` table SHALL have a non-unique index on `email` to support the existence and re-invite queries.
6. THE Alembic migration SHALL revise the current head `44ccd0fe7568`, add `users.contact`, and create `invitations` with its indexes. Existing `users` rows SHALL have `contact` equal to NULL after the upgrade. Its `downgrade()` SHALL drop the `invitations` table with its indexes and drop `users.contact`, leaving the schema identical to the schema at revision `44ccd0fe7568`. Running upgrade, downgrade, and upgrade again on a database at `44ccd0fe7568` SHALL complete without error.
7. THE `backend/alembic/env.py` file SHALL import `Invitation` so autogenerate sees the table. After the migration is applied, running Alembic autogenerate SHALL detect no schema differences.
8. IF an `invitations` table already exists when the migration runs (for example, one created manually in a development database, since no migration existed before this spec), THEN THE Alembic migration SHALL abort with a database error indicating the table already exists. It SHALL roll back its changes, so `users.contact` is not added and the database stays at revision `44ccd0fe7568`.

### Requirement 3: Caller authorization and institution extraction

**User Story:** As a platform owner, I want only institution admins to manage operators of their own institution, so that tenants stay isolated.

#### Acceptance Criteria

1. THE routes `invite`, `activate_operator` and `deactivate_operator` SHALL be protected with `Security.permission("admin")`, and a request whose token is missing, invalid, expired, or has a `role` claim other than `admin` SHALL be rejected with HTTP 401 and the `detail` defined in criterion 3, before the route body runs.
2. WHEN a protected route is invoked, THE FastAPI dependency in `app/core/jwt.py` SHALL read the bearer token, call `jwt_extract_fields`, and return `institution_details.id` converted to a `UUID`.
3. IF the token is missing, invalid, expired, has `type` other than `normal`, has no `institution_details.id`, or has an `institution_details.id` that is not a valid UUID string, THEN THE dependency SHALL raise HTTP 401 with `detail = {"success": false, "message": "Unauthorised access.", "local": "permission"}` (identical to `Security.permission`), and THE route body SHALL NOT run and no data SHALL be created or changed.
4. THE routes `invite`, `activate_operator` and `deactivate_operator` SHALL use only the `UUID` returned by the dependency as the institution for every read and write, SHALL NOT declare an institution id parameter in the request body, path or query, and SHALL ignore any institution id value the caller sends in those locations.
5. WHEN a request to `register_operator` is received, THE route SHALL process it without checking for a JWT, so the outcome is the same whether the `Authorization` header is absent, present with a valid token, or present with an invalid token (D7).

### Requirement 4: `verify_user_existence`

**User Story:** As a developer, I want one function that splits emails into existing and non-existing users, so that invite and registration share the same check.

#### Acceptance Criteria

1. THE function `verify_user_existence(db, emails)` in `users/service.py` SHALL accept either a single email string or a list of email strings, and SHALL treat a single string as a list containing that one email.
2. WHEN `verify_user_existence` is called with at least one non-empty email after normalisation (D12), THE function SHALL execute exactly one query on the `users` table using `email IN (...)`, regardless of the number of emails.
3. WHEN `verify_user_existence` is called, THE function SHALL return a structure with two lists, `existing` and `non_existing`. Each list SHALL contain normalised, de-duplicated emails (D12). `existing` SHALL contain every normalised input email that matches a row in `users`. `non_existing` SHALL contain every normalised input email that matches no row.
4. FOR ALL inputs, THE union of `existing` and `non_existing` SHALL equal the set of normalised input emails, and the two lists SHALL be disjoint (partition property).
5. THE function SHALL treat a user as existing regardless of the values of `is_active` and `is_verified`, and regardless of whether the user has any institution membership or what its status is.
6. THE function SHALL order the emails in each list by the position of their first occurrence in the input.
7. IF the input is an empty list, or every entry is empty after stripping, THEN THE function SHALL return `existing` and `non_existing` as empty lists and SHALL execute no database query.
8. IF the database query raises an error, THEN THE function SHALL propagate the error to the caller, SHALL return no partial result, and SHALL leave the database state unchanged.

### Requirement 5: `invite`

**User Story:** As an institution admin, I want to invite one or up to 20 people by email, so that they can register as operators of my institution.

Route: `POST /api/v1/institutions/operators/invite`

Request: `{"email": "<email>" | ["<email>", ...]}`

Response: Envelope with `local = "operator_invitation"`, extended with `invited: list[str]` and `already_exists: list[str]`.

#### Acceptance Criteria

1. THE request schema SHALL accept `email` as either one `EmailStr` or a list of `EmailStr`, and the service SHALL convert it, before any other check, to a list in which each email is stripped, lower-cased and de-duplicated, keeping the order of first occurrence (D12).
2. IF the de-duplicated list is empty, THEN THE Operator_API SHALL return `success = false` with the message "At least one email is required." and SHALL create no invitation.
3. IF the de-duplicated list has more than 20 emails, THEN THE Operator_API SHALL return `success = false` with the message "A maximum of 20 emails is allowed." and SHALL create no invitation.
4. IF the list passes criteria 2 and 3 and the environment variable `OPERATOR_INVITATION_URL` is not set or is an empty string, THEN THE Operator_API SHALL return `success = false` with the message "Invitation link is not configured." and SHALL create no invitation.
5. WHEN the list holds 1 to 20 valid emails and `OPERATOR_INVITATION_URL` is set, THE Operator_API SHALL call `verify_user_existence` once with the whole list and SHALL split the emails into those that belong to a user and those that do not.
6. WHEN an email already belongs to a user, THE Operator_API SHALL report it in `already_exists` and in the message as "User already exists", and SHALL NOT create an invitation for it.
7. WHEN an email does not belong to a user, THE Operator_API SHALL create an Invitation with `email`, `institution_id = Caller_Institution_Id`, `code_hash = Token_Hash`, `status = pending` and `valid_till = now(UTC) + 24 hours`.
8. WHEN an email does not belong to a user, THE Operator_API SHALL generate a distinct Invitation_Token for it with `generate_invitation_token()`, SHALL store only its Token_Hash, and SHALL NOT include the Invitation_Token in the response (D2, D3).
9. WHEN at least one email does not belong to a user, THE Operator_API SHALL create all invitations of the request with a single bulk insert statement, not one insert per email.
10. WHEN at least one email does not belong to a user, THE Operator_API SHALL, before the insert, mark every Invitation with `status = pending`, `institution_id = Caller_Institution_Id` and an `email` among those emails as `inactive` with a single `UPDATE ... WHERE email IN (...)` statement, and SHALL leave Invitations of other institutions unchanged (D10).
11. THE Operator_API SHALL run the existence check, the update and the insert in one transaction, and SHALL use at most three database statements per request: one existence check, one update and one insert. The update and the insert SHALL be skipped when every email already belongs to a user.
12. WHEN the transaction commits with at least one created invitation, THE Operator_API SHALL queue one `send_email_task` per created invitation with `to = [email]`.
13. THE email subject SHALL be "Kiola Messenger - Operator Invitation" (ASCII hyphen, because the SMTP client does not encode non-ASCII headers).
14. THE email body SHALL be the template below, with `{link}` replaced by `<OPERATOR_INVITATION_URL>?token=<Invitation_Token>`.
15. WHEN at least one invitation is created, THE response SHALL have `success = true` and a message in the form "Invite sent to: a@x.com, b@x.com. User already exists: c@x.com", where the emails in each part are separated by ", ". The ". User already exists: ..." part SHALL be omitted when `already_exists` is empty.
16. WHEN no invitation is created because every email already exists, THE response SHALL have `success = false`, the message "User already exists: c@x.com" (emails separated by ", "), an empty `invited` list, and no email queued.
17. THE response SHALL have `local = "operator_invitation"` and SHALL list in `invited` and `already_exists` the same emails, in the same order as the normalised list, as in the message. IF the response has `success = false` for any reason other than criterion 16, THEN `invited` and `already_exists` SHALL both be empty lists.
18. IF an unexpected error occurs before the transaction commits, THEN THE Operator_API SHALL roll back the transaction, create no invitation, queue no email, and return `success = false` with the message "Something went wrong: <detail>".
19. IF queueing a `send_email_task` fails after the transaction has committed, THEN THE Operator_API SHALL keep the committed invitations and SHALL return the response built from the committed state as in criterion 15 (D17).

Email body template:

```text
Kiola Messenger

You have been invited to join Kiola Messenger. Use this link to register:

{link}

This invitation expires in 24 hours. If you did not expect it, please ignore this email.
```

### Requirement 6: `register_operator`

**User Story:** As an invited person, I want to register with my invitation link, so that I become an operator of the inviting institution and am logged in.

Route: `POST /api/v1/institutions/operators/register`

Request: `{"token", "name", "contact", "password", "confirm_password"}`

Response: Envelope with `local = "operator_registration"`, extended with `access_token` on success.

#### Acceptance Criteria

1. THE request schema SHALL require `token` (1–512 characters), `name` (1–150 characters after trimming leading and trailing whitespace), `contact` (1–30 characters after trimming leading and trailing whitespace), `password` and `confirm_password`.
2. WHEN a request passes schema validation, THE Operator_API SHALL call `institutions.service.validate_password(password, confirm_password)` before loading the Invitation, and IF it returns false (password and confirm_password differ, password length is outside 6–20 characters, or password has no special character), THEN THE Operator_API SHALL return `success = false` with `local = "operator_registration"` and the message "Invalid password!", without creating or changing any record.
3. WHEN the password check passes, THE Operator_API SHALL compute the SHA-256 Token_Hash of the received token and load the Invitation by `code_hash` with its institution in the same query (`joinedload(Invitation.institution, innerjoin=True)`).
4. IF no Invitation matches, or its `status` is not `pending`, or `valid_till` is not later than now (UTC), THEN THE Operator_API SHALL return `success = false` with `local = "operator_registration"` and the message "Invalid or expired invitation.", without creating or changing any record. The message SHALL be identical for all three cases.
5. THE Operator_API SHALL lock the Invitation row (`with_for_update(of=Invitation)`) when loading it and SHALL evaluate the `status` and `valid_till` checks of criterion 4 on the locked row, so that when two simultaneous requests carry the same token, exactly one succeeds and the other returns the "Invalid or expired invitation." response.
6. WHEN the Invitation check passes, THE Operator_API SHALL call `verify_user_existence` with the Invitation's email, and IF a User with that email exists, THEN THE Operator_API SHALL return `success = false` with `local = "operator_registration"` and the message "User already exists!", leave the Invitation `status` as `pending`, and create no record.
7. WHEN the User-existence check passes, THE Operator_API SHALL, in one transaction: create the `User` (`full_name` = trimmed `name`, `email` from the Invitation, `contact` = trimmed `contact`, `password_hash` from `hash_password`, `is_active = true`, `is_verified = true`); create an `InstitutionMembership` with `role = operator`, `status = active` and the Invitation's `institution_id`; set the Invitation `status` to `used`. IF any of these three steps fails, THEN THE Operator_API SHALL persist none of them.
8. IF the database rejects the insert because the email was created concurrently (unique violation), THEN THE Operator_API SHALL roll back, leave the Invitation `status` as `pending`, and return `success = false` with `local = "operator_registration"` and the message "User already exists!".
9. WHEN the transaction commits, THE Operator_API SHALL create the access token with `institutions.service.generate_jwt(user, institution, membership)` and return `success = true`, `local = "operator_registration"`, the token in `access_token`, and the message "Operator registered successfully!".
10. THE function `institutions.service.generate_jwt` SHALL add `"type": "normal"` to its payload so the token has the same claims as the one from `generate_login_jwt` (finding 7). No other claim SHALL change.
11. IF an unexpected error occurs, THEN THE Operator_API SHALL roll back, leave the Invitation `status` as `pending`, and return `success = false` with `local = "operator_registration"` and the message "Something went wrong: <detail>", where `<detail>` does not contain the token, the password or the password hash.

### Requirement 7: `activate_operator`

**User Story:** As an institution admin, I want to reactivate an operator of my institution, so that the operator can use the platform again.

Route: `PATCH /api/v1/institutions/operators/{user_id}/activate`

Response: Envelope with `local = "operator_activation"`.

#### Acceptance Criteria

1. THE route SHALL take `user_id` as a `UUID` path parameter and SHALL use the Caller_Institution_Id from the JWT (Requirement 3).
2. WHEN the route is called with a valid `user_id`, THE Operator_API SHALL change the matching membership with one statement: `UPDATE institution_memberships SET status = 'active' WHERE user_id = :user_id AND institution_id = :caller_institution_id AND role = 'operator'`, regardless of the membership's current status, and use the affected row count to decide the outcome.
3. WHEN the affected row count is 1, THE response SHALL have `success = true`, `local = "operator_activation"` and the message "Operator activated successfully!".
4. WHEN the matching membership already has `status = 'active'`, THE response SHALL be identical to the response in criterion 3 (idempotent), and the membership SHALL remain `active`.
5. IF the affected row count is 0 (unknown user, membership in another institution, or an admin membership), THEN THE response SHALL have `success = false`, `local = "operator_activation"` and the message "Operator not found!", and no membership SHALL be modified. The message SHALL be the same for all three cases so that other institutions' data is not revealed.
6. IF the `user_id` path parameter is not a valid UUID, THEN THE Operator_API SHALL reject the request with an error response indicating that `user_id` is invalid, and no membership SHALL be modified.
7. IF an unexpected error occurs, THEN THE Operator_API SHALL roll back so that no membership is modified, and return `success = false`, `local = "operator_activation"` and the message "Something went wrong: <detail>", where `<detail>` is a short description of the error that does not include a stack trace.

### Requirement 8: `deactivate_operator`

**User Story:** As an institution admin, I want to deactivate an operator of my institution, so that the operator can no longer log in.

Route: `PATCH /api/v1/institutions/operators/{user_id}/deactivate`

Response: Envelope with `local = "operator_deactivation"`.

#### Acceptance Criteria

1. WHEN the route is called, THE Operator_API SHALL take `user_id` as a `UUID` path parameter, SHALL use the Caller_Institution_Id from the JWT (Requirement 3), and SHALL change the matching membership with one statement: `UPDATE institution_memberships SET status = 'inactive' WHERE user_id = :user_id AND institution_id = :caller_institution_id AND role = 'operator'`, using the affected row count to decide the outcome.
2. WHEN one row is updated, THE response SHALL have `success = true` and the message "Operator deactivated successfully!".
3. WHEN the operator membership is already inactive, THE response SHALL be the same success response as in criterion 2 and the membership SHALL remain unchanged (idempotent).
4. IF no row matches (unknown user, membership in another institution, or an admin membership), THEN THE response SHALL have `success = false` and the message "Operator not found!". The message SHALL be the same for all three cases so that other institutions' data is not revealed, and no membership SHALL be changed.
5. WHEN `activate_operator` and `deactivate_operator` are called one after the other for the same operator in the caller's institution, THE Operator_API SHALL leave the membership `status` equal to the result of the last call (`active` after activate, `inactive` after deactivate), and SHALL NOT change any other column of the membership or of the user.
6. IF the caller's JWT is missing, invalid, expired, or does not have `role = admin` and `type = normal`, THEN THE Operator_API SHALL reject the request as unauthorised (Requirement 3) and SHALL NOT change any membership.
7. WHEN an operator's membership `status` is `inactive`, THE login flow SHALL reject a new login attempt by that operator with `success = false` and without an `access_token`. Access tokens already issued SHALL remain valid until they expire (30 minutes).
8. IF an unexpected error occurs, THEN THE Operator_API SHALL roll back, leave the membership `status` unchanged, and return `success = false` with the message "Something went wrong: <detail>".

### Requirement 9: Configuration and shared quality rules

**User Story:** As a developer, I want the feature to follow project conventions, so that it fits the codebase and is easy to maintain.

#### Acceptance Criteria

1. THE file `backend/.env.example` SHALL contain the entry `OPERATOR_INVITATION_URL=http://localhost:3000/register/operator`. The value SHALL be an absolute `http` or `https` URL and SHALL NOT contain a query string (D11).
2. THE Operator_API SHALL return the Envelope `{success, message, local}` from every route in this spec, with `local` set to `operator_invitation`, `operator_registration`, `operator_activation` or `operator_deactivation` for the route that produced it. This applies to success responses, to every failure caused by a business rule, and to unexpected errors (message "Something went wrong: <detail>"). The exceptions are the authorisation failure defined in Requirement 3 criterion 3, which carries the Envelope fields in the error detail, and request-shape validation failures (malformed email, missing field, invalid UUID), which use the FastAPI default validation error.
3. THE Operator_API SHALL execute, for each single request, at most one database statement for each of these operations:
   - the existence check (`verify_user_existence`);
   - the re-invite update of pending invitations;
   - the invitation bulk insert, for any number of emails from 1 to 20;
   - the invitation lookup by Token_Hash, which includes the institution join and the row lock;
   - the membership status change.
4. THE new production backend code for this spec SHALL be added or modified only in these files, relative to `backend/`: `app/modules/users/models.py`, `app/modules/users/service.py`, `app/modules/institutions/models.py`, `app/modules/institutions/schemas.py`, `app/modules/institutions/service.py`, `app/modules/institutions/router.py`, `app/core/jwt.py`, one new revision file in `alembic/versions/`, `alembic/env.py` and `.env.example`. Test files under `tests/` are excluded from this restriction.
5. THE Operator_API SHALL write all code comments, docstrings and response messages in English.
6. FOR ALL Invitation_Tokens produced by `generate_invitation_token()`, THE function `hash_invitation_token()` SHALL satisfy these properties:
   - Hashing the same token twice (at invite time and at registration time) SHALL return the same 64-character lowercase hexadecimal string.
   - Across a test run of 1,000 generated tokens, all tokens SHALL be distinct and all Token_Hash values SHALL be distinct.

## Design Notes

### Backend files

- `backend/app/modules/users/models.py`: add `contact`.
- `backend/app/modules/users/service.py`: add `verify_user_existence(db, emails)`, `generate_invitation_token()` (`secrets.token_urlsafe(32)`), `hash_invitation_token(token)` (`hashlib.sha256(...).hexdigest()`), and an email-normalising helper. `verify_user_existence` returns a small `NamedTuple`/`dataclass` with `existing` and `non_existing`.
- `backend/app/modules/institutions/models.py`: change `Invitation` as in Requirement 2 and make `institution_id` non-nullable.
- `backend/app/modules/institutions/schemas.py`: `OperatorInviteRequest`, `OperatorInviteResponse`, `OperatorRegistrationRequest`, `OperatorRegistrationResponse`, `OperatorStatusResponse`.
- `backend/app/modules/institutions/service.py`: `invite_operators`, `register_operator`, `set_operator_status` (shared by activate and deactivate), `generate_jwt` change.
- `backend/app/modules/institutions/router.py`: the four routes. Route handler names are `invite_operators`, `register_operator`, `activate_operator`, `deactivate_operator`. The router for the three admin routes uses `dependencies=[Security.permission("admin")]` (a sub-router or per-route dependency, since `register_operator` is public).
- `backend/app/core/jwt.py`: caller institution dependency (Requirement 3).
- `backend/alembic/versions/<new>_add_contact_and_create_invitations.py` and `backend/alembic/env.py`.
- `backend/.env.example`: `OPERATOR_INVITATION_URL`.
- `docs/development_endpoints.md`: document the four routes.

### Frontend files

- `frontend/src/helpers/menuItems.ts`: relax the `subLinks` type and add the "Adicionar" sub-link to `OPERATORS`.

### Sequence summary

```text
invite:    JWT -> institution_id -> normalise emails -> verify_user_existence (1 SELECT)
           -> expire old pending (1 UPDATE) -> bulk insert (1 INSERT) -> commit
           -> send_email_task.delay x N -> envelope
register:  token -> sha256 -> SELECT invitation + institution FOR UPDATE
           -> verify_user_existence -> INSERT user, membership; UPDATE invitation -> commit
           -> generate_jwt -> envelope with access_token
(de)activate: JWT -> institution_id -> UPDATE membership ... WHERE user, institution, role=operator -> envelope
```

## Out of Scope

- The invite dialog, operators list page, "Pesquisar" page, operator registration page, and Next.js proxy routes (D18).
- Listing operators, resending an invitation from a list, and revoking an invitation without re-inviting.
- Revoking already issued JWTs (D16) and rate limiting `register_operator`.
- Changing the existing verification-code flow.

## Test Plan (backend/tests)

- `verify_user_existence`: partition property over random email sets (Requirement 4.4), case-insensitive match, single query.
- Token helpers: hash round-trip and uniqueness (Requirement 9.6).
- `invite`: mixed existing/new emails, more than 20 emails, duplicates, missing `OPERATOR_INVITATION_URL`, re-invite replaces the pending row, non-admin and `admin_major` callers get 401, one Celery task per created invitation.
- `register_operator`: success path creates user, operator membership, marks the invitation `used`, and returns a JWT with `role = operator` and `type = normal`; expired, used, unknown and inactive tokens return the same message; the same token cannot be used twice; existing email returns "User already exists!".
- `activate_operator` / `deactivate_operator`: success, idempotency, operator of another institution returns "Operator not found!", admin membership returns "Operator not found!", non-admin caller gets 401.

## Status

- [x] Backend: migration, models, services, routes
- [ ] Backend: tests (`backend/tests/` is still empty; not written yet)
- [x] Frontend: "Adicionar" menu entry
- [x] Docs: `development_endpoints.md`
