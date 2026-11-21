# Design Document

## Overview

Two routes on the `users` module (`GET` and `PATCH /users/me`) backed by `get_profile` and `update_profile`. The editable fields per role live only in the backend and are sent to the frontend, so the interface follows the rule without duplicating it.

## Components and Interfaces

Backend:

- `app/core/jwt.py`: `get_caller_identity` returns `CallerIdentity(user_id, role, institution_id)`. `institution_id` is required for `admin` and `operator`.
- `users/service.py`: `PROFILE_EDITABLE_FIELDS` per role, `get_profile`, `update_profile`, and the errors `ProfileNotFoundError`, `UnauthorisedActionError`, `InvalidProfileDataError`.
- `users/schemas.py`: `ProfileData`, `ProfileResponse`.
- `users/router.py`: `GET /users/me` and `PATCH /users/me`. The PATCH body is a free dictionary on purpose, so a forbidden field returns "Unauthorised action!" in the envelope instead of a FastAPI 422.
- `admin/models.py` and `admin/enums.py`: `Admin.status` and `AdminStatus`, migration `d4f1a8b6c2e9`.

Frontend:

- `types/profile.ts`, `lib/api/profile.ts`, route handler `app/api/users/me/route.ts` (GET and PATCH).
- `components/common/UpdateProfile.tsx` (generic: receives fields with an `editable` flag).
- `app/dashboard/profile/page.tsx`.

## Data Models

`ProfileData`: full_name, email, contact, institution_name, institution_description, institution_status, country_name, admin_status (each null when it does not apply) and `editable_fields`.

## Design Decisions

- **Rules in one place.** `editable_fields` comes from the backend.
- **Membership must match the role.** For `admin` and `operator` the membership role must equal the JWT role, so a token cannot read another role's profile.
- **Build before commit.** `update_profile` builds the response before committing, because a commit expires the loaded rows and would trigger lazy reloads.
- **Contact input.** The form uses a text input with the telephone keypad, so numbers with `+` are shown correctly.

## Error Handling

Failures return the envelope with `local: "update_profile"` or `"get_profile"`. Writes roll back on error.
