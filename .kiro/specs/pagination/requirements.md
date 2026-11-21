# Requirements Document

## Introduction

List endpoints return one page at a time (20 items by default) and the shared list component offers Previous and Next navigation. The backend uses one reusable module, so the page size is changed in a single place.

## Glossary

- **Page size**: number of items per page, default 20, maximum 100, set in `backend/app/core/pagination.py`.
- **Look-ahead row**: one extra row fetched to know whether a next page exists, so no `COUNT` query is needed.

## Requirements

### Requirement 1: Paginated list endpoints

**User Story:** As a user with many records, I want lists to load one page at a time, so that pages stay fast.

#### Acceptance Criteria

1. THE endpoints `GET /admin/institutions`, `GET /institutions/operators` and `GET /users/search` SHALL accept `page` (from 1) and `page_size` (1 to 100, default 20).
2. WHEN a value is outside the allowed range THEN the system SHALL reject the request with the FastAPI validation response.
3. THE response envelope SHALL include `pagination: { page, page_size, has_next, has_previous }`.
4. THE system SHALL fetch `page_size + 1` rows to compute `has_next`, and SHALL NOT run a `COUNT` query.
5. THE ordering SHALL end with the row id, so pages are stable.
6. `GET /billing/countries` SHALL NOT be paginated, because the registration dropdown needs every country.
7. THE institutions endpoint SHALL accept an optional `status` filter applied before pagination.

### Requirement 2: Previous and Next navigation

**User Story:** As a user, I want Previous and Next buttons, so that I can move between pages.

#### Acceptance Criteria

1. THE `ListItems` component SHALL accept `pagination`, `onPrevious`, `onNext` and `paginationLoading`.
2. THE Previous button SHALL be shown only when `has_previous` is true, and Next only when `has_next` is true.
3. THE navigation SHALL also be shown on an empty page that has a previous page.
4. WHILE a page loads THEN the navigation buttons SHALL be disabled.

### Requirement 3: Pages using pagination

**User Story:** As a user, I want each list page to follow the backend pagination, so that every item is reachable.

#### Acceptance Criteria

1. THE institutions page SHALL send the status filter to the backend and return to page 1 when the filter changes. WHEN a row no longer matches the filter after an action THEN it SHALL leave the list.
2. THE operators page SHALL keep a separate page for the full list and for the search results. The search dialog SHALL load page 1, and Previous and Next SHALL repeat the search with the same name.
3. THE Next.js route handlers SHALL forward the query parameters `page`, `page_size`, `status` and `name`.
4. THE API clients SHALL take a `page` argument.
