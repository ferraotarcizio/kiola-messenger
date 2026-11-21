Login Route — Task 6

Depends on: registration_route.md (User, Institution, InstitutionMembership models),
response_pattern.md (steering)

Prerequisite fix (institution_registration, not login):

- institutions/service.py must check if a User with the given email already exists
  BEFORE creating it. If it exists ->
  {"success": false, "message": "User already exists!", "local": "institution_registration"}

New model: Admin
Location: app/modules/users/models.py
Table: admins

- id: UUID PRIMARY KEY
- user_id: UUID NOT NULL UNIQUE FK -> users.id
- role: VARCHAR(20) NOT NULL DEFAULT 'admin_major' (Python enum, native_enum=False)
- created_at: TIMESTAMPTZ NOT NULL

New enum: AdminRole (app/modules/users/enums.py)

- ADMIN_MAJOR = "admin_major"

Note: MembershipRole.ADMIN_MAJOR (previously reserved in registration_route.md) is removed
from InstitutionMembership — admin_major only exists via the Admin model, never via
InstitutionMembership (a platform admin does not belong to any institution).

Router: Login
Location: app/modules/users/router.py
Endpoint: POST /users/login

Request schema (users/schemas.py):

- email: EmailStr
- password: str

Flow (users/service.py):

1. Look up User by email.
   - If not found -> {"success": false, "message": "User not found!", "local": "login"}
2. Check user.is_active.
   - If False -> {"success": false, "message": "User is not active!", "local": "login"}
3. Check user.is_verified.
   - If False -> {"success": false, "message": "User is not verified!", "local": "login"}
4. Verify password via users.service.verify_password(password, user.password_hash).
   - If no match -> {"success": false, "message": "Invalid password!", "local": "login"}
5. Look up InstitutionMembership by user_id.
   - If found (exactly one) -> generate_jwt(type="normal") with payload:
     {
     "name": user.full_name,
     "user_id": user.id,
     "role": membership.role,
     "institution_details": {"id": ..., "name": ..., "status": ...},
     "exp": now + 30 minutes
     }
   - If more than one membership found -> generate_jwt(type="choose_institution")
     (payload shape to be defined when multi-institution support is implemented;
     not required for this task since registration only ever creates one membership).
   - If zero memberships found -> look up Admin by user_id.
     - If found -> generate_jwt(type="super") with payload:
       {
       "name": user.full_name,
       "user_id": user.id,
       "role": "admin_major",
       "exp": now + 30 minutes
       }
     - If not found either -> {"success": false, "message": "User not found!", "local": "login"}

6. Response on success:
   {"success": true, "message": "Login successful!", "local": "login", "access_token": "..."}

Error handling:

- Any unexpected failure -> {"success": false, "message": "Something went wrong: <detail>", "local": "login"}

Notes:

- All messages in English, per response_pattern.md steering.
- Password check happens AFTER is_active/is_verified checks, per the agreed order (1-2-3-4).

## Status

- [x] `institution_registration` rejects an existing email with "User already exists!"
- [x] `Admin` model and `AdminRole` enum (now in `app/modules/admin/`, with a migration)
- [x] `POST /users/login` with the checks in order: user, active, verified, password
- [x] JWT by type: `normal` (one membership), `choose_institution` (several), `super` (admin record)
- [x] Failures return the `{success, message, local}` envelope
