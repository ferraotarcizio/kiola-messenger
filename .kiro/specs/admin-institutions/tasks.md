# Implementation Plan

- [x] 1. Create the admin schemas and services
  - List with eager-loaded country, `_change_status`, approve, reject, deactivate
  - _Requirements: 1.1, 1.2, 2.1, 2.2, 2.3, 2.4, 2.5, 2.6_
- [x] 2. Create the admin routes
  - `GET /admin/institutions` and three PATCH routes with `Security.permission("admin_major")`
  - _Requirements: 1.1, 1.3, 2.7_
- [x] 3. Build the frontend data layer
  - `types/admin.ts`, `lib/api/admin.ts`, four route handlers
  - _Requirements: 3.7_
- [x] 4. Build the institutions page
  - `ListItems` with columns, status-based buttons, `Confirmation`, `Snackbar`
  - _Requirements: 3.1, 3.3, 3.4, 3.5, 3.6_
- [x] 5. Add the server-side status filter
  - Compact `Dropdown`, page reset on change
  - _Requirements: 1.3, 3.2_
- [x] 6. Paginate the list
  - See the `pagination` spec
  - _Requirements: 1.4_
