# Requirements Document

## Introduction

Each logged-in user can see and edit their own profile (menu Profile, `/dashboard/profile`). The data shown and the fields that can be edited depend on the role in the JWT. The platform admin role is `admin_major`.

## Glossary

- **Caller identity**: user id, role and institution id (when it exists), read from the JWT.
- **Editable fields**: the profile fields the caller's role may change. The backend sends them in `editable_fields`.

## Requirements

### Requirement 1: Read the profile

**User Story:** As a logged-in user, I want to see my profile, so that I know which data the platform holds about me.

#### Acceptance Criteria

1. WHEN `GET /users/me` is called with a valid token of the role `admin` or `operator` THEN the system SHALL return full name, email, contact, institution name, institution description, institution status and country name.
2. WHEN the role is `admin_major` THEN the system SHALL return full name, contact and admin status.
3. WHEN the token is invalid or the role is unknown THEN the system SHALL answer 401 with `local: "permission"`.
4. WHEN the user has no matching membership or admin record THEN the system SHALL answer "Profile not found!".
5. THE system SHALL load the profile rows in one query.

### Requirement 2: Update the profile

**User Story:** As a logged-in user, I want to edit my own contact details, so that they stay current.

#### Acceptance Criteria

1. THE role `admin` SHALL be able to edit `contact` and `institution_description`. THE roles `operator` and `admin_major` SHALL be able to edit only `contact`.
2. WHEN `PATCH /users/me` includes a field the role may not edit THEN the system SHALL answer "Unauthorised action!" and change nothing.
3. WHEN `contact` is not 1 to 30 characters, or `institution_description` is not text THEN the system SHALL answer with a validation message and change nothing. An empty description clears it.
4. WHEN the body is empty THEN the system SHALL answer "Nothing to update.".
5. WHEN the update succeeds THEN the system SHALL return the updated profile.

### Requirement 3: Admin status

**User Story:** As a platform owner, I want each platform admin to have a status, so that admins can be disabled later.

#### Acceptance Criteria

1. THE `admins` table SHALL have a `status` column (`active` or `inactive`) with the default `active`, added by an Alembic migration.

### Requirement 4: Profile page

**User Story:** As a logged-in user, I want a page that shows my profile and lets me edit it, so that I can keep it current.

#### Acceptance Criteria

1. THE page `/dashboard/profile` SHALL show the profile with `ListItems` as one item with an Edit button, with one column for each field the backend returned.
2. WHEN the user clicks Edit THEN the system SHALL open `UpdateProfile`, a common modal that shows all fields and keeps only the editable ones enabled (the others are disabled).
3. THE Update button SHALL be disabled until an editable field changes, and SHALL send only the changed editable fields.
4. WHEN the update succeeds THEN the page SHALL show the new profile and a success `Snackbar` and close the dialog. WHEN it fails THEN the dialog SHALL show the backend message and stay open.
5. THE page SHALL call the backend through a Next.js route handler that attaches the JWT from the httpOnly cookie.
