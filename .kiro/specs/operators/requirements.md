# Requirements Document

## Introduction

An institution `admin` invites operators by email, an invited person registers as an `operator` of that institution, and the `admin` lists, searches, activates and deactivates operators. Operator routes only work inside the caller's own institution.

## Glossary

- **Invitation**: a row in `invitations` that lets one email register as an operator of one institution. Only the SHA-256 hash of its token is stored.
- **Invitation token**: a random URL-safe string sent in the email link and never stored.
- **Caller institution**: `institution_details.id` from the caller's JWT.
- **Envelope**: the response shape `{success, message, local}`.

## Requirements

### Requirement 1: Operators menu

**User Story:** As an institution admin, I want an Operators menu, so that I can reach the operator pages.

#### Acceptance Criteria

1. WHEN the role is `admin` THEN the menu SHALL show Operators with the sub-links Add (`/dashboard/operators/list?action=add`), Search (`...?action=search`) and List (`/dashboard/operators/list`).
2. WHEN the role is any other value THEN the menu SHALL NOT show Operators.

### Requirement 2: Invite operators

**User Story:** As an institution admin, I want to invite one or several people by email, so that they can join my institution.

#### Acceptance Criteria

1. WHEN `POST /institutions/operators/invite` is called by an `admin` THEN the system SHALL accept one email or a list of up to 20, normalised (trimmed, lower-case, de-duplicated).
2. WHEN the list is empty or longer than 20, or `OPERATOR_INVITATION_URL` is not configured THEN the system SHALL return `success: false` and create nothing.
3. WHEN an email already belongs to a user THEN the system SHALL report it in `already_exists` and SHALL NOT invite it.
4. WHEN an email is new THEN the system SHALL create a pending invitation valid for 24 hours, replacing any earlier pending invitation of the same institution for that email.
5. THE system SHALL use one existence query, one update and one bulk insert per request, and queue one email per invitation only after the commit.
6. THE email link SHALL be `<OPERATOR_INVITATION_URL>?token=<token>`.
7. THE invitation dialog SHALL start with one email field, add more with a "+" button up to 20, and report the result in a `Snackbar` (success, warning when some users already exist, error otherwise).

### Requirement 3: Register as an operator

**User Story:** As an invited person, I want to register from my email link, so that I become an operator and am logged in.

#### Acceptance Criteria

1. WHEN `POST /institutions/operators/register` is called THEN the system SHALL accept it without a JWT: the token is the credential.
2. THE request SHALL include token, name, contact, password and confirmation. The password rules of institution registration apply, with the same messages.
3. WHEN the token is unknown, used, inactive or expired THEN the system SHALL answer "Invalid or expired invitation." in all four cases.
4. WHEN the email already belongs to a user THEN the system SHALL answer "User already exists!" and keep the invitation pending.
5. WHEN all checks pass THEN the system SHALL, in one transaction, create the user (active and verified), create an active `operator` membership and mark the invitation as used. Two simultaneous requests with the same token SHALL result in exactly one success.
6. WHEN registration succeeds THEN the response SHALL include an `access_token`, and the page SHALL store it through `POST /api/auth/session` and open `/dashboard`.
7. THE registration page SHALL read the token from the URL, and show "Invalid invitation." when it is missing.

### Requirement 4: List and search operators

**User Story:** As an institution admin, I want to list and search my operators, so that I can find and manage them.

#### Acceptance Criteria

1. WHEN `GET /institutions/operators` is called THEN the system SHALL return the operators of the caller's institution, ordered by name, using one joined query. Admins are excluded.
2. WHEN `GET /users/search?name=` is called THEN the system SHALL return operators of the caller's institution whose name contains the text, ignoring case, with `%`, `_` and `\` matched literally. The search SHALL use a trigram index on `users.full_name`.
3. THE list page SHALL show Name, Email, Contact and Status. The search results SHALL show Name, Contact, Registered on and Status, under the title "Results for “<name>”" with a "Show all" button.
4. THE search dialog SHALL ask for a name (1 to 150 characters), search on submit and show its error without closing.

### Requirement 5: Activate and deactivate operators

**User Story:** As an institution admin, I want to switch an operator on or off, so that I control who can use the platform.

#### Acceptance Criteria

1. WHEN `PATCH /institutions/operators/{user_id}/activate` or `.../deactivate` is called by an `admin` THEN the system SHALL change the status of that operator membership in the caller's institution with one update.
2. WHEN the user is not an operator of the caller's institution, or has an admin membership THEN the system SHALL answer "Operator not found!".
3. WHEN the status is `active` THEN the row SHALL show the button Deactivate, otherwise Activate. Clicking it SHALL open `Confirmation`, then call the route and update the row without reloading.
4. WHEN a call fails THEN the page SHALL show the backend message and leave the row unchanged.
5. Deactivating an operator SHALL NOT revoke JWTs already issued; they expire after 30 minutes.

### Requirement 6: Authorisation and proxies

**User Story:** As a platform owner, I want operator routes limited to the right admin and institution, so that tenants stay isolated.

#### Acceptance Criteria

1. THE routes invite, list, activate, deactivate and search SHALL require `role = admin` and a `normal` JWT, and SHALL take the institution only from the JWT.
2. THE frontend SHALL call these routes through Next.js route handlers that attach the JWT from the httpOnly cookie and return the backend response unchanged.
3. THE invitation, list and activate/deactivate responses SHALL use the envelope with the locals `operator_invitation`, `list_operators`, `operator_activation`, `operator_deactivation` and `search_users`.
