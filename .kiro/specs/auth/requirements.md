# Requirements Document

## Introduction

Registration, login and access control for Kiola Messenger. A new institution registers with an email verification code and becomes an institution `admin`. Every user then logs in and receives a JWT that carries their role. Backend routes are protected by role. The JWT is stored only in an httpOnly cookie.

## Glossary

- **Verification**: a one-time email code request (table `verifications`). Only the hash of the code is stored.
- **Membership**: links a user to an institution with the role `admin` or `operator`.
- **Admin record**: a platform administrator (table `admins`) with the role `admin_major` and no institution.
- **JWT types**: `normal` (one institution), `choose_institution` (several institutions) and `super` (platform admin).
- **Envelope**: the response shape `{success, message, local}`.

## Requirements

### Requirement 1: Data model

**User Story:** As a developer, I want the identity data modelled once, so that registration, login and permissions share it.

#### Acceptance Criteria

1. THE system SHALL store users (`full_name`, unique `email`, `password_hash`, `contact`, `is_active`, `is_verified`) with a trigram index on `full_name`.
2. THE system SHALL store institutions (`name`, `type`, `country_id`, `description`, `status`) with the statuses `pending`, `approved`, `rejected` and `suspended`.
3. THE system SHALL store memberships with the roles `admin` and `operator`, a status, and a unique pair (user, institution).
4. THE system SHALL store admin records with the role `admin_major` and a status (`active` or `inactive`, default `active`).
5. THE system SHALL store enums as VARCHAR (no native Postgres enum) and manage schema changes with Alembic.

### Requirement 2: Email verification code

**User Story:** As a new user, I want a code sent to my email, so that I can prove the address is mine.

#### Acceptance Criteria

1. WHEN `POST /users/email-verification` receives a valid email and a valid Turnstile token THEN the system SHALL create a 6-digit code, store only its hash with a 10-minute expiry, and send the code by email through a Celery task.
2. WHEN the Turnstile token is invalid THEN the system SHALL return `success: false` with "Invalid turnstile code!".
3. WHEN a new code is requested for an email THEN the system SHALL mark earlier pending codes for that email as inactive.
4. THE system SHALL NOT store the code in plain text.

### Requirement 3: Institution registration

**User Story:** As a new institution, I want to register with my details, so that I get an admin account.

#### Acceptance Criteria

1. WHEN `POST /institutions/institution-registration` is called THEN the system SHALL validate the password: it must match its confirmation, have 6 to 20 characters and include one special character.
2. WHEN the password has no special character THEN the system SHALL answer "Invalid password: include 1 special character.". Other password failures SHALL answer "Invalid password!".
3. WHEN the verification code is wrong, expired or already used THEN the system SHALL answer "Invalid verification code.".
4. WHEN the email already belongs to a user THEN the system SHALL answer "User already exists!". WHEN the country does not exist THEN the system SHALL answer "Country does not exist.".
5. WHEN all checks pass THEN the system SHALL create the user, the institution (status `pending`) and an `admin` membership in one transaction, mark the code as used, and return a 30-minute JWT as `access_token`.
6. THE request SHALL include a required `contact` (1 to 30 characters).

### Requirement 4: Login

**User Story:** As a user, I want to log in with my email and password, so that I can use the platform.

#### Acceptance Criteria

1. WHEN `POST /users/login` is called THEN the system SHALL check in order: user exists, is active, is verified, and the password matches. Each failure SHALL return its own message in the envelope.
2. WHEN the user has exactly one membership THEN the system SHALL refuse the login if the membership is inactive or the institution is not `pending` or `approved`, with "Unauthorized access!".
3. WHEN the user has one membership THEN the JWT SHALL be of type `normal` with name, user id, role and institution details (id, name, status).
4. WHEN the user has several memberships THEN the JWT SHALL be of type `choose_institution`. WHEN the user has none but has an admin record THEN the JWT SHALL be of type `super` with the role `admin_major`.
5. THE JWT SHALL expire after 30 minutes.
6. THE login query SHALL load memberships, institutions and the admin record in one query.

### Requirement 5: Role-based access

**User Story:** As a platform owner, I want each route restricted to the right role, so that tenants stay isolated.

#### Acceptance Criteria

1. THE system SHALL provide `Security.permission(role)`, which allows a request only when the bearer token is valid and its `role` equals the given role. Otherwise it SHALL answer HTTP 401 with `{success: false, message: "Unauthorised access.", local: "permission"}`.
2. THE system SHALL provide `Security.optional_role()`, which returns the role or null and never raises.
3. THE system SHALL provide `jwt_extract_fields(token)`, which returns user id, name, role, type and institution details, or nulls when the token is invalid.
4. THE system SHALL provide `get_caller_institution_id`, which returns the institution id of a `normal` token, and `get_caller_identity`, which returns user id, role and institution id (if any). Both SHALL answer 401 for invalid tokens.
5. WHEN a route needs the caller's institution THEN it SHALL read it from the token and SHALL NOT accept it from the client.

### Requirement 6: Registration and login pages

**User Story:** As a visitor, I want simple pages to register and log in, so that I can start using Kiola.

#### Acceptance Criteria

1. THE registration page SHALL have three steps: email with terms checkbox and Turnstile (button "Get code"), a 6-digit code dialog (button "Continue"), and the institution form (button "Register").
2. THE institution form SHALL ask for full name, contact, password, password confirmation, institution name, institution type, country (a dropdown of countries) and an optional description.
3. THE login page SHALL show the login form, a side panel with the product value, and the top menu. The root path `/` SHALL redirect to `/login`.
4. WHEN registration or login succeeds THEN the page SHALL send the `access_token` to `POST /api/auth/session`, which stores it in an httpOnly cookie, and navigate to `/dashboard`.
5. WHEN a call fails THEN the page SHALL show the backend `message` inline and stay on the form.
6. THE frontend SHALL NOT keep the JWT in `localStorage` or in component state.
