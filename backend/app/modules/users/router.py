"""API routes for the users module."""

import uuid
from typing import Any

from fastapi import APIRouter, Body, Depends, Query
from sqlalchemy.orm import Session

from app.core.jwt import CallerIdentity, get_caller_identity, get_caller_institution_id
from app.core.pagination import PaginationParams, pagination_params
from app.core.security import Security
from app.db.session import get_db
from app.modules.users import service
from app.modules.users.schemas import (
    EmailVerificationRequest,
    EmailVerificationResponse,
    LoginRequest,
    LoginResponse,
    ProfileData,
    ProfileResponse,
    SearchUsersResponse,
)
from app.workers.email_tasks import send_email_task

LOGIN_FAILURE_MESSAGES = {
    "not_found": "User not found!",
    "not_active": "User is not active!",
    "not_verified": "User is not verified!",
    "invalid_password": "Invalid password!",
    "membership_inactive": "Unauthorized access!",
    "institution_not_allowed": "Unauthorized access!",
}

router = APIRouter(prefix="/users", tags=["users"])

VERIFICATION_EMAIL_SUBJECT = "Kiola Messenger — Email Verification Code"
VERIFICATION_EMAIL_TEMPLATE = """Kiola Messenger

Use this code to activate your institution's account and start using Kiola Messenger.

{code}

This code expires in 10 minutes. If you did not request this, please ignore this email.
"""


@router.post("/email-verification", response_model=EmailVerificationResponse)
def request_email_verification(
    payload: EmailVerificationRequest, db: Session = Depends(get_db)
) -> EmailVerificationResponse:
    """Validate a Turnstile token and send a 6-digit email verification code."""
    
    if not service.validate_turnstile_code(payload.turnstile_code):
        return EmailVerificationResponse(
            success=False,
            message="Invalid turnstile code!",
            local="email_verification",
        )
    
    _verification, code = service.create_verification(db, payload.email)

    send_email_task.delay(
        to=[payload.email],
        subject=VERIFICATION_EMAIL_SUBJECT,
        content=VERIFICATION_EMAIL_TEMPLATE.format(code=code),
    )

    return EmailVerificationResponse(
        success=True,
        message="Verification code sent!",
        local="email_verification",
    )


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> LoginResponse:
    """Authenticate a user and issue a JWT (normal, super, or choose_institution)."""
    user, failure_reason = service.authenticate_user(db, payload.email, payload.password)

    if failure_reason is not None:
        return LoginResponse(
            success=False,
            message=LOGIN_FAILURE_MESSAGES[failure_reason],
            local="login",
        )

    access_token = service.generate_login_jwt(user)
    if access_token is None:
        return LoginResponse(
            success=False,
            message="User not found!",
            local="login",
        )

    return LoginResponse(
        success=True,
        message="Login successful!",
        local="login",
        access_token=access_token,
    )


@router.get("/me", response_model=ProfileResponse)
def get_profile(
    caller: CallerIdentity = Depends(get_caller_identity),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    """Return the profile of the logged-in user (admin, operator or admin_major)."""
    local = "get_profile"
    try:
        profile = service.get_profile(db, caller.user_id, caller.role, caller.institution_id)
    except service.ProfileNotFoundError:
        return ProfileResponse(success=False, message="Profile not found!", local=local)
    except Exception as exc:
        return ProfileResponse(
            success=False, message=f"Something went wrong: {exc}", local=local
        )

    return ProfileResponse(
        success=True,
        message="Profile retrieved successfully!",
        local=local,
        data=ProfileData(**profile),
    )


@router.patch("/me", response_model=ProfileResponse)
def update_profile(
    changes: dict[str, Any] = Body(...),
    caller: CallerIdentity = Depends(get_caller_identity),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    """Update the editable profile fields of the logged-in user.

    The body is a free dict on purpose: a field the role may not change must answer
    "Unauthorised action!" in the Kiola envelope, not a generic 422.
    """
    local = "update_profile"
    try:
        profile = service.update_profile(
            db, caller.user_id, caller.role, caller.institution_id, changes
        )
    except service.UnauthorisedActionError:
        return ProfileResponse(success=False, message="Unauthorised action!", local=local)
    except service.InvalidProfileDataError as exc:
        return ProfileResponse(success=False, message=str(exc), local=local)
    except service.ProfileNotFoundError:
        return ProfileResponse(success=False, message="Profile not found!", local=local)
    except Exception as exc:
        return ProfileResponse(
            success=False, message=f"Something went wrong: {exc}", local=local
        )

    return ProfileResponse(
        success=True,
        message="Profile updated successfully!",
        local=local,
        data=ProfileData(**profile),
    )


@router.get(
    "/search",
    response_model=SearchUsersResponse,
    dependencies=[Security.permission("admin")],
)
def search_users(
    name: str = Query(min_length=1, max_length=150),
    params: PaginationParams = Depends(pagination_params),
    institution_id: uuid.UUID = Depends(get_caller_institution_id),
    db: Session = Depends(get_db),
) -> SearchUsersResponse:
    """Search the operators of the caller's institution by name."""
    local = "search_users"
    search_name = name.strip()
    if not search_name:
        return SearchUsersResponse(success=False, message="Name is required.", local=local)

    try:
        users, pagination = service.search_users(db, institution_id, search_name, params)
    except Exception as exc:
        return SearchUsersResponse(
            success=False, message=f"Something went wrong: {exc}", local=local
        )

    return SearchUsersResponse(
        success=True,
        message="Users retrieved successfully!",
        local=local,
        data=users,
        pagination=pagination,
    )
