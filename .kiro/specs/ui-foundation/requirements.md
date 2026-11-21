# Requirements Document

## Introduction

Shared frontend building blocks used by every page of Kiola Messenger: reusable UI components, the theme tokens, the role-aware dashboard menu, the dashboard footer and a development-only panel for logging in as seeded test users.

## Glossary

- **Common components**: components in `frontend/src/components/common/`, reused instead of creating page-specific copies.
- **Font tokens**: `text-title`, `text-body` and `text-button`, defined in `frontend/src/app/globals.css`.
- **Session**: the claims of the JWT stored in the httpOnly cookie `kiola_session`, read on the server with `getSession()`.
- **Role**: `operator`, `admin` (institution roles) or `admin_major` (platform role).

## Requirements

### Requirement 1: Reusable common components

**User Story:** As a developer, I want one set of common components, so that every page looks and behaves consistently.

#### Acceptance Criteria

1. WHEN a page needs a button THEN the system SHALL provide `Button` with the variants `primary`, `text` and `action`, and a `loading` state that shows a spinner and disables the button.
2. WHEN a page needs a text input THEN the system SHALL provide `TextField` covering text, email, password, number and multiline (textarea), with optional label, hint and error, and a disabled style.
3. WHEN a page needs a selection THEN the system SHALL provide `Dropdown`, with an optional `compact` size that matches the `Button` height.
4. WHEN a page needs a checkbox THEN the system SHALL provide `Checkbox`.
5. WHEN an action needs explicit confirmation THEN the system SHALL provide `Confirmation`, a modal with `open`, `text`, `onConfirm`, `onCancel` and `loading`. Clicking the backdrop SHALL cancel.
6. WHEN a page needs to report a result THEN the system SHALL provide `Snackbar` with the types `success`, `error` and `warning`, shown at the centre of the screen and dismissed after 4 seconds.
7. WHEN a page lists items with actions THEN the system SHALL provide `ListItems` with columns, per-item action buttons and optional Previous/Next navigation (see the `pagination` spec).
8. THE list layout SHALL show each column label above its value with the actions on the right on desktop, and stack the fields as "Label: value" lines on mobile.

### Requirement 2: Theme

**User Story:** As a designer, I want fonts and colours defined once, so that the interface stays coherent.

#### Acceptance Criteria

1. THE system SHALL define the font sizes `title`, `body` and `button` and the colour palette (primary, secondary, error, success, neutral) in `globals.css` (Tailwind v4 `@theme`).
2. THE system SHALL load the fonts with `next/font` in the root layout.
3. WHEN a component renders text THEN it SHALL use the font tokens, not hard-coded sizes.

### Requirement 3: Role-aware dashboard menu

**User Story:** As a logged-in user, I want to see only the menu items for my role, so that I am not shown actions I cannot use.

#### Acceptance Criteria

1. WHEN the role is `operator` THEN the menu SHALL show Profile, Groups (Create | List), Messages (Received | Sent), Documents (Add | List) and Log out.
2. WHEN the role is `admin` THEN the menu SHALL show the operator items plus Operators (Add | Search | List).
3. WHEN the role is `admin_major` THEN the menu SHALL show Profile, Countries (Add | List), Institutions (Search | List), Messages (Received | Sent), Billing (Revenue | Coupons) and Log out.
4. WHEN the session is absent or the role is unknown THEN the menu SHALL show only Log out.
5. WHEN the user clicks a grouped item THEN the system SHALL toggle a floating dropdown with its sub-links, and SHALL close it on a click outside.
6. THE Log out item SHALL be fixed on the far right, styled with the same highlight as the public menu, and SHALL NOT take part in the centring of the other items.
7. WHEN the user clicks Log out THEN the system SHALL call `POST /api/auth/logout`, which clears the `kiola_session` cookie, and redirect to `/login`.
8. THE role SHALL come from the server-side session and be passed to the client menu as a prop.

### Requirement 4: Dashboard footer

**User Story:** As a logged-in user, I want to see my name and institution in the footer, so that I know which account I am using.

#### Acceptance Criteria

1. THE footer SHALL be a server component with three sections: left, centre and right.
2. WHEN the session has institution details THEN the left section SHALL show the user name and the institution name, and the right section SHALL show the institution status.
3. WHEN the session has no institution details (platform admin) THEN the left section SHALL show only the user name and the right section SHALL be empty.
4. THE centre section SHALL show "Terms | Privacy" and a copyright line.
5. THE session reader SHALL return null, without throwing, when the cookie is missing or the JWT is invalid, and SHALL only run on the server.

### Requirement 5: Development test users

**User Story:** As a developer, I want to fill the login form with seeded test users, so that I can test each role quickly.

#### Acceptance Criteria

1. WHILE the app runs outside production THEN the login page SHALL show a "Users Tests" button, and SHALL NOT show it in production.
2. WHEN the button is clicked THEN the system SHALL toggle a panel listing each test user as "Name - Role" with the email below, and SHALL NOT show the password.
3. WHEN the panel has more entries than fit THEN it SHALL scroll inside itself without scrolling the page.
4. WHEN a test user is clicked THEN the system SHALL fill the email and password fields and SHALL NOT submit the form.
5. THE test users SHALL be stored in a single module, `frontend/src/helpers/testUsers.ts`, imported only by development-only components.
