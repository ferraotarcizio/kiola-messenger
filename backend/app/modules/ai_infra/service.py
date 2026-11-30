"""Business logic of the AI models: management of the stored LLM configurations.

Every function takes a `scope`: the institution id of an `admin`, or `None` for the platform
(`admin_major`). The scope comes from the JWT only and is part of every predicate, so an id of
another scope behaves exactly like an unknown id. The API key is encrypted on write, masked on
every read path, and decrypted only by `get_ai_provider`.
"""
import logging
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import ColumnElement, delete, func, or_, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import crypto
from app.core.pagination import PageInfo, PaginationParams, build_page, get_window
from app.integrations.llm import urls
from app.modules.ai_infra.models import AIModel
from app.modules.ai_infra.schemas import (
    AIModelCreateRequest,
    AIModelResponse,
    AIModelUpdateRequest,
)

logger = logging.getLogger(__name__)

MAX_MODELS_PER_SCOPE = 20
MAX_DISPLAY_NAME_LENGTH = 100
MAX_MODEL_NAME_LENGTH = 100
MAX_API_KEY_LENGTH = 512

# --------------------------------------------------------------------------- errors


class AIInfraError(Exception):
    """Base class of expected business errors. `message` is returned in the envelope."""

    message = "AI model error."

    def __init__(self, message: str | None = None) -> None:
        if message is not None:
            self.message = message
        super().__init__(self.message)


class AIModelNotFoundError(AIInfraError):
    message = "AI model not found!"


class DuplicateAIModelNameError(AIInfraError):
    message = "An AI model with this name already exists!"


class AIModelLimitError(AIInfraError):
    message = f"A scope cannot have more than {MAX_MODELS_PER_SCOPE} AI models!"


class InvalidAIModelInputError(AIInfraError):
    message = "Invalid input."


class EncryptionNotConfiguredError(AIInfraError):
    message = "Encryption is not configured on the server!"


class NoAIModelError(AIInfraError):
    message = "No AI model is configured."


class AIModelUnavailableError(AIInfraError):
    message = "The AI model cannot be used."


class InvalidQueryError(AIInfraError):
    message = "Invalid query."


# --------------------------------------------------------------------------- helpers


@contextmanager
def _write(db: Session) -> Iterator[None]:
    """Commit on success, roll back before re-raising on any failure."""
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise


def _scope_clause(scope: uuid.UUID | None) -> ColumnElement[bool]:
    """The predicate that confines a query to one scope."""
    return AIModel.institution_id.is_(None) if scope is None else AIModel.institution_id == scope


def _lock_scope(db: Session, scope: uuid.UUID | None) -> None:
    """Serialise the writers of one scope until the transaction ends.

    The platform scope has no row to lock, so an advisory lock keyed on the scope is used for
    both kinds of scope. The unique indexes remain the last line of defence.
    """
    key = f"ai_models:{scope if scope is not None else 'platform'}"
    db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"), {"key": key})


def _parse_id(value: Any) -> uuid.UUID:
    """Parse a UUID; a malformed value raises the same 'not found' error as an unknown id."""
    if isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(str(value))
    except ValueError:
        raise AIModelNotFoundError() from None


def _require_key() -> None:
    try:
        crypto.require_key()
    except crypto.CryptoConfigurationError:
        raise EncryptionNotConfiguredError() from None


def _clean_text(value: str | None, field_label: str, max_length: int) -> str:
    cleaned = value.strip() if isinstance(value, str) else ""
    if not cleaned:
        raise InvalidAIModelInputError(f"{field_label} must not be blank.")
    if len(cleaned) > max_length:
        raise InvalidAIModelInputError(f"{field_label} must not exceed {max_length} characters.")
    return cleaned


def _clean_api_key(value: str | None) -> str:
    return _clean_text(value, "API key", MAX_API_KEY_LENGTH)


def _clean_base_url(value: str | None) -> str | None:
    try:
        return urls.validate_base_url(value)
    except urls.UnsafeBaseURLError as exc:
        raise InvalidAIModelInputError(exc.message) from None


def _encrypt(api_key: str) -> str:
    return crypto.encrypt_secrets({"api_key": api_key}, {"api_key"})["api_key"]


def _to_response(model: AIModel) -> AIModelResponse:
    """Build the API item. The key is the mask: nothing is decrypted."""
    return AIModelResponse(
        id=model.id,
        display_name=model.display_name,
        model_name=model.model_name,
        base_url=model.base_url,
        api_key=crypto.MASK,
        is_preferred=model.is_preferred,
        created_at=model.created_at,
    )


def _name_taken(db: Session, scope: uuid.UUID | None, name: str, *, exclude: uuid.UUID | None) -> bool:
    stmt = select(AIModel.id).where(
        _scope_clause(scope), func.lower(AIModel.display_name) == name.lower()
    )
    if exclude is not None:
        stmt = stmt.where(AIModel.id != exclude)
    return db.scalar(stmt.limit(1)) is not None


# --------------------------------------------------------------------------- list


def list_models(
    db: Session, scope: uuid.UUID | None, params: PaginationParams
) -> tuple[list[AIModelResponse], PageInfo]:
    """One page of the models of the scope, oldest first, in one query."""
    limit, offset = get_window(params)
    rows = db.scalars(
        select(AIModel)
        .where(_scope_clause(scope))
        .order_by(AIModel.created_at, AIModel.id)
        .limit(limit)
        .offset(offset)
    ).all()
    items, page = build_page([_to_response(model) for model in rows], params)
    return items, page


# --------------------------------------------------------------------------- create


