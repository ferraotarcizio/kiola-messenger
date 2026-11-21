# Requirements Document

## Introduction

The platform admin (`admin_major`) reviews institutions and changes their status. Registered institutions start as `pending`. The admin approves or rejects them, deactivates approved ones and reactivates rejected or suspended ones.

## Glossary

- **Institution status**: `pending`, `approved`, `rejected` or `suspended`.
- **Approve**: move an institution to `approved`. The button is labelled Approve for pending institutions and Reactivate for rejected or suspended ones. Both call the same route.
- **Envelope**: the response shape `{success, message, local}`, extended with `data`.

## Requirements

### Requirement 1: List institutions

**User Story:** As a platform admin, I want to see the institutions with their key data, so that I can decide which need action.

#### Acceptance Criteria

1. WHEN `GET /admin/institutions` is called by `admin_major` THEN the system SHALL return a page of institutions ordered by name, each with id, name, type, country name, description and status.
2. THE system SHALL load the country with the institutions in one query.
3. WHEN the query parameter `status` is given THEN the system SHALL return only institutions with that status.
4. THE list SHALL be paginated as described in the `pagination` spec.

### Requirement 2: Change the status

**User Story:** As a platform admin, I want to approve, reject, deactivate and reactivate institutions, so that I control who uses the platform.

#### Acceptance Criteria

1. WHEN `PATCH /admin/institutions/{id}/approve` is called THEN the system SHALL move `pending`, `rejected` or `suspended` institutions to `approved`.
2. WHEN `PATCH /admin/institutions/{id}/reject` is called THEN the system SHALL move `pending` institutions to `rejected`.
3. WHEN `PATCH /admin/institutions/{id}/deactivate` is called THEN the system SHALL move `approved` institutions to `suspended`.
4. WHEN the transition is not allowed THEN the system SHALL return `success: false` and change nothing.
5. WHEN the id is not a valid UUID or matches no institution THEN the system SHALL return "Institution not found!".
6. THE routes SHALL return the updated institution in `data`, SHALL lock the row while changing it, and SHALL roll back on failure.
7. THE routes SHALL require `role = admin_major`.

### Requirement 3: Institutions page

**User Story:** As a platform admin, I want a page that lists institutions and their actions, so that I can work through them quickly.

#### Acceptance Criteria

1. THE page SHALL show Name, Type, Country, Description and Status for each institution, using `ListItems`.
2. THE page SHALL have a status filter (All, Pending, Approved, Rejected, Suspended) that is sent to the backend and returns to page 1 when changed.
3. THE buttons SHALL depend on the status: `pending` shows Approve and Reject; `approved` shows Deactivate; `rejected` and `suspended` show Reactivate.
4. WHEN the user clicks Reject or Deactivate THEN the page SHALL ask for confirmation first. Approve and Reactivate SHALL run directly.
5. WHEN an action succeeds THEN the page SHALL replace the row with the returned institution (or remove it when it no longer matches the filter) and show the backend message in a success `Snackbar`.
6. WHEN an action fails THEN the page SHALL show the backend message in an error `Snackbar` and leave the row unchanged.
7. THE page SHALL call the backend through Next.js route handlers that attach the JWT from the httpOnly cookie.
