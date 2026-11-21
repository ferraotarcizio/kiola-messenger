"""Shared JWT helpers and route-level permission enforcement."""

import os
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

JWT_ALGORITHM = "HS256"

_bearer_scheme = HTTPBearer(auto_error=False)


def _get_secret_key() -> str:
    secret_key = os.getenv("JWT_SECRET_KEY")
    if not secret_key:
        raise RuntimeError("JWT_SECRET_KEY environment variable is not set.")
    return secret_key


def create_access_token(payload: dict[str, Any], expires_minutes: int) -> str:
    """Create a signed JWT with an `exp` claim set `expires_minutes` from now."""
    to_encode = payload.copy()
    to_encode["exp"] = datetime.now(timezone.utc) + timedelta(minutes=expires_minutes)
    return jwt.encode(to_encode, _get_secret_key(), algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and verify a JWT. Raises jwt exceptions if invalid/expired."""
    return jwt.decode(token, _get_secret_key(), algorithms=[JWT_ALGORITHM])


class Security:
    """Route-level permission enforcement.

    FastAPI has no `@login_required`-style decorator like Django. The idiomatic
    equivalent is a dependency injected via `Depends(...)`, which FastAPI resolves
    before the route body runs. `Security.permission(...)` returns such a
    dependency: attach it to a router/route via `dependencies=[Security.permission("admin_major")]`
    (no return value used) and FastAPI will reject the request before the
    endpoint executes if the caller's JWT `role` does not match.

    Example:
        router = APIRouter(
            prefix="/billing",
            tags=["billing"],
            dependencies=[Security.permission("admin_major")],
        )
    """

    @staticmethod
    def permission(permission: str):
        """Build a FastAPI dependency that only allows callers whose JWT `role`
        claim equals `permission`.

        Raises HTTP 401 (via the standard Kiola response envelope) when the
        token is missing/invalid or the role does not match.
        """
        if not permission:
            raise ValueError("permission must be a non-empty string.")

        def _check_permission(
            credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
        ) -> None:
            if credentials is None:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail={
                        "success": False,
                        "message": "Unauthorised access.",
                        "local": "permission",
                    },
                )

            try:
                token_payload = decode_access_token(credentials.credentials)
            except jwt.InvalidTokenError:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail={
                        "success": False,
                        "message": "Unauthorised access.",
                        "local": "permission",
                    },
                ) from None

            role = token_payload.get("role")
            if role != permission:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail={
                        "success": False,
                        "message": "Unauthorised access.",
                        "local": "permission",
                    },
                )

        return Depends(_check_permission)

    @staticmethod
    def optional_role():
        """Build a FastAPI dependency that returns the caller's JWT `role` claim,
        or `None` if there is no token, the token is invalid/expired, or it has
        no `role` claim. Never raises — use for routes that adapt their response
        based on role but remain accessible to unauthenticated callers.

        Example:
            def list_countries(role: str | None = Depends(Security.optional_role())): ...
        """

        def _get_role(
            credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
        ) -> str | None:
            if credentials is None:
                return None

            try:
                token_payload = decode_access_token(credentials.credentials)
            except jwt.InvalidTokenError:
                return None

            return token_payload.get("role")

        return Depends(_get_role)
