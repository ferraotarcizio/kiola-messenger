"""Business logic for the providers module (management of an institution's SMS providers).

Every function receives the caller's ``institution_id`` (taken from the JWT, never from the
request) and filters by it, so an admin only touches the providers of their own institution.
Write functions commit on success and roll back before raising, like ``messaging.service``.

Secrets are never decrypted here: they are encrypted on the way in (``crypto.encrypt_secrets``),
masked on the way out (``crypto.mask_secrets``) and never logged. Which fields are secret comes
from the adapter descriptors. The runtime and the webhook handler are the only decrypting code.

This module imports no messaging service code, so there is no import cycle with
``messaging.service``.
"""

import uuid
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import crypto
from app.core.pagination import PageInfo, PaginationParams, build_page, get_window
from app.integrations.multi_providers import registry
from app.integrations.multi_providers.base import InvalidCredentialsError, ProviderAdapter
from app.modules.institutions.models import Institution
from app.modules.providers.enums import ProviderType
from app.modules.providers.models import Provider
from app.modules.providers.schemas import (
    VIRTUAL_PROVIDER_ID,
    VIRTUAL_PROVIDER_NAME,
    ProviderCreateRequest,
    ProviderResponse,
    ProviderTypeResponse,
    ProviderUpdateRequest,
)
from app.modules.providers.urls import webhook_urls

MAX_NAME_LENGTH = 100  # size of providers.name

# --------------------------------------------------------------------------- errors


class ProviderServiceError(Exception):
    """Base class of expected business errors. ``message`` is returned in the envelope."""

    message = "Provider error."

    def __init__(self, message: str | None = None) -> None:
        if message is not None:
            self.message = message
        super().__init__(self.message)


class ProviderNotFoundError(ProviderServiceError):
    message = "Provider not found!"


class DuplicateProviderNameError(ProviderServiceError):
    message = "A provider with this name already exists."


class InvalidProviderInputError(ProviderServiceError):
    """Invalid name or credentials. The message names the field."""

    message = "Invalid input."


class UnsupportedProviderTypeError(ProviderServiceError):
    message = "Unsupported provider type."


class VirtualProviderReadOnlyError(ProviderServiceError):
    message = "The Virtual provider cannot be changed."


class PreferredProviderError(ProviderServiceError):
    message = "The preferred provider cannot be removed. Select another first."


class EncryptionNotConfiguredError(ProviderServiceError):
    message = "PROVIDER_ENCRYPTION_KEY is not configured."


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


def _require_key() -> None:
    """Refuse to continue when the encryption key is missing or invalid (Requirement 5.5)."""
    try:
        crypto.require_key()
    except crypto.CryptoConfigurationError:
        raise EncryptionNotConfiguredError() from None


def _adapter_for(type_name: str) -> ProviderAdapter:
    """Return the real adapter for a type name. ``virtual`` and unknown values are unsupported."""
    if not isinstance(type_name, str):
        raise UnsupportedProviderTypeError()
    cleaned = type_name.strip().lower()
    if cleaned not in registry.REAL_TYPES:
        raise UnsupportedProviderTypeError()
    try:
        return registry.get_adapter(cleaned)
    except registry.UnsupportedProviderTypeError:
        # Wrap the registry error so the router only has to handle ProviderServiceError.
        raise UnsupportedProviderTypeError() from None


def _secret_names(adapter: ProviderAdapter) -> set[str]:
    """Names of the credential fields that are stored encrypted."""
    return {f.name for f in adapter.credential_fields if f.secret}


def _clean_name(value: str | None) -> str:
    """Trim the provider name and check it is not blank or too long."""
    cleaned = value.strip() if isinstance(value, str) else ""
    if not cleaned:
        raise InvalidProviderInputError("Provider name must not be blank.")
    if len(cleaned) > MAX_NAME_LENGTH:
        raise InvalidProviderInputError(
            f"Provider name must not exceed {MAX_NAME_LENGTH} characters."
        )
    return cleaned


def _validate(adapter: ProviderAdapter, credentials: Mapping[str, str]) -> dict[str, str]:
    """Run the adapter validation, mapping its error to the service error."""
    try:
        return adapter.validate_credentials(credentials)
    except InvalidCredentialsError as exc:
        raise InvalidProviderInputError(str(exc)) from None


def _name_taken(
    db: Session, institution_id: uuid.UUID, name: str, *, exclude_id: uuid.UUID | None = None
) -> bool:
    """True when another provider of the institution has this name, ignoring case."""
    stmt = select(Provider.id).where(
        Provider.institution_id == institution_id,
        func.lower(Provider.name) == func.lower(name),
    )
    if exclude_id is not None:
        stmt = stmt.where(Provider.id != exclude_id)
    return db.scalar(stmt.limit(1)) is not None


