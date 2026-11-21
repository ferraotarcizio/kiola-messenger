"""API routes for the billing module."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.security import Security
from app.db.session import get_db
from app.modules.billing import service
from app.modules.billing.enums import CountryStatus
from app.modules.billing.schemas import (
    CountryCreateRequest,
    CountryDetailResponse,
    CountryListResponse,
    CountryResponse,
)

router = APIRouter(prefix="/billing", tags=["billing"])


def _to_country_response(country) -> CountryResponse:
    return CountryResponse(
        id=str(country.id),
        name=country.name,
        code=country.code,
        currency_name=country.currency_name,
        currency_code=country.currency_code,
        status=country.status,
    )


@router.get("/countries", response_model=CountryListResponse)
def list_countries(
    db: Session = Depends(get_db),
    role: str | None = Security.optional_role(),
) -> CountryListResponse:
    """List countries with their currency information.

    `admin_major` callers also see inactive countries; everyone else only
    sees active ones.
    """
    only_active = role != "admin_major"
    countries = service.list_countries(db, only_active=only_active)

    return CountryListResponse(
        success=True,
        message="Countries retrieved successfully!",
        local="list_countries",
        data=[_to_country_response(c) for c in countries],
    )


@router.post(
    "/countries",
    response_model=CountryDetailResponse,
    dependencies=[Security.permission("admin_major")],
)
def add_country(
    payload: CountryCreateRequest, db: Session = Depends(get_db)
) -> CountryDetailResponse:
    """Add a new country. Restricted to `admin_major` role."""
    country = service.create_country(
        db,
        name=payload.name,
        code=payload.code,
        currency_name=payload.currency_name,
        currency_code=payload.currency_code,
    )

    return CountryDetailResponse(
        success=True,
        message="Country created successfully!",
        local="add_country",
        data=_to_country_response(country),
    )


@router.patch(
    "/countries/{country_id}/reactivate",
    response_model=CountryDetailResponse,
    dependencies=[Security.permission("admin_major")],
)
def reactivate_country(country_id: str, db: Session = Depends(get_db)) -> CountryDetailResponse:
    """Reactivate a country (status: inactive -> active). Restricted to `admin_major` role."""
    country = service.set_country_status(db, country_id, CountryStatus.ACTIVE)

    if country is None:
        return CountryDetailResponse(
            success=False,
            message="Country not found!",
            local="reactivate_country",
        )

    return CountryDetailResponse(
        success=True,
        message="Country reactivated successfully!",
        local="reactivate_country",
        data=_to_country_response(country),
    )


@router.patch(
    "/countries/{country_id}/deactivate",
    response_model=CountryDetailResponse,
    dependencies=[Security.permission("admin_major")],
)
def deactivate_country(country_id: str, db: Session = Depends(get_db)) -> CountryDetailResponse:
    """Deactivate a country (status: active -> inactive). Restricted to `admin_major` role."""
    country = service.set_country_status(db, country_id, CountryStatus.INACTIVE)

    if country is None:
        return CountryDetailResponse(
            success=False,
            message="Country not found!",
            local="deactivate_country",
        )

    return CountryDetailResponse(
        success=True,
        message="Country deactivated successfully!",
        local="deactivate_country",
        data=_to_country_response(country),
    )
