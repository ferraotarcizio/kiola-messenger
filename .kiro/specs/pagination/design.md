# Design Document

## Overview

A reusable backend module and a shared frontend list component. Services fetch a window of rows, and one helper turns the rows into a page plus its metadata.

## Components and Interfaces

Backend (`backend/app/core/pagination.py`):

- `DEFAULT_PAGE_SIZE = 20`, `MAX_PAGE_SIZE = 100`.
- `PaginationParams(page, page_size)` and the dependency `pagination_params` (`?page=&page_size=`).
- `PageInfo(page, page_size, has_next, has_previous)`.
- `get_window(params)` returns `(limit, offset)` with `limit = page_size + 1`.
- `build_page(rows, params)` trims the look-ahead row and returns `(rows, PageInfo)`.

Each paginated service calls `get_window`, applies `.limit().offset()` to its query and returns `build_page(rows, params)`. Each response schema gets `pagination: PageInfo | None`.

Frontend:

- `types/pagination.ts` (`Pagination`).
- `ListItems` renders Previous and Next from `pagination`.
- Pages keep `page` in state and reload when it changes.

## Design Decisions

- **One place for the page size.** Only `DEFAULT_PAGE_SIZE` needs to change. The frontend sends `page` only.
- **No page count.** Looking one row ahead avoids a `COUNT` on every request, so the interface has Previous and Next but no "page X of Y".
- **Stable pages.** Every ordering ends with `id`.
- **Countries excluded.** The registration dropdown needs the full list.

## Error Handling

Out-of-range parameters are rejected by FastAPI validation. A page beyond the last returns an empty list with `has_previous: true`, and the list component still shows Previous.
