# Implementation Plan

- [x] 1. Create the common components
  - `Button`, `TextField`, `Dropdown` (with `compact`), `Checkbox`
  - _Requirements: 1.1, 1.2, 1.3, 1.4_
- [x] 2. Create the feedback and list components
  - `Confirmation`, `Snackbar`, `ListItems` with columns and pagination navigation
  - _Requirements: 1.5, 1.6, 1.7, 1.8_
- [x] 3. Set up the theme
  - Font and colour tokens in `globals.css`, fonts in `layout.tsx`
  - _Requirements: 2.1, 2.2, 2.3_
- [x] 4. Build the role-aware dashboard menu
  - `menuItems.ts`, `DashboardMenu`, `POST /api/auth/logout`
  - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8_
- [x] 5. Build the dashboard footer
  - Server-only `getSession()` and the `Footer` component
  - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5_
- [x] 6. Add the development test users panel
  - `testUsers.ts`, `UsersTest` (scrollable) and the login form autofill
  - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5_
