# Pagination Specification

## Overview

Reusable page-based pagination for the list endpoints (default `page_size = 20`)
and "Anterior" / "Seguinte" navigation in the shared `ListItems` component.
The backend fetches `page_size + 1` rows to know whether a next page exists, so
no `COUNT` query is needed (no "page X of Y").

## Backend

### Shared module: `backend/app/core/pagination.py`

- `PaginationParams` (`page >= 1`, `page_size` 1..100, default 20) and the
  `pagination_params` FastAPI dependency (`?page=&page_size=`).
- `PageInfo` schema: `page`, `page_size`, `has_next`, `has_previous`.
- `get_window(params)` returns `(limit, offset)` with `limit = page_size + 1`.
- `build_page(rows, params)` trims the extra row and returns `(rows, PageInfo)`.

### Paginated endpoints

Each response envelope gets `pagination: PageInfo | None`. Ordering always ends
with `id` so pages are stable.

| Endpoint                      | Notes                                        |
| ----------------------------- | -------------------------------------------- |
| `GET /admin/institutions`     | New optional filter `?status=` (server-side) |
| `GET /institutions/operators` |                                              |
| `GET /users/search?name=`     | Same params as the others                    |

**Not paginated:** `GET /billing/countries`. It feeds the country dropdown of the
institution registration form, which needs every country.

### Backend Files

- `backend/app/core/pagination.py` - new
- `backend/app/modules/admin/{schemas,service,router}.py`
- `backend/app/modules/institutions/{schemas,service,router}.py` (operators list)
- `backend/app/modules/users/{schemas,service,router}.py` (search)

### Backend Status

- [x] `core/pagination.py` created
- [x] Admin institutions list paginated, with `status` filter
- [x] Operators list paginated
- [x] Users search paginated

## Frontend

### Requirement 1: Previous / Next navigation

#### Acceptance Criteria

1. `ListItems` SHALL accept `pagination`, `onPrevious` and `onNext`.
2. THE "Anterior" button SHALL be shown only when `has_previous` is true, and "Seguinte" only when `has_next` is true.
3. WHEN a button is clicked, THE page SHALL request the previous/next page from the backend.
4. THE navigation SHALL also be shown on an empty page that has a previous page.

### Requirement 2: Pages

1. Institutions page: the status filter is sent to the backend (`?status=`); changing it returns to page 1. After an action, a row whose new status no longer matches the filter leaves the list.
2. Operators page: the list and the search results keep their own page. The search dialog loads page 1; next/previous call the search again with the same name.

### Proxy routes and clients

The Next.js proxies forward the query string (`page`, `page_size`, `status`, `name`).
The API clients take a `page` argument.

## Frontend Files

- `frontend/src/types/pagination.ts` - new (`Pagination`)
- `frontend/src/components/common/ListItems.tsx`
- `frontend/src/types/admin.ts`, `frontend/src/types/institutions.ts`
- `frontend/src/lib/api/admin.ts`, `frontend/src/lib/api/operators.ts`
- `frontend/src/app/api/admin/institutions/route.ts`
- `frontend/src/app/api/institutions/operators/route.ts`
- `frontend/src/app/api/users/search/route.ts`
- `frontend/src/components/institutions/SearchUserDialog.tsx`
- `frontend/src/app/dashboard/institutions/list/page.tsx`
- `frontend/src/app/dashboard/operators/list/page.tsx`

## Frontend Status

- [x] `Pagination` type and `ListItems` navigation
- [x] API clients and proxy routes
- [x] Institutions page (server-side filter)
- [x] Operators page (list and search)
