"""Business logic for the admin module."""

import uuid

from sqlalchemy.orm import Session, joinedload

from app.core.pagination import PageInfo, PaginationParams, build_page, get_window
from app.modules.institutions.enums import InstitutionStatus
from app.modules.institutions.models import Institution


class InstitutionNotFoundError(Exception):
    """Raised when the id is invalid or matches no institution."""


class InvalidInstitutionStatusError(Exception):
    """Raised when the transition is not allowed from the current status."""


def list_institutions(
    db: Session, params: PaginationParams, status: InstitutionStatus | None = None
) -> tuple[list[Institution], PageInfo]:
    """List one page of institutions (optionally by status) with their country in a single query."""
    query = db.query(Institution).options(joinedload(Institution.country))
    if status is not None:
        query = query.filter(Institution.status == status)

    limit, offset = get_window(params)
    rows = query.order_by(Institution.name, Institution.id).limit(limit).offset(offset).all()
    return build_page(rows, params)


def _change_status(
    db: Session,
    institution_id: str,
    target: InstitutionStatus,
    allowed_from: set[InstitutionStatus],
) -> Institution:
    """Move an institution to `target` if its current status is in `allowed_from`."""
    try:
        parsed_id = uuid.UUID(institution_id)
    except ValueError:
        raise InstitutionNotFoundError(institution_id) from None

    institution = (
        db.query(Institution)
        .options(joinedload(Institution.country))
        .filter(Institution.id == parsed_id)
        .with_for_update(of=Institution)
        .first()
    )
    if institution is None:
        raise InstitutionNotFoundError(institution_id)

    if institution.status not in allowed_from:
        db.rollback()
        raise InvalidInstitutionStatusError(institution.status.value)

    institution.status = target
    db.commit()
    db.refresh(institution)
    return institution


def approve_institution(db: Session, institution_id: str) -> Institution:
    """Approve (or reactivate) an institution: pending | rejected | suspended -> approved."""
    return _change_status(
        db,
        institution_id,
        InstitutionStatus.APPROVED,
        {InstitutionStatus.PENDING, InstitutionStatus.REJECTED, InstitutionStatus.SUSPENDED},
    )


def reject_institution(db: Session, institution_id: str) -> Institution:
    """Reject a pending institution: pending -> rejected."""
    return _change_status(
        db, institution_id, InstitutionStatus.REJECTED, {InstitutionStatus.PENDING}
    )


def deactivate_institution(db: Session, institution_id: str) -> Institution:
    """Deactivate an approved institution: approved -> suspended."""
    return _change_status(
        db, institution_id, InstitutionStatus.SUSPENDED, {InstitutionStatus.APPROVED}
    )
