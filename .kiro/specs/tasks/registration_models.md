Registration Models — Task 1 (Models)

1. Create app/modules/users/
2. Create app/modules/users/models.py
3. Create model User (table: users)
   - id: UUID PRIMARY KEY
   - full_name: VARCHAR(150) NOT NULL
   - email: VARCHAR(255) UNIQUE NOT NULL
   - password_hash: VARCHAR(255) NOT NULL
   - is_active: BOOLEAN DEFAULT TRUE
   - is_verified: BOOLEAN DEFAULT FALSE
   - created_at: TIMESTAMPTZ NOT NULL
   - updated_at: TIMESTAMPTZ NOT NULL

4. Create app/modules/institutions/
5. Create app/modules/institutions/models.py
6. Create model Institution (table: institutions)
   - id: UUID PRIMARY KEY
   - name: VARCHAR(255) NOT NULL
   - type: VARCHAR(50) NOT NULL [government, ngo, healthcare, education, other]
   - country: VARCHAR(100) NOT NULL
   - description: TEXT NULL
   - status: VARCHAR(20) DEFAULT 'pending' [pending, approved, rejected, suspended]
   - created_at: TIMESTAMPTZ NOT NULL
   - updated_at: TIMESTAMPTZ NOT NULL

7. Create model InstitutionMembership (table: institution_memberships)
   - id: UUID PRIMARY KEY
   - user_id: UUID NOT NULL FK -> users.id
   - institution_id: UUID NOT NULL FK -> institutions.id
   - role: VARCHAR(20) NOT NULL [admin, operator] (Python enum, native_enum=False)
   - created_at: TIMESTAMPTZ NOT NULL
   - UNIQUE(user_id, institution_id)

8. # type/status/role validated as Python enums, stored as VARCHAR (no native Postgres ENUM type)
   Kiro error: "
   A problem occurred: Cannot read properties of undefined (reading 'length')"
   ========================================================================================

## Status

- [x] `User` model (`app/modules/users/models.py`)
- [x] `Institution` model (`app/modules/institutions/models.py`; `country` was later replaced by `country_id`, see `countries.md`)
- [x] `InstitutionMembership` model with `UNIQUE(user_id, institution_id)`
- [x] Enums stored as VARCHAR (`native_enum=False`)
- [x] Alembic migration `ad735f1e3c67`