def _parse_provider_id(value: Any) -> uuid.UUID:
    """Parse a provider id. A malformed value is "not found", like an unknown id."""
    if isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(str(value))
    except ValueError:
        raise ProviderNotFoundError() from None


def _is_virtual(value: Any) -> bool:
    return isinstance(value, str) and value == VIRTUAL_PROVIDER_ID


def _lock_institution(db: Session, institution_id: uuid.UUID) -> uuid.UUID | None:
    """Lock the institution row and return its preferred provider id (None means Virtual).

    Select and delete both take this lock before touching the provider, so they cannot
    deadlock and a provider cannot be deleted while it is being selected (Requirement 6.6).
    """
    row = db.execute(
        select(Institution.preferred_provider_id)
        .where(Institution.id == institution_id)
        .with_for_update()
    ).one_or_none()
    if row is None:
        raise ProviderNotFoundError()
    return row[0]


def _to_response(provider: Provider, preferred_id: uuid.UUID | None) -> ProviderResponse:
    """Build the API item from a stored provider. Secrets are masked, nothing is decrypted."""
    type_name = provider.type.value if isinstance(provider.type, ProviderType) else provider.type
    adapter = registry.get_adapter(type_name)
    stored = provider.credentials or {}
    masked = crypto.mask_secrets(stored, _secret_names(adapter))
    # Every descriptor appears, so the form can show fields that have no stored value yet.
    credentials = {f.name: masked.get(f.name, "") for f in adapter.credential_fields}
    return ProviderResponse(
        id=str(provider.id),
        type=adapter.type_name,
        name=provider.name,
        is_virtual=False,
        is_preferred=preferred_id is not None and preferred_id == provider.id,
        credentials=credentials,
        webhook_urls=webhook_urls(provider.type, provider.id),
        created_at=provider.created_at,
    )


def _virtual_item(is_preferred: bool) -> ProviderResponse:
    """The synthetic, read-only Virtual entry (no database row, no credentials)."""
    return ProviderResponse(
        id=VIRTUAL_PROVIDER_ID,
        type=registry.VIRTUAL_TYPE,
        name=VIRTUAL_PROVIDER_NAME,
        is_virtual=True,
        is_preferred=is_preferred,
        credentials={},
        webhook_urls=None,
        created_at=None,
    )


# --------------------------------------------------------------------------- types


def provider_types() -> list[ProviderTypeResponse]:
    """Describe the four real provider types and their credential fields."""
    return [ProviderTypeResponse.from_adapter(adapter) for adapter in registry.all_adapters()]


# --------------------------------------------------------------------------- list


def list_providers(
    db: Session, institution_id: uuid.UUID, params: PaginationParams
) -> tuple[list[ProviderResponse], PageInfo]:
    """One page of the institution's providers, in one query, whatever the page size.

    The Virtual entry is the first element of the sequence ``[virtual, p0, p1, ...]``, where
    the providers are ordered by ``(created_at, id)``. Page 1 therefore reads one provider
    fewer, and later pages start one provider earlier. The institution's preferred provider
    comes with each row through a join. When page 1 has no provider row, the institution has
    no provider at all, so Virtual is the preference.
    """
    page_size = params.page_size
    _, offset = get_window(params)
    first_page = params.page == 1

    stmt = (
        select(Provider, Institution.preferred_provider_id)
        .join(Institution, Institution.id == Provider.institution_id)
        .where(Provider.institution_id == institution_id)
        .order_by(Provider.created_at, Provider.id)
        .limit(page_size + 1 - (1 if first_page else 0))
        .offset(max(offset - 1, 0))
    )
    rows = db.execute(stmt).all()

    items: list[ProviderResponse] = []
    if first_page:
        preferred_id = rows[0][1] if rows else None
        items.append(_virtual_item(is_preferred=preferred_id is None))
    items.extend(_to_response(provider, preferred_id) for provider, preferred_id in rows)
    return build_page(items, params)


# --------------------------------------------------------------------------- create


def create_provider(
    db: Session,
    institution_id: uuid.UUID,
    user_id: uuid.UUID,
    payload: ProviderCreateRequest,
) -> ProviderResponse:
    """Create a provider of the institution. It is never preferred automatically."""
    adapter = _adapter_for(payload.type)
    _require_key()
    name = _clean_name(payload.name)
    cleaned = _validate(adapter, payload.credentials or {})
    stored = crypto.encrypt_secrets(cleaned, _secret_names(adapter))

    with _write(db):
        if _name_taken(db, institution_id, name):
            raise DuplicateProviderNameError()
        provider = Provider(
            institution_id=institution_id,
            type=ProviderType(adapter.type_name),
            name=name,
            credentials=stored,
            created_by=user_id,
            # Set here so the response needs no refresh query after the insert.
            created_at=datetime.now(UTC),
        )
        db.add(provider)
        try:
            db.flush()
        except IntegrityError:
            # A concurrent insert with the same name won the race on the unique index.
            raise DuplicateProviderNameError() from None
        response = _to_response(provider, None)
    return response


