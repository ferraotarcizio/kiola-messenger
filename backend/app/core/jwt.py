"""JWT extraction utilities."""

import uuid
from typing import Any, NamedTuple

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.security import JWT_ALGORITHM, _get_secret_key

_bearer_scheme = HTTPBearer(auto_error=False)


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and verify a JWT. Raises jwt exceptions if invalid/expired."""
    return jwt.decode(token, _get_secret_key(), algorithms=[JWT_ALGORITHM])


def jwt_extract_fields(token: str) -> dict[str, Any]:
    """Extract useful fields from a JWT without full validation.

    Use this for quick access to JWT payload data (e.g., user_id, name,
    institution_details) without needing to query the database.

    For protected endpoints, use the get_current_user dependency instead.
    """
    try:
        payload = decode_access_token(token)
        return {
            "user_id": payload.get("user_id"),
            "name": payload.get("name"),
            "role": payload.get("role"),
            "type": payload.get("type"),
            "institution_details": payload.get("institution_details"),
        }
    except jwt.InvalidTokenError:
        return {
            "user_id": None,
            "name": None,
            "role": None,
            "type": None,
            "institution_details": None,
        }


class CallerIdentity(NamedTuple):
    """Identity extracted from the caller's JWT. `institution_id` is None for `admin_major`."""

    user_id: uuid.UUID
    role: str
    institution_id: uuid.UUID | None


# Roles that have a profile. `admin` and `operator` belong to an institution.
INSTITUTION_ROLES = {"admin", "operator"}
PROFILE_ROLES = INSTITUTION_ROLES | {"admin_major"}


def get_caller_identity(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> CallerIdentity:
    """FastAPI dependency: return `user_id`, `role` and `institution_id` (if any) from the JWT.

    `institution_id` is required for `admin` and `operator` (`institution_details.id`).
    Raises HTTP 401 (standard Kiola envelope) when the token is missing, invalid, expired,
    has an unknown role or lacks a valid id.
    """
    unauthorised = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail={"success": False, "message": "Unauthorised access.", "local": "permission"},
    )
    if credentials is None:
        raise unauthorised

    fields = jwt_extract_fields(credentials.credentials)
    role = fields.get("role")
    if role not in PROFILE_ROLES:
        raise unauthorised

    try:
        user_id = uuid.UUID(str(fields.get("user_id")))
        institution_id = None
        if role in INSTITUTION_ROLES:
            institution_details = fields.get("institution_details")
            if not isinstance(institution_details, dict):
                raise unauthorised
            institution_id = uuid.UUID(str(institution_details.get("id")))
    except ValueError:
        raise unauthorised from None

    return CallerIdentity(user_id=user_id, role=role, institution_id=institution_id)


def get_member_identity(identity: CallerIdentity = Depends(get_caller_identity)) -> CallerIdentity:
    """FastAPI dependency: allow only institution Members (`admin` or `operator`).

    Raises HTTP 401 (standard Kiola envelope) for `admin_major` or when there is no
    institution id. A missing or invalid token is already rejected by `get_caller_identity`.
    """
    if identity.role not in INSTITUTION_ROLES or identity.institution_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"success": False, "message": "Unauthorised access.", "local": "permission"},
        )
    return identity


def get_caller_institution_id(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> uuid.UUID:
    """FastAPI dependency: return `institution_details.id` from a `normal` JWT as a UUID.

    Raises HTTP 401 (standard Kiola envelope) when the token is missing, invalid,
    expired, not of type `normal`, or carries no valid institution id.
    """
    unauthorised = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail={"success": False, "message": "Unauthorised access.", "local": "permission"},
    )
    if credentials is None:
        raise unauthorised

    fields = jwt_extract_fields(credentials.credentials)
    institution_details = fields.get("institution_details")
    if fields.get("type") != "normal" or not isinstance(institution_details, dict):
        raise unauthorised

    try:
        return uuid.UUID(str(institution_details.get("id")))
    except ValueError:
        raise unauthorised from None
