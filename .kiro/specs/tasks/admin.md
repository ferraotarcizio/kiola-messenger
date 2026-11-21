# Admin Institutions Specification

## Overview

Admin module for reviewing and managing institutions: backend (services, API)
and frontend (dashboard page "Instituições" → "Listar", for `admin_major`).
No model or migration changes: it uses `Institution.status`
(`pending`, `approved`, `rejected`, `suspended`).

## Backend

### Status transitions

| Service                  | From                               | To          |
| ------------------------ | ---------------------------------- | ----------- |
| `approve_institution`    | `pending`, `rejected`, `suspended` | `approved`  |
| `reject_institution`     | `pending`                          | `rejected`  |
| `deactivate_institution` | `approved`                         | `suspended` |

"Aprovar" and "Reativar" are two labels for the same service (`approve_institution`).
A transition from any other status returns `success: false` and changes nothing.

### API Endpoints

All restricted to `admin_major` via `Security.permission("admin_major")`.
All receive `institution_id` and return the envelope `{success, message, local, data}`.

#### GET /admin/institutions

List all institutions (no pagination), ordered by name. Country is loaded with
`joinedload` (single query). `local = "list_institutions"`.

```json
{
  "success": true,
  "message": "Institutions retrieved successfully!",
  "local": "list_institutions",
  "data": [
    {
      "id": "uuid",
      "name": "Ministry of Health",
      "type": "government",
      "country_name": "Portugal",
      "description": "text or null",
      "status": "pending"
    }
  ]
}
```

#### PATCH /admin/institutions/{institution_id}/approve

`pending | rejected | suspended` → `approved`. `local = "approve_institution"`.
Returns the updated institution in `data`.

#### PATCH /admin/institutions/{institution_id}/reject

`pending` → `rejected`. `local = "reject_institution"`.

#### PATCH /admin/institutions/{institution_id}/deactivate

`approved` → `suspended`. `local = "deactivate_institution"`.

Errors (same envelope, `success: false`): "Institution not found!" (unknown or
invalid id) and "Institution cannot be <action> from its current status.".

### Backend Files

- `backend/app/modules/admin/schemas.py` - InstitutionResponse, InstitutionListResponse, InstitutionDetailResponse
- `backend/app/modules/admin/service.py` - list_institutions(), approve_institution(), reject_institution(), deactivate_institution()
- `backend/app/modules/admin/router.py` - GET /admin/institutions, PATCH .../approve, .../reject, .../deactivate

### Backend Status

- [x] Schemas created
- [x] Services implemented (list, approve, reject, deactivate)
- [x] Routes implemented and protected with `Security.permission("admin_major")`

## Frontend

### Scope

Page `/dashboard/institutions/list` (menu "Instituições" → "Listar", link already
exists in `menuItems.ts`).

### Requirement 1: Institutions listing with actions

**User Story:** As an `admin_major` user, I want to see all institutions and
change their status, so that I can approve, reject, deactivate or reactivate them.

#### Acceptance Criteria

1. THE page SHALL call the list service once on load and render the result with `ListItems`.
2. EACH row SHALL display: Nome, Tipo, País, Descrição ("—" when empty) and Estado.
3. THE page SHALL have a status filter (`Dropdown`): Todos, Pendentes, Aprovadas, Rejeitadas, Suspensas. Filtering is done on the client.
4. THE action buttons SHALL depend on the status:

| Status      | Buttons                                  |
| ----------- | ---------------------------------------- |
| `pending`   | "Aprovar" (approve), "Rejeitar" (reject) |
| `approved`  | "Desativar" (deactivate)                 |
| `suspended` | "Reativar" (approve)                     |
| `rejected`  | "Reativar" (approve)                     |

5. WHEN the user clicks "Rejeitar" or "Desativar", THE system SHALL ask for confirmation (`Confirmation`) before calling the service. Other buttons call the service directly.
6. WHEN an action succeeds, THE system SHALL replace the row with the returned institution and show the backend `message` in a success `Snackbar`.
7. WHEN an action fails, THE system SHALL show the backend `message` in an error `Snackbar` without altering the row.

### Requirement 2: Authenticated proxy routes

Next.js Route Handlers read the session JWT server-side and forward to the
backend, returning its response unchanged (same pattern as billing):
`GET /api/admin/institutions`, `PATCH /api/admin/institutions/[id]/approve`,
`.../reject`, `.../deactivate`.

## Frontend Files

- `frontend/src/types/admin.ts` - Institution, InstitutionStatus, InstitutionType, InstitutionListResponse, InstitutionDetailResponse
- `frontend/src/lib/api/admin.ts` - listInstitutions(), approveInstitution(), rejectInstitution(), deactivateInstitution()
- `frontend/src/app/api/admin/institutions/route.ts` - `GET` proxy
- `frontend/src/app/api/admin/institutions/[id]/approve/route.ts` - `PATCH` proxy
- `frontend/src/app/api/admin/institutions/[id]/reject/route.ts` - `PATCH` proxy
- `frontend/src/app/api/admin/institutions/[id]/deactivate/route.ts` - `PATCH` proxy
- `frontend/src/app/dashboard/institutions/list/page.tsx` - list page

## Frontend Status

- [x] Types and API client
- [x] Proxy routes
- [x] List page (filter, actions, confirmation, snackbar)