# --------------------------------------------------------------------------- update


def update_provider(
    db: Session,
    institution_id: uuid.UUID,
    provider_id: str | uuid.UUID,
    changes: ProviderUpdateRequest,
) -> ProviderResponse:
    """Update the name and credentials of a provider. The type never changes.

    Only the fields present in the payload are applied. A secret that is blank or equal to
    the mask keeps its stored token. A non-secret credential is replaced (blank clears it).
    Credentials that the payload does not mention keep their stored value.
    """
    if _is_virtual(provider_id):
        raise VirtualProviderReadOnlyError()
    pid = _parse_provider_id(provider_id)
    _require_key()

    fields_set = changes.model_fields_set
    new_name = changes.name if "name" in fields_set and changes.name is not None else None
    new_credentials = (
        changes.credentials if "credentials" in fields_set and changes.credentials else None
    )

    with _write(db):
        row = db.execute(
            select(Provider, Institution.preferred_provider_id)
            .join(Institution, Institution.id == Provider.institution_id)
            .where(Provider.id == pid, Provider.institution_id == institution_id)
            .with_for_update(of=Provider)
        ).one_or_none()
        if row is None:
            raise ProviderNotFoundError()
        provider, preferred_id = row

        if new_name is not None:
            name = _clean_name(new_name)
            if _name_taken(db, institution_id, name, exclude_id=provider.id):
                raise DuplicateProviderNameError()
            provider.name = name

        if new_credentials is not None:
            adapter = registry.get_adapter(provider.type.value)
            secrets = _secret_names(adapter)
            stored: dict[str, Any] = dict(provider.credentials or {})

            # Merge for validation. Stored secrets are checked by presence only, so a mask
            # stands in for them and nothing is decrypted.
            merged: dict[str, str] = {
                name: (crypto.MASK if name in secrets else value)
                for name, value in stored.items()
                if value
            }
            replaced_secrets: set[str] = set()
            for name, value in new_credentials.items():
                text = value.strip() if isinstance(value, str) else value
                if name in secrets and (text in ("", crypto.MASK)):
                    continue  # blank or masked: keep the stored token
                merged[name] = value
                if name in secrets:
                    replaced_secrets.add(name)

            cleaned = _validate(adapter, merged)

            # Untouched secrets keep their stored Fernet token. Replaced secrets are encrypted.
            # Reassigning the dict (not mutating it) lets SQLAlchemy see the JSONB change.
            kept = {name: stored[name] for name in cleaned if name in secrets - replaced_secrets}
            replaced = crypto.encrypt_secrets(
                {name: cleaned[name] for name in replaced_secrets if name in cleaned}, secrets
            )
            provider.credentials = {
                name: kept.get(name) or replaced.get(name) or value
                for name, value in cleaned.items()
            }

        try:
            db.flush()
        except IntegrityError:
            raise DuplicateProviderNameError() from None
        response = _to_response(provider, preferred_id)
    return response


# --------------------------------------------------------------------------- select


def select_provider(db: Session, institution_id: uuid.UUID, provider_id: str | uuid.UUID) -> None:
    """Make a provider the preferred one, replacing the previous. Virtual sets NULL."""
    with _write(db):
        current = _lock_institution(db, institution_id)
        if _is_virtual(provider_id):
            target: uuid.UUID | None = None
        else:
            pid = _parse_provider_id(provider_id)
            found = db.scalar(
                select(Provider.id).where(
                    Provider.id == pid, Provider.institution_id == institution_id
                )
            )
            if found is None:
                raise ProviderNotFoundError()
            target = found
        if target != current:
            db.execute(
                update(Institution)
                .where(Institution.id == institution_id)
                .values(preferred_provider_id=target)
            )


# --------------------------------------------------------------------------- delete


def delete_provider(db: Session, institution_id: uuid.UUID, provider_id: str | uuid.UUID) -> None:
    """Hard delete a provider that is not preferred. The Virtual provider cannot be removed.

    The institution row is locked between reading the preference and deleting, so a
    concurrent select cannot make the provider preferred in between (Requirement 6.6).
    """
    if _is_virtual(provider_id):
        raise VirtualProviderReadOnlyError("The Virtual provider cannot be removed.")
    pid = _parse_provider_id(provider_id)

    with _write(db):
        preferred_id = _lock_institution(db, institution_id)
        found = db.scalar(
            select(Provider.id).where(Provider.id == pid, Provider.institution_id == institution_id)
        )
        if found is None:
            raise ProviderNotFoundError()
        if preferred_id == found:
            raise PreferredProviderError()
        db.execute(
            delete(Provider).where(Provider.id == pid, Provider.institution_id == institution_id)
        )
