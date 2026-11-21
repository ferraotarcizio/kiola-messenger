# Security Module Specification

## Overview

Shared JWT helpers and route-level permission (role-based access control)
enforcement, used across all backend modules.

## Component: `Security` class (`app/core/security.py`)

FastAPI has no Django-style `@login_required` decorator. The idiomatic
equivalent is a dependency injected via `Depends(...)`, resolved by FastAPI
before the route body executes. `Security.permission(permission: str)`
returns such a dependency.

### `Security.permission(permission: str)`

- Reads the `Authorization: Bearer <token>` header from the incoming request.
- Decodes the JWT using the existing `decode_access_token` helper.
- Compares the token's `role` claim against the `permission` argument.
- If the header is missing, the token is invalid/expired, or `role` does not
  match `permission`, raises `HTTPException(401)` with the standard Kiola
  response envelope:

```json
{
  "success": false,
  "message": "Unauthorised access.",
  "local": "permission"
}
```

### Usage

Attach to a single route:

```python
@router.post(
    "/countries",
    dependencies=[Security.permission("admin_major")],
)
def add_country(...):
    ...
```

Or to an entire router (applies to all its routes):

```python
router = APIRouter(
    prefix="/billing",
    tags=["billing"],
    dependencies=[Security.permission("admin_major")],
)
```

## Created / Modified Files

- `backend/app/core/security.py` — added `Security` class with the
  `permission()` static method (dependency factory).

## Status

- [x] `Security.permission()` implemented
- [x] Applied to billing admin-only routes (`add_country`, `reactivate_country`,
      `deactivate_country`)
