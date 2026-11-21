# Design Document

## Overview

The `admin` backend module exposes one list route and three status routes. The frontend page `/dashboard/institutions/list` is reached from Institutions → List in the menu of `admin_major`. No model change is needed: it uses `Institution.status`.

## Status transitions

| Service                  | From                         | To        |
| ------------------------ | ---------------------------- | --------- |
| `approve_institution`    | pending, rejected, suspended | approved  |
| `reject_institution`     | pending                      | rejected  |
| `deactivate_institution` | approved                     | suspended |

## Components and Interfaces

Backend (`backend/app/modules/admin/`):

- `schemas.py`: `InstitutionResponse`, `InstitutionListResponse` (with `pagination`), `InstitutionDetailResponse`.
- `service.py`: `list_institutions(db, params, status)` (`joinedload` on the country, ordered by name and id) and the three status services built on one `_change_status` helper (`SELECT ... FOR UPDATE`, update, commit, rollback on failure). Errors: `InstitutionNotFoundError`, `InvalidInstitutionStatusError`.
- `router.py`: `GET /admin/institutions`, `PATCH .../approve`, `.../reject`, `.../deactivate`, all with `Security.permission("admin_major")`.

Frontend:

- `app/dashboard/institutions/list/page.tsx`, `lib/api/admin.ts`, `types/admin.ts`, and route handlers under `app/api/admin/institutions/**`.

## Design Decisions

- **Approve and Reactivate share one route.** Two labels, one transition.
- **Server-side filter.** The filter is a backend parameter, because filtering one page in the browser would give uneven pages.
- **Validated transitions.** The frontend hides buttons the backend would refuse, but the backend is the authority.
- **Row lock.** `FOR UPDATE` with `of=Institution` serialises concurrent changes and avoids locking the joined country row.
- **Route takes a string id.** The id is parsed in the service so an invalid id gets the envelope message instead of a FastAPI 422.

## Error Handling

Unknown ids, invalid transitions and unexpected errors return the envelope with the locals `approve_institution`, `reject_institution` and `deactivate_institution`. Authorisation failures return the standard 401 with `local: "permission"`.
