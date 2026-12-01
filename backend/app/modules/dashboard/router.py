"""API route of the dashboard module (prefix `/dashboard`).

One route gives the numbers of the caller. The scope comes from the JWT only: an `admin` or an
`operator` gets the numbers of their institution, and an `admin_major` gets the numbers of the
platform. `get_caller_identity` already refuses every other role with the standard 401. A failure
is answered in the envelope, and an unexpected one names only the exception class, because a
database text may carry row values.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.jwt import CallerIdentity, get_caller_identity
from app.db.session import get_db
from app.modules.dashboard import service
from app.modules.dashboard.schemas import DashboardResponse

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardResponse)
def get_summary(
    identity: CallerIdentity = Depends(get_caller_identity),
    db: Session = Depends(get_db),
) -> DashboardResponse:
    """The numbers of the dashboard for the caller. Changes nothing."""
    local = "dashboard_summary"
    try:
        if identity.role == "admin_major":
            data = service.platform_summary(db)
        else:
            data = service.institution_summary(db, identity.institution_id)
        return DashboardResponse(
            success=True,
            message="Dashboard summary retrieved successfully!",
            local=local,
            data=data,
        )
    except Exception as exc:
        return DashboardResponse(
            success=False, message=f"Something went wrong: {type(exc).__name__}", local=local
        )
