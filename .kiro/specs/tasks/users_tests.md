# Requirements Document

## Introduction

This feature adds a development-only "Users Tests" panel to the login screen.
It lets developers pick from a list of seeded test users and autofill the
login form's email and password fields, speeding up manual testing without
requiring the credentials to be typed or looked up each time.

## Glossary

- **Test user**: A record describing a seeded account (name, role, email,
  password) used only for development/testing convenience.
- **Users Tests panel**: The UI element listing test users on the login
  screen.
- **Dev-only**: Behaviour or UI that must be present when
  `NODE_ENV !== "production"` and absent/inert otherwise.

## Requirements

### Requirement 1: Users Tests button on the login screen

**User Story:** As a developer, I want a "Users Tests" button on the login
screen, so that I can quickly reveal a list of test accounts without leaving
the page.

#### Acceptance Criteria

1. WHILE the application is running in a non-production environment, THE login screen SHALL display a button labelled "Users Tests".
2. WHILE the application is running in a production environment, THE login screen SHALL NOT display the "Users Tests" button.
3. WHEN the developer clicks the "Users Tests" button, THE system SHALL toggle visibility of the Users Tests panel.

### Requirement 2: List of test users

**User Story:** As a developer, I want to see each test user's name, role,
and email, so that I can identify which account to use before selecting it.

#### Acceptance Criteria

1. WHEN the Users Tests panel is visible, THE system SHALL display one entry per configured test user.
2. FOR each test user entry, THE system SHALL display the user's name and role on one line, formatted as "Name - Role".
3. FOR each test user entry, THE system SHALL display the user's email below the name/role line.
4. THE system SHALL NOT display the test user's password in the rendered UI.

### Requirement 3: Autofill on selection

**User Story:** As a developer, I want clicking a test user to fill the login
form, so that I can log in without typing credentials manually.

#### Acceptance Criteria

1. WHEN the developer clicks a test user entry, THE system SHALL set the login form's email field to that user's email.
2. WHEN the developer clicks a test user entry, THE system SHALL set the login form's password field to that user's password.
3. WHEN the developer clicks a test user entry, THE system SHALL NOT submit the login form automatically.
4. THE login form SHALL remain submittable only via the existing "Entrar" button after autofill.

### Requirement 4: Test user data source

**User Story:** As a developer, I want test user credentials stored in one
dedicated place, so that they are easy to find, update, and keep out of
production code paths.

#### Acceptance Criteria

1. THE system SHALL store test user records (name, role, email, password) in a single dedicated frontend module under `src/helpers`.
2. THE test user data module SHALL only be imported by dev-only UI components.
3. WHERE a new seeded test account is added to the backend, THE test user data module SHALL be the only file requiring an update to expose it in the panel.

## Status

- [x] Design
- [x] Tasks
- [x] Implementation

## Implementation Notes

- `frontend/src/helpers/testUsers.ts` — `TestUser` type + `TEST_USERS[]` (dev-only, plaintext passwords).
- `frontend/src/components/login/UsersTest.tsx` — self-contained dev-only "Users Tests" trigger button + floating dropdown dialog (absolute-positioned, closes on outside click). Rendered outside the login card.
- `frontend/src/components/login/LoginForm.tsx` — exposes `fillCredentials(email, password)` via `forwardRef`/`useImperativeHandle`; no longer contains any Users Tests UI.
- `frontend/src/app/login/page.tsx` — renders `<UsersTest />` below the login card (not inside its container) and wires it to `LoginForm` via a ref.
