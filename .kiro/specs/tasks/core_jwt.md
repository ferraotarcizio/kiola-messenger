# JWT Extract Fields Specification

## Overview

Utility function to extract useful fields from a JWT without full validation or database queries.

## Function: jwt_extract_fields

Location: `backend/app/core/jwt.py`

### Signature

```python
def jwt_extract_fields(token: str) -> dict[str, Any]:
```

### Description

Extracts useful fields from JWT payload (user_id, name, role, type, institution_details) without full validation. Useful for quick access to token data in contexts where validation has already been performed.

### Return

```python
{
    "user_id": str | None,
    "name": str | None,
    "role": str | None,
    "type": str | None,
    "institution_details": dict | None,
}
```

### JWT Fields (generated in `users/service.py:generate_login_jwt`)

- **type="normal"**: user_id, name, role, institution_details{id, name, status}
- **type="choose_institution"**: user_id, name
- **type="super"**: user_id, name, role

## Implementation

- [x] jwt_extract_fields function implemented
- [x] Uses decode_access_token to validate and decode
- [x] Returns normalized dictionary

## Comparison with Django

- **Django**: `@decorator` for authentication
- **FastAPI**: `Depends()` as dependency injection

## Status

- [x] Implemented
