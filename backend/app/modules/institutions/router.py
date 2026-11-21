"""API routes for the institutions module."""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.jwt import get_caller_institution_id
from app.core.pagination import PaginationParams, pagination_params
from app.core.security import Security
from app.db.session import get_db
from app.modules.institutions import service
from app.modules.institutions.enums import MembershipStatus
from app.modules.institutions.schemas import (
    InstitutionRegistrationRequest,
    InstitutionRegistrationResponse,
    OperatorInviteRequest,
    OperatorInviteResponse,
    OperatorListResponse,
    OperatorRegistrationRequest,
    OperatorRegistrationResponse,
    OperatorStatusResponse,
)
from app.modules.institutions.service import (
    CountryDoesNotExistError,
    InvalidInvitationError,
    UserAlreadyExistsError,
)

router = APIRouter(prefix="/institutions", tags=["institutions"])


@router.post("/institution-registration", response_model=InstitutionRegistrationResponse)
def register_institution(
    payload: InstitutionRegistrationRequest, db: Session = Depends(get_db)
) -> InstitutionRegistrationResponse:
    """Register a new institution together with its admin user."""
    password_error = service.validate_password(payload.password, payload.confirm_password)
    if password_error is not None:
        return InstitutionRegistrationResponse(
            success=False,
            message=password_error,
            local="institution_registration",
        )

    verification = service.verify_email_code(db, payload.email, payload.verification_code)
    if verification is None:
        return InstitutionRegistrationResponse(
            success=False,
            message="Invalid verification code.",
            local="institution_registration",
        )

    try:
        user, institution, membership = service.create_institution(
            db,
            verification=verification,
            full_name=payload.full_name,
            contact=payload.contact,
            email=payload.email,
            password=payload.password,
            institution_name=payload.institution_name,
            institution_type=payload.institution_type,
            institution_country_id=payload.institution_country_id,
            institution_description=payload.institution_description,
        )
    except UserAlreadyExistsError:
        return InstitutionRegistrationResponse(
            success=False,
            message="User already exists!",
            local="institution_registration",
        )
    except CountryDoesNotExistError:
        return InstitutionRegistrationResponse(
            success=False,
            message="Country does not exist.",
            local="institution_registration",
        )
    except Exception as exc:
        return InstitutionRegistrationResponse(
            success=False,
            message=f"Something went wrong: {exc}",
            local="institution_registration",
        )

    access_token = service.generate_jwt(user, institution, membership)

    return InstitutionRegistrationResponse(
        success=True,
        message="Institution registered successfully!",
        local="institution_registration",
        access_token=access_token,
    )


@router.post(
    "/operators/invite",
    response_model=OperatorInviteResponse,
    dependencies=[Security.permission("admin")],
)
def invite_operators(
    payload: OperatorInviteRequest,
    institution_id: uuid.UUID = Depends(get_caller_institution_id),
    db: Session = Depends(get_db),
) -> OperatorInviteResponse:
    """Invite one or up to 20 people (by email) to join the caller's institution as operators."""
    try:
        result = service.invite_operators(db, institution_id, payload.email)
    except Exception as exc:
        return OperatorInviteResponse(
            success=False,
            message=f"Something went wrong: {exc}",
            local="operator_invitation",
        )

    return OperatorInviteResponse(
        success=result.success,
        message=result.message,
        local="operator_invitation",
        invited=result.invited,
        already_exists=result.already_exists,
    )


@router.get(
    "/operators",
    response_model=OperatorListResponse,
    dependencies=[Security.permission("admin")],
)
def list_operators(
    params: PaginationParams = Depends(pagination_params),
    institution_id: uuid.UUID = Depends(get_caller_institution_id),
    db: Session = Depends(get_db),
) -> OperatorListResponse:
    """List one page of the operators of the caller's institution."""
    local = "list_operators"
    try:
        operators, pagination = service.list_operators(db, institution_id, params)
    except Exception as exc:
        return OperatorListResponse(
            success=False, message=f"Something went wrong: {exc}", local=local
        )

    return OperatorListResponse(
        success=True,
        message="Operators retrieved successfully!",
        local=local,
        data=operators,
        pagination=pagination,
    )


@router.post("/operators/register", response_model=OperatorRegistrationResponse)
def register_operator(
    payload: OperatorRegistrationRequest, db: Session = Depends(get_db)
) -> OperatorRegistrationResponse:
    """Register an invited operator from an invitation token. Public: the token is the credential."""
    local = "operator_registration"

    password_error = service.validate_password(payload.password, payload.confirm_password)
    if password_error is not None:
        return OperatorRegistrationResponse(success=False, message=password_error, local=local)

    try:
        user, institution, membership = service.register_operator(
            db,
            token=payload.token,
            name=payload.name,
            contact=payload.contact,
            password=payload.password,
        )
    except InvalidInvitationError:
        return OperatorRegistrationResponse(
            success=False, message="Invalid or expired invitation.", local=local
        )
    except UserAlreadyExistsError:
        return OperatorRegistrationResponse(
            success=False, message="User already exists!", local=local
        )
    except Exception as exc:
        return OperatorRegistrationResponse(
            success=False, message=f"Something went wrong: {exc}", local=local
        )

    return OperatorRegistrationResponse(
        success=True,
        message="Operator registered successfully!",
        local=local,
        access_token=service.generate_jwt(user, institution, membership),
    )


def _change_operator_status(
    db: Session,
    user_id: uuid.UUID,
    institution_id: uuid.UUID,
    status: MembershipStatus,
    local: str,
    success_message: str,
) -> OperatorStatusResponse:
    """Shared body of activate/deactivate: one UPDATE scoped to the caller's institution."""
    try:
        updated = service.set_operator_status(db, user_id, institution_id, status)
    except Exception as exc:
        return OperatorStatusResponse(
            success=False, message=f"Something went wrong: {exc}", local=local
        )

    if not updated:
        return OperatorStatusResponse(success=False, message="Operator not found!", local=local)
    return OperatorStatusResponse(success=True, message=success_message, local=local)


@router.patch(
    "/operators/{user_id}/activate",
    response_model=OperatorStatusResponse,
    dependencies=[Security.permission("admin")],
)
def activate_operator(
    user_id: uuid.UUID,
    institution_id: uuid.UUID = Depends(get_caller_institution_id),
    db: Session = Depends(get_db),
) -> OperatorStatusResponse:
    """Set an operator's membership status to active (caller's institution only)."""
    return _change_operator_status(
        db,
        user_id,
        institution_id,
        MembershipStatus.ACTIVE,
        "operator_activation",
        "Operator activated successfully!",
    )


@router.patch(
    "/operators/{user_id}/deactivate",
    response_model=OperatorStatusResponse,
    dependencies=[Security.permission("admin")],
)
def deactivate_operator(
    user_id: uuid.UUID,
    institution_id: uuid.UUID = Depends(get_caller_institution_id),
    db: Session = Depends(get_db),
) -> OperatorStatusResponse:
    """Set an operator's membership status to inactive (caller's institution only)."""
    return _change_operator_status(
        db,
        user_id,
        institution_id,
        MembershipStatus.INACTIVE,
        "operator_deactivation",
        "Operator deactivated successfully!",
    )
