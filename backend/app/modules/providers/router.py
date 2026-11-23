"""API routes for the providers module (prefix `/providers`).

Every route is admin only. The institution id and the user id come from the JWT only, never
from the request. Business failures answer HTTP 200 with `success: false` in the envelope, like
the messaging routes. Callers that are not admins get the standard 401 `permission` envelope.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.jwt import CallerIdentity, get_member_identity
from app.core.pagination import PaginationParams, pagination_params
from app.core.security import Security
from app.db.session import get_db
from app.modules.providers import service
from app.modules.providers.schemas import (
    ProviderCreateRequest,
    ProviderDeleteResponse,
    ProviderDetailResponse,
    ProviderListResponse,
    ProviderSelectResponse,
    ProviderTypeListResponse,
    ProviderUpdateRequest,
)

router = APIRouter(
    prefix="/providers",
    tags=["providers"],
    dependencies=[Security.permission("admin")],
)


def _error_message(exc: Exception) -> str:
    """Expected business errors keep their message.

    Anything else returns only the exception class name, never ``str(exc)``, because database
    error texts can carry row values such as credentials (Requirement 5.7).
    """
    if isinstance(exc, service.ProviderServiceError):
        return exc.message
    return f"Something went wrong: {type(exc).__name__}"


# The `/types` route is declared before the `/{provider_id}` routes.


@router.get("/types", response_model=ProviderTypeListResponse)
def list_provider_types() -> ProviderTypeListResponse:
    """Describe each provider type and the credential fields its form needs."""
    local = "provider_types"
    try:
        return ProviderTypeListResponse(
            success=True,
            message="Provider types retrieved successfully!",
            local=local,
            data=service.provider_types(),
        )
    except Exception as exc:
        return ProviderTypeListResponse(success=False, message=_error_message(exc), local=local)


@router.get("", response_model=ProviderListResponse)
def list_providers(
    params: PaginationParams = Depends(pagination_params),
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> ProviderListResponse:
    """List one page of the institution's providers, with the Virtual entry on page 1."""
    local = "list_providers"
    try:
        items, pagination = service.list_providers(db, identity.institution_id, params)
        return ProviderListResponse(
            success=True,
            message="Providers retrieved successfully!",
            local=local,
            data=items,
            pagination=pagination,
        )
    except Exception as exc:
        return ProviderListResponse(success=False, message=_error_message(exc), local=local)


@router.post("", response_model=ProviderDetailResponse)
def create_provider(
    payload: ProviderCreateRequest,
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> ProviderDetailResponse:
    """Create a provider for the caller's institution. It is not selected automatically."""
    local = "provider_creation"
    try:
        provider = service.create_provider(db, identity.institution_id, identity.user_id, payload)
        return ProviderDetailResponse(
            success=True,
            message="Provider created successfully!",
            local=local,
            data=provider,
        )
    except Exception as exc:
        return ProviderDetailResponse(success=False, message=_error_message(exc), local=local)


@router.patch("/{provider_id}", response_model=ProviderDetailResponse)
def update_provider(
    provider_id: str,
    payload: ProviderUpdateRequest,
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> ProviderDetailResponse:
    """Update the name and/or credentials of a provider. A blank or masked secret is kept."""
    local = "provider_update"
    try:
        provider = service.update_provider(db, identity.institution_id, provider_id, payload)
        return ProviderDetailResponse(
            success=True,
            message="Provider updated successfully!",
            local=local,
            data=provider,
        )
    except Exception as exc:
        return ProviderDetailResponse(success=False, message=_error_message(exc), local=local)


@router.post("/{provider_id}/select", response_model=ProviderSelectResponse)
def select_provider(
    provider_id: str,
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> ProviderSelectResponse:
    """Make a provider the preferred one. The id `virtual` selects the Virtual provider."""
    local = "provider_selection"
    try:
        service.select_provider(db, identity.institution_id, provider_id)
        return ProviderSelectResponse(
            success=True, message="Provider selected successfully!", local=local
        )
    except Exception as exc:
        return ProviderSelectResponse(success=False, message=_error_message(exc), local=local)


@router.delete("/{provider_id}", response_model=ProviderDeleteResponse)
def delete_provider(
    provider_id: str,
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> ProviderDeleteResponse:
    """Remove a provider that is not preferred."""
    local = "provider_removal"
    try:
        service.delete_provider(db, identity.institution_id, provider_id)
        return ProviderDeleteResponse(
            success=True, message="Provider removed successfully!", local=local
        )
    except Exception as exc:
        return ProviderDeleteResponse(success=False, message=_error_message(exc), local=local)
