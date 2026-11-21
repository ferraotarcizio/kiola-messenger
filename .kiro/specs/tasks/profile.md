# Profile Specification

## Overview

Each logged-in user can see and edit their own profile (menu "Perfil" →
`/dashboard/profile`). The data and the editable fields depend on the JWT `role`.

> The platform admin role in the JWT is `admin_major` (`AdminRole.ADMIN_MAJOR`).
> This spec uses that name wherever the request said "admin_super".

## Backend

### Identity from the JWT: `backend/app/core/jwt.py`

`get_caller_identity` (FastAPI dependency) returns `CallerIdentity(user_id, role, institution_id | None)`.
`institution_id` comes from `institution_details.id` and exists only for `admin` and `operator`.
Missing/invalid token, unknown role or missing ids → HTTP 401 envelope (`local = "permission"`).

### Model change: `Admin.status`

New column `admins.status` (`AdminStatus`: `active` | `inactive`, default `active`),
with an Alembic migration. Enum in `app/modules/admin/enums.py`.

### Profile by role

| Role          | Loaded from                               | Returned fields                                                         | Editable                             |
| ------------- | ----------------------------------------- | ----------------------------------------------------------------------- | ------------------------------------ |
| `admin`       | User + Membership + Institution + Country | full_name, email, contact, institution name/description/status, country | `contact`, `institution_description` |
| `operator`    | User + Membership + Institution + Country | same fields as `admin`                                                  | `contact`                            |
| `admin_major` | User + Admin                              | full_name, contact, admin_status                                        | `contact`                            |

The response also carries `editable_fields`, so the rule lives only in the backend.

### API Endpoints

Both require a valid JWT (any of the three roles).

#### GET /users/me

`local = "get_profile"`. Calls `service.get_profile`.

```json
{
  "success": true,
  "message": "Profile retrieved successfully!",
  "local": "get_profile",
  "data": {
    "full_name": "...",
    "email": "...",
    "contact": "...",
    "institution_name": "...",
    "institution_description": "...",
    "institution_status": "approved",
    "country_name": "...",
    "admin_status": null,
    "editable_fields": ["contact", "institution_description"]
  }
}
```

#### PATCH /users/me

`local = "update_profile"`. Body: any of `contact`, `institution_description`.
Calls `service.update_profile(user_id, role, institution_id, changes)`.

- Any field that is not editable for the caller's role → `success: false`, "Unauthorised action!" (nothing is changed).
- `contact`: text, 1 to 30 characters. `institution_description`: text or empty (empty clears it).
- Returns the updated profile in `data`.

### Backend Files

- `backend/app/core/jwt.py` - `CallerIdentity`, `get_caller_identity`
- `backend/app/modules/admin/enums.py` - `AdminStatus`
- `backend/app/modules/admin/models.py` - `Admin.status`
- `backend/alembic/versions/<new>_add_status_to_admins.py` - migration
- `backend/app/modules/users/schemas.py` - ProfileData, ProfileResponse
- `backend/app/modules/users/service.py` - get_profile(), update_profile()
- `backend/app/modules/users/router.py` - GET/PATCH /users/me

### Backend Status

- [x] `get_caller_identity` created
- [x] `Admin.status` + migration
- [x] `get_profile` and `update_profile` implemented
- [x] Routes implemented

## Frontend

### Requirement 1: Profile page

1. THE page `/dashboard/profile` SHALL call `GET /users/me` and show the profile with `ListItems` (one item), with an "Editar" action.
2. THE columns SHALL show only the fields that the backend returned (not null).

### Requirement 2: Update dialog

1. `UpdateProfile` (`components/common`) SHALL be a generic modal that receives the fields, shows all of them, and keeps editable only those with `editable = true` (the others are disabled).
2. WHEN the user clicks "Atualizar", THE dialog SHALL send only the editable fields to `PATCH /users/me`.
3. WHEN it succeeds, THE page SHALL show the updated profile and a success `Snackbar`. WHEN it fails, THE dialog SHALL show the backend `message` and stay open.

### Proxy routes and client

`GET` and `PATCH /api/users/me` forward to the backend with the session JWT.
`lib/api/profile.ts` exposes `getProfile()` and `updateProfile(changes)`.

## Frontend Files

- `frontend/src/types/profile.ts`
- `frontend/src/lib/api/profile.ts`
- `frontend/src/app/api/users/me/route.ts` - `GET` and `PATCH` proxy
- `frontend/src/components/common/UpdateProfile.tsx`
- `frontend/src/app/dashboard/profile/page.tsx`

## Frontend Status

- [x] Types, API client and proxy
- [x] `UpdateProfile` dialog
- [x] Profile page
