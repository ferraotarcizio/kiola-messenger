"""API routes for the admin module."""

from collections.abc import Callable

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.pagination import PaginationParams, pagination_params
from app.core.security import Security
from app.db.session import get_db
from app.modules.admin import service
from app.modules.admin.schemas import (
    InstitutionDetailResponse,
    InstitutionListResponse,
    InstitutionResponse,
)
from app.modules.institutions.enums import InstitutionStatus
from app.modules.institutions.models import Institution

router = APIRouter(prefix="/admin", tags=["admin"])


def _to_institution_response(institution: Institution) -> InstitutionResponse:
    return InstitutionResponse(
        id=str(institution.id),
        name=institution.name,
        type=institution.type,
        country_name=institution.country.name,
        description=institution.description,
        status=institution.status,
    )


@router.get(
    "/institutions",
    response_model=InstitutionListResponse,
    dependencies=[Security.permission("admin_major")],
)
def list_institutions(
    status: InstitutionStatus | None = Query(None),
    params: PaginationParams = Depends(pagination_params),
    db: Session = Depends(get_db),
) -> InstitutionListResponse:
    """List one page of institutions, optionally by status. Restricted to `admin_major` role."""
    institutions, pagination = service.list_institutions(db, params, status)

    return InstitutionListResponse(
        success=True,
        message="Institutions retrieved successfully!",
        local="list_institutions",
        data=[_to_institution_response(i) for i in institutions],
        pagination=pagination,
    )


def _change_status(
    change: Callable[[Session, str], Institution],
    db: Session,
    institution_id: str,
    local: str,
    action: str,
    done: str,
) -> InstitutionDetailResponse:
    """Run a status change service and map its outcome to the response envelope."""
    try:
        institution = change(db, institution_id)
    except service.InstitutionNotFoundError:
        return InstitutionDetailResponse(
            success=False, message="Institution not found!", local=local
        )
    except service.InvalidInstitutionStatusError:
        return InstitutionDetailResponse(
            success=False,
            message=f"Institution cannot be {action} from its current status.",
            local=local,
        )

    return InstitutionDetailResponse(
        success=True,
        message=f"Institution {done} successfully!",
        local=local,
        data=_to_institution_response(institution),
    )


@router.patch(
    "/institutions/{institution_id}/approve",
    response_model=InstitutionDetailResponse,
    dependencies=[Security.permission("admin_major")],
)
def approve_institution(
    institution_id: str, db: Session = Depends(get_db)
) -> InstitutionDetailResponse:
    """Approve or reactivate an institution (-> approved). Restricted to `admin_major` role."""
    return _change_status(
        service.approve_institution, db, institution_id,
        "approve_institution", "approved", "approved",
    )


@router.patch(
    "/institutions/{institution_id}/reject",
    response_model=InstitutionDetailResponse,
    dependencies=[Security.permission("admin_major")],
)
def reject_institution(
    institution_id: str, db: Session = Depends(get_db)
) -> InstitutionDetailResponse:
    """Reject a pending institution (-> rejected). Restricted to `admin_major` role."""
    return _change_status(
        service.reject_institution, db, institution_id,
        "reject_institution", "rejected", "rejected",
    )


@router.patch(
    "/institutions/{institution_id}/deactivate",
    response_model=InstitutionDetailResponse,
    dependencies=[Security.permission("admin_major")],
)
def deactivate_institution(
    institution_id: str, db: Session = Depends(get_db)
) -> InstitutionDetailResponse:
    """Deactivate an approved institution (-> suspended). Restricted to `admin_major` role."""
    return _change_status(
        service.deactivate_institution, db, institution_id,
        "deactivate_institution", "deactivated", "deactivated",
    )
