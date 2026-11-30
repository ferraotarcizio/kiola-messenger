"""API routes of the ai_infra module (prefix `/ai-infra`).

Model routes are for `admin` (models of the caller's institution) and `admin_major` (platform
models). The scope comes from the JWT only, never from the request. `POST /ai-infra/query` is a
dry run for an `admin`: it runs the real pipeline and stores and sends nothing. Business failures
answer HTTP 200 with `success: false` in the envelope. Other callers get the standard 401
`permission` envelope.

The answers to real citizens do not pass through here and carry no JWT: see `answering.py`.
"""
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.jwt import CallerIdentity, get_caller_identity, get_member_identity
from app.core.pagination import PaginationParams, pagination_params
from app.core.security import Security
from app.db.session import get_db
from app.modules.ai_infra import query_service, service
from app.modules.ai_infra.enums import QueryOutcome
from app.modules.ai_infra.schemas import (
    AIModelActionResponse,
    AIModelCreateRequest,
    AIModelDetailResponse,
    AIModelListResponse,
    AIModelUpdateRequest,
    QueryData,
    QueryRequest,
    QueryResponse,
)
from app.modules.messaging import service as messaging_service

MANAGER_ROLES = {"admin", "admin_major"}


def get_model_manager(identity: CallerIdentity = Depends(get_caller_identity)) -> CallerIdentity:
    """FastAPI dependency: only `admin` and `admin_major` manage AI models."""
    if identity.role not in MANAGER_ROLES:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"success": False, "message": "Unauthorised access.", "local": "permission"},
        )
    return identity


def _scope(identity: CallerIdentity) -> uuid.UUID | None:
    """The institution of an `admin`, or None (the platform) for an `admin_major`."""
    return identity.institution_id if identity.role == "admin" else None


router = APIRouter(prefix="/ai-infra", tags=["ai-infra"])


def _error_message(exc: Exception) -> str:
    """Expected business errors keep their message.

    Anything else returns only the exception class name, never ``str(exc)``, because database
    and SDK texts can carry the API key.
    """
    if isinstance(exc, service.AIInfraError | messaging_service.MessagingError):
        return exc.message
    return f"Something went wrong: {type(exc).__name__}"


# --------------------------------------------------------------------------- models


@router.get("/models", response_model=AIModelListResponse)
def list_models(
    params: PaginationParams = Depends(pagination_params),
    identity: CallerIdentity = Depends(get_model_manager),
    db: Session = Depends(get_db),
) -> AIModelListResponse:
    """One page of the models of the caller's scope."""
    local = "list_ai_models"
    try:
        items, pagination = service.list_models(db, _scope(identity), params)
        return AIModelListResponse(
            success=True,
            message="AI models retrieved successfully!",
            local=local,
            data=items,
            pagination=pagination,
        )
    except Exception as exc:
        return AIModelListResponse(success=False, message=_error_message(exc), local=local)


@router.post("/models", response_model=AIModelDetailResponse)
def create_model(
    payload: AIModelCreateRequest,
    identity: CallerIdentity = Depends(get_model_manager),
    db: Session = Depends(get_db),
) -> AIModelDetailResponse:
    """Create a model in the caller's scope."""
    local = "ai_model_creation"
    try:
        model = service.create_model(db, _scope(identity), identity.user_id, payload)
        return AIModelDetailResponse(
            success=True, message="AI model created successfully!", local=local, data=model
        )
    except Exception as exc:
        return AIModelDetailResponse(success=False, message=_error_message(exc), local=local)


@router.patch("/models/{model_id}", response_model=AIModelDetailResponse)
def update_model(
    model_id: str,
    payload: AIModelUpdateRequest,
    identity: CallerIdentity = Depends(get_model_manager),
    db: Session = Depends(get_db),
) -> AIModelDetailResponse:
    """Update a model. A blank or masked API key keeps the stored one."""
    local = "ai_model_update"
    try:
        model = service.update_model(db, _scope(identity), model_id, payload)
        return AIModelDetailResponse(
            success=True, message="AI model updated successfully!", local=local, data=model
        )
    except Exception as exc:
        return AIModelDetailResponse(success=False, message=_error_message(exc), local=local)


@router.post("/models/{model_id}/select", response_model=AIModelActionResponse)
def select_model(
    model_id: str,
    identity: CallerIdentity = Depends(get_model_manager),
    db: Session = Depends(get_db),
) -> AIModelActionResponse:
    """Make a model the preferred one of the caller's scope."""
    local = "ai_model_selection"
    try:
        service.select_model(db, _scope(identity), model_id)
        return AIModelActionResponse(
            success=True, message="AI model selected successfully!", local=local
        )
    except Exception as exc:
        return AIModelActionResponse(success=False, message=_error_message(exc), local=local)


@router.delete("/models/{model_id}", response_model=AIModelActionResponse)
def delete_model(
    model_id: str,
    identity: CallerIdentity = Depends(get_model_manager),
    db: Session = Depends(get_db),
) -> AIModelActionResponse:
    """Delete a model of the caller's scope."""
    local = "ai_model_removal"
    try:
        service.delete_model(db, _scope(identity), model_id)
        return AIModelActionResponse(
            success=True, message="AI model removed successfully!", local=local
        )
    except Exception as exc:
        return AIModelActionResponse(success=False, message=_error_message(exc), local=local)


# --------------------------------------------------------------------------- query


@router.post(
    "/query",
    response_model=QueryResponse,
    dependencies=[Security.permission("admin")],
)
def query(
    payload: QueryRequest,
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> QueryResponse:
    """Dry run: run the pipeline on a question and return the transcript and the decision.

    The institution comes from the JWT. Nothing is stored and no SMS is sent. A missing or
    failing model answers `success: false` with the reason, and still returns the transcript.
    """
    local = "ai_query"
    try:
        result = query_service.run_query(
            db, identity.institution_id, payload.group_id, payload.destination_number, payload.query
        )
        data = QueryData(
            query=payload.query.strip(),
            institution_id=identity.institution_id,
            group_id=uuid.UUID(payload.group_id.strip()),
            destination_number=payload.destination_number.strip(),
            outcome=result.outcome,
            replies=result.replies,
            user_message=result.user_message,
            escalation_note=result.escalation_note,
            reason=result.reason,
            messages=result.messages,
        )
        if result.outcome == QueryOutcome.UNAVAILABLE:
            return QueryResponse(
                success=False, message=result.reason or "The AI is unavailable.", local=local, data=data
            )
        return QueryResponse(
            success=True, message="Query completed successfully!", local=local, data=data
        )
    except Exception as exc:
        return QueryResponse(success=False, message=_error_message(exc), local=local)
