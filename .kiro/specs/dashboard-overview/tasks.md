# Implementation Plan: Dashboard Overview

## Overview

The backend module `dashboard` (schemas, the two summaries, the route) and the frontend data layer are independent, so they start together. The platform summary and the mapping functions follow, then the route and the overview component, and last the page and the tests. The numbers come from existing tables, so there is no model and no migration. The cards themselves are those of the `dashboard-cards` spec and are not changed.

## Tasks

- [x] 1. Build the schemas and the institution summary
  - `modules/dashboard/schemas.py` (`InstitutionSummary`, `PlatformSummary`, `DashboardResponse` with a discriminator on `scope`) and `service.institution_summary(db, institution_id, now)` with the five statements
  - _Requirements: 1.5, 1.6, 2.1 to 2.9_

- [x] 2. Build the platform summary
  - `service.platform_summary(db, now)` with the four statements
  - _Requirements: 1.5, 1.6, 3.1, 3.2, 3.3_

- [x] 3. Build the route
  - `GET /dashboard/summary` with `get_caller_identity`, scope by role, envelope with `local: "dashboard_summary"`, registered in `api_router.py`
  - _Requirements: 1.1, 1.2, 1.3, 1.4_

- [x] 4. Write the backend tests
  - Scope isolation (admin, operator, another institution, admin_major), 401 for no token, the year and month boundaries in UTC, `PENDING` and future months, opted-out contacts, documents without `FAILED`, the four states of institutions present at 0, and the number of statements
  - _Requirements: 1, 2, 3_

- [x] 5. Build the frontend data layer
  - `types/dashboard.ts` and `lib/api/dashboard.ts` (server-side call with the token, `cache: "no-store"`, network failure as an envelope)
  - _Requirements: 6.3_

- [x] 6. Build the mapping functions and the colours
  - `lib/dashboard.ts`: `COLORS`, `institutionCards`, `platformCards`, `sum`
  - _Requirements: 4.1, 4.3, 5.1, 6.1, 6.2_

- [x] 7. Build the overview component
  - `components/dashboard/DashboardOverview.tsx`: the cards of each scope with their spans
  - _Requirements: 4.1, 4.2, 5.1, 5.2, 6.5_

- [x] 8. Build the page
  - `components/dashboard/DashboardContent.tsx` (token, call, error states) and `app/dashboard/page.tsx` with `Suspense`
  - _Requirements: 6.3, 6.4, 6.6_

- [x] 9. Write the frontend tests
  - `lib/dashboard.test.ts` (props of every card, colours, future months as `null`, totals) and `DashboardOverview.test.tsx` (the cards and the centre numbers of each scope)
  - _Requirements: 4, 5, 6_

- [x] 10. Check the result
  - `pytest` of the dashboard tests, then `tsc`, `eslint`, `vitest run` and `next build`; the look of the page is checked when it is opened
  - _Requirements: 1 to 6_

## Notes

- Tasks are numbered 1 to 10 with no sub-tasks. Each one is a single unit of work and lists the requirements it covers.
- Tasks 1 and 2 both edit `service.py`, so they sit in separate waves.
- Task 4 needs the route (task 3). Tasks 6 and 7 need the types of task 5 and the cards of the `dashboard-cards` spec.
- The pages and `DashboardContent` are `async` Server Components, so Vitest does not cover them. Their decisions live in `lib/dashboard.ts` and `DashboardOverview`, which are tested.
- UI labels are in Portuguese, code and comments in English.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1", "5"] },
    { "id": 1, "tasks": ["2", "6"] },
    { "id": 2, "tasks": ["3", "7"] },
    { "id": 3, "tasks": ["4", "8", "9"] },
    { "id": 4, "tasks": ["10"] }
  ]
}
```