def create_model(
    db: Session, scope: uuid.UUID | None, user_id: uuid.UUID, payload: AIModelCreateRequest
) -> AIModelResponse:
    """Create a model in the scope. The first model of a scope becomes its preferred one."""
    _require_key()
    display_name = _clean_text(payload.display_name, "Display name", MAX_DISPLAY_NAME_LENGTH)
    model_name = _clean_text(payload.model_name, "Model name", MAX_MODEL_NAME_LENGTH)
    api_key = _clean_api_key(payload.api_key)
    base_url = _clean_base_url(payload.base_url)
    encrypted = _encrypt(api_key)
    with _write(db):
        _lock_scope(db, scope)
        # One statement: how many models, how many preferred, and whether the name is taken.
        total, preferred, same_name = db.execute(
            select(
                func.count(AIModel.id),
                func.count(AIModel.id).filter(AIModel.is_preferred),
                func.count(AIModel.id).filter(func.lower(AIModel.display_name) == display_name.lower()),
            ).where(_scope_clause(scope))
        ).one()
        if total >= MAX_MODELS_PER_SCOPE:
            raise AIModelLimitError()
        if same_name:
            raise DuplicateAIModelNameError()
        model = AIModel(
            institution_id=scope,
            display_name=display_name,
            model_name=model_name,
            api_key=encrypted,
            base_url=base_url,
            is_preferred=preferred == 0,
            created_by=user_id,
        )
        db.add(model)
        try:
            db.flush()
        except IntegrityError:
            raise DuplicateAIModelNameError() from None
        db.refresh(model)
        response = _to_response(model)
    return response


# --------------------------------------------------------------------------- update


def update_model(
    db: Session, scope: uuid.UUID | None, model_id: Any, payload: AIModelUpdateRequest
) -> AIModelResponse:
    """Apply the fields present in the payload. A blank or masked key keeps the stored key."""
    mid = _parse_id(model_id)
    fields = payload.model_fields_set
    changes: dict[str, Any] = {}
    if "display_name" in fields:
        changes["display_name"] = _clean_text(payload.display_name, "Display name", MAX_DISPLAY_NAME_LENGTH)
    if "model_name" in fields:
        changes["model_name"] = _clean_text(payload.model_name, "Model name", MAX_MODEL_NAME_LENGTH)
    if "base_url" in fields:
        changes["base_url"] = _clean_base_url(payload.base_url)
    new_key = (payload.api_key or "").strip() if "api_key" in fields else ""
    if new_key and new_key != crypto.MASK:
        _require_key()
        changes["api_key"] = _encrypt(_clean_api_key(new_key))
    with _write(db):
        model = db.scalars(
            select(AIModel).where(AIModel.id == mid, _scope_clause(scope)).with_for_update()
        ).first()
        if model is None:
            raise AIModelNotFoundError()
        new_name = changes.get("display_name")
        if new_name is not None and _name_taken(db, scope, new_name, exclude=model.id):
            raise DuplicateAIModelNameError()
        for name, value in changes.items():
            setattr(model, name, value)
        try:
            db.flush()
        except IntegrityError:
            raise DuplicateAIModelNameError() from None
        db.refresh(model)
        response = _to_response(model)
    return response


# --------------------------------------------------------------------------- select


def select_model(db: Session, scope: uuid.UUID | None, model_id: Any) -> None:
    """Make a model the only preferred one of its scope."""
    mid = _parse_id(model_id)
    with _write(db):
        _lock_scope(db, scope)
        found = db.scalar(select(AIModel.id).where(AIModel.id == mid, _scope_clause(scope)))
        if found is None:
            raise AIModelNotFoundError()
        # The old preference is cleared first, so the partial unique index is never violated.
        db.execute(
            update(AIModel)
            .where(_scope_clause(scope), AIModel.is_preferred, AIModel.id != mid)
            .values(is_preferred=False)
        )
        db.execute(
            update(AIModel)
            .where(AIModel.id == mid, AIModel.is_preferred.is_(False))
            .values(is_preferred=True)
        )


# --------------------------------------------------------------------------- delete


def delete_model(db: Session, scope: uuid.UUID | None, model_id: Any) -> None:
    """Delete a model of the scope. The scope is part of the DELETE, so no other scope matches."""
    mid = _parse_id(model_id)
    with _write(db):
        _lock_scope(db, scope)
        result = db.execute(delete(AIModel).where(AIModel.id == mid, _scope_clause(scope)))
        if result.rowcount == 0:
            raise AIModelNotFoundError()


# --------------------------------------------------------------------------- runtime


@dataclass(frozen=True)
class ResolvedModel:
    """What the LLM client needs. The key is plaintext, so it stays out of `repr`."""

    model_name: str
    api_key: str = field(repr=False)
    base_url: str | None


def get_ai_provider(db: Session, institution_id: uuid.UUID) -> ResolvedModel:
    """The preferred model of the institution, else the preferred platform model.

    One query reads both candidates, the institution's first. Only the chosen key is decrypted.
    """
    row = db.execute(
        select(AIModel.model_name, AIModel.api_key, AIModel.base_url)
        .where(
            AIModel.is_preferred,
            or_(AIModel.institution_id == institution_id, AIModel.institution_id.is_(None)),
        )
        .order_by(AIModel.institution_id.is_(None))
        .limit(1)
    ).first()
    if row is None:
        raise NoAIModelError()
    try:
        plain = crypto.decrypt_secrets({"api_key": row.api_key}, {"api_key"})["api_key"]
    except (crypto.CryptoConfigurationError, crypto.CryptoDecryptionError):
        raise AIModelUnavailableError() from None
    return ResolvedModel(model_name=row.model_name, api_key=plain, base_url=row.base_url)
