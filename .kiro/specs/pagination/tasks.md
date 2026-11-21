# Implementation Plan

- [x] 1. Create the reusable pagination module
  - `PaginationParams`, `PageInfo`, `get_window`, `build_page`
  - _Requirements: 1.1, 1.2, 1.3, 1.4_
- [x] 2. Paginate the institutions list
  - Stable ordering, optional `status` filter
  - _Requirements: 1.5, 1.7_
- [x] 3. Paginate the operators list and the user search
  - _Requirements: 1.1, 1.5_
- [x] 4. Keep the countries list unpaginated
  - _Requirements: 1.6_
- [x] 5. Add Previous and Next to `ListItems`
  - _Requirements: 2.1, 2.2, 2.3, 2.4_
- [x] 6. Update the clients, route handlers and pages
  - Institutions page (server-side filter), operators page (list and search)
  - _Requirements: 3.1, 3.2, 3.3, 3.4_
