Institution Registration — Task 3

Router: Institution Registration
Location: app/modules/institutions/router.py
Endpoint: POST /institutions/institution-registration

Request schema (institutions/schemas.py):

- full_name: str
- email: EmailStr
- password: str
- confirm_password: str
- verification_code: str
- institution_name: str
- institution_type: InstitutionType [government, ngo, healthcare, education, other]
- institution_country: str
- institution_description: str | None

Flow (institutions/service.py):

1. service.validate_password(password, confirm_password)
   - Length between 6 and 20 characters.
   - At least 1 special character.
   - password == confirm_password.
   - If invalid -> {"success": false, "message": "Invalid password!", "local": "institution_registration"}

2. Verify email verification code:
   - Look up Verification by email + status=pending + valid_till > now().
   - If not found -> {"success": false, "message": "Invalid verification code.", "local": "institution_registration"}
   - Compare received code against verification_code_hash via
     users.service.verify_verification_code(code, hash).
   - If no match -> {"success": false, "message": "Invalid verification code.", "local": "institution_registration"}
   - If match -> mark Verification.status = used.

3. service.create_institution(...)
   - Create User (full_name, email, password_hash via users.service password hashing,
     is_active=True, is_verified=True).
   - Create Institution (name, type, country, description, status=pending).
   - Create InstitutionMembership (user_id, institution_id, role=admin).
   - All three writes happen in a single DB transaction (rollback on any failure).

4. service.generate_jwt(user, institution, membership)
   - Payload:
     {
     "name": user.full_name,
     "user_id": user.id,
     "role": membership.role,
     "institution_details": {
     "id": institution.id,
     "name": institution.name,
     "status": institution.status
     },
     "exp": now + 30 minutes
     }

5. Response:
   {"success": true, "message": "Institution registered successfully!", "local": "institution_registration"}
   (JWT returned alongside, e.g. as `access_token` in the response body or an HTTP header — to be
   decided when implementing the schema.)

Error handling:

- Any unexpected failure during steps 1-4 ->
  {"success": false, "message": "Something went wrong: <detail>", "local": "institution_registration"}

Notes:

- All error/success messages are in English (per project convention: code and specs in English).
- Future note (not implemented now): a `choose_institution` JWT type may be introduced later,
  for login flows where a user belongs to more than one institution. Not in scope for this task.

Future note — Admin model (not implemented in this task, for login design reference):

- Model Admin (table: admins), app/modules/users/models.py
  - id: UUID PRIMARY KEY
  - user_id: UUID NOT NULL UNIQUE FK -> users.id
  - role: VARCHAR(20) NOT NULL DEFAULT 'admin_major' (enum, native_enum=False)
  - created_at: TIMESTAMPTZ NOT NULL
- Login flow (future): if User has an Admin record -> generate_jwt(type="super").
  If User has exactly one InstitutionMembership -> generate_jwt(type="normal").
  If User has multiple InstitutionMemberships -> generate_jwt(type="choose_institution").
- MembershipRole enum gets a reserved value: ADMIN_MAJOR = "admin_major" (not assigned via
  InstitutionMembership — only via the Admin model above).

## Status

- [x] `validate_password` (6 to 20 characters, 1 special character, matches confirmation)
- [x] Email verification code check
- [x] `create_institution` (User, Institution and admin Membership in one transaction)
- [x] `generate_jwt` (30 minutes); the token is returned as `access_token` in the response body
- [x] `POST /institutions/institution-registration` returns the `{success, message, local}` envelope
