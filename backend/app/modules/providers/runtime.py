"""Runtime resolution of an institution's provider for the Celery worker and the webhooks.

This is one of the only two places where provider secrets are decrypted (the other consumer is
the webhook handler, which calls ``resolve_stored``). List, create, update, select and delete
never decrypt anything.

Rules:
- An institution with no preferred provider (``preferred_provider_id IS NULL``) uses the Virtual
  provider, which has no database row and no credentials.
- Providers are always read scoped to their institution, so one institution can never resolve
  the provider of another.
- A ``ProviderRuntime`` is created once per task run. It caches the preference of each
  institution and the decrypted credentials, so a run reads each institution once and decrypts
  each provider once. ``preload_preferred`` resolves many institutions in one statement.
- When credentials are missing, cannot be decrypted or fail validation, the only error is
  ``ProviderCredentialsUnavailableError`` with a fixed message. The original exception is not
  chained, so no credential value reaches a log, a traceback or the ``error`` of a message.
"""

import json
import uuid
from collections.abc import Collection, Mapping
from dataclasses import dataclass, field
from typing import Any, NamedTuple

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.core import crypto
from app.integrations.multi_providers.base import (
    InvalidCredentialsError,
    ProviderAdapter,
    ProviderError,
)
from app.integrations.multi_providers.registry import VIRTUAL_TYPE, get_adapter
from app.modules.institutions.models import Institution
from app.modules.providers.enums import ProviderType
from app.modules.providers.models import Provider

# Fixed text shown to operators and stored on failed messages. It never contains a value.
CREDENTIALS_UNAVAILABLE_MESSAGE = "Provider credentials are unavailable."


class ProviderCredentialsUnavailableError(ProviderError):
    """The credentials of a provider are missing, cannot be decrypted or are invalid.

    The message is constant and safe to store or return. Callers map it to a FAILED message
    (worker) or to HTTP 403 (webhooks).
    """

    def __init__(self) -> None:
        super().__init__(CREDENTIALS_UNAVAILABLE_MESSAGE)


@dataclass(frozen=True)
class ResolvedProvider:
    """An adapter and the plaintext credentials to use with it.

    ``provider_id`` is None for the Virtual provider. The credentials are hidden from ``repr``
    so a log line that prints this object cannot leak them.
    """

    adapter: ProviderAdapter
    credentials: Mapping[str, str] = field(repr=False)
    provider_id: uuid.UUID | None = None

    @property
    def is_virtual(self) -> bool:
        return self.adapter.type_name == VIRTUAL_TYPE


class _Preference(NamedTuple):
    """Stored (still encrypted) preferred provider of one institution."""

    provider_id: uuid.UUID | None
    provider_type: ProviderType | str | None
    credentials: Mapping[str, Any] | None


_VIRTUAL_PREFERENCE = _Preference(None, None, None)


def _type_name(provider_type: ProviderType | str) -> str:
    """Return the registry name (``twilio``) for an enum member or a string."""
    if isinstance(provider_type, ProviderType):
        return provider_type.value
    return str(provider_type).lower()


def _secret_names(adapter: ProviderAdapter) -> set[str]:
    """Names of the credential fields that are stored encrypted, from the adapter descriptors."""
    return {descriptor.name for descriptor in adapter.credential_fields if descriptor.secret}


def _decrypt(adapter: ProviderAdapter, stored: Mapping[str, Any] | None) -> dict[str, str]:
    """Decrypt and validate the stored credentials of a real provider.

    Raises ``ProviderCredentialsUnavailableError`` for anything wrong, without chaining.
    """
    if not isinstance(stored, Mapping) or not stored:
        raise ProviderCredentialsUnavailableError
    try:
        plain = crypto.decrypt_secrets(stored, _secret_names(adapter))
        return adapter.validate_credentials(plain)
    except (
        crypto.CryptoConfigurationError,
        crypto.CryptoDecryptionError,
        InvalidCredentialsError,
        TypeError,
        ValueError,
        AttributeError,
    ):
        # No chaining: the original text could carry credential data.
        raise ProviderCredentialsUnavailableError from None


def load_provider(
    db: Session, institution_id: uuid.UUID, provider_id: uuid.UUID | str
) -> Provider | None:
    """Load one provider by id, scoped to the institution. None when it does not exist.

    A malformed id and a provider of another institution both return None.
    """
    if not isinstance(provider_id, uuid.UUID):
        try:
            provider_id = uuid.UUID(str(provider_id))
        except (ValueError, AttributeError, TypeError):
            return None
    return db.execute(
        select(Provider).where(
            Provider.id == provider_id, Provider.institution_id == institution_id
        )
    ).scalar_one_or_none()


class ProviderRuntime:
    """Resolves adapters and decrypted credentials, once per institution and provider.

    Create one instance per task run. Not thread-safe, and not meant to outlive the run: a
    cached preference or credential is never refreshed.
    """

    def __init__(self) -> None:
        # institution_id -> stored preference. Filled in batches by ``preload_preferred``.
        self._preferences: dict[uuid.UUID, _Preference] = {}
        # (provider_id, type, stored credentials as JSON) -> decrypted credentials. A changed
        # stored credential gives a different key, so the cache never serves stale secrets.
        self._decrypted: dict[tuple[uuid.UUID, str, str], dict[str, str]] = {}

    # ---- core resolution

    def resolve(
        self,
        provider_id: uuid.UUID | None,
        provider_type: ProviderType | str | None,
        stored_credentials: Mapping[str, Any] | None,
    ) -> ResolvedProvider:
        """Return the adapter and plaintext credentials for already-loaded provider columns.

        ``provider_id is None`` means the Virtual provider. Decrypts at most once per distinct
        stored value. Raises ``ProviderCredentialsUnavailableError`` when the credentials are
        missing or invalid, and ``UnsupportedProviderTypeError`` for an unknown type.
        """
        if provider_id is None:
            return ResolvedProvider(get_adapter(VIRTUAL_TYPE), {}, None)

        adapter = get_adapter(_type_name(provider_type) if provider_type is not None else "")
        try:
            key = (provider_id, adapter.type_name, json.dumps(stored_credentials, sort_keys=True))
        except (TypeError, ValueError):
            raise ProviderCredentialsUnavailableError from None

        credentials = self._decrypted.get(key)
        if credentials is None:
            credentials = _decrypt(adapter, stored_credentials)
            self._decrypted[key] = credentials
        return ResolvedProvider(adapter, credentials, provider_id)

    def resolve_stored(self, provider: Provider) -> ResolvedProvider:
        """Resolve a loaded ``Provider`` row (used by the webhook handler)."""
        return self.resolve(provider.id, provider.type, provider.credentials)

    # ---- preferred provider of an institution

    def preload_preferred(self, db: Session, institution_ids: Collection[uuid.UUID]) -> None:
        """Read the preferred provider of every uncached institution in one statement.

        The provider is joined on both its id and its institution, so a preference that points
        to another institution's provider resolves to Virtual instead of leaking credentials.
        """
        missing = {i for i in institution_ids if i not in self._preferences}
        if not missing:
            return
        rows = db.execute(
            select(Institution.id, Provider.id, Provider.type, Provider.credentials)
            .select_from(Institution)
            .outerjoin(
                Provider,
                and_(
                    Provider.id == Institution.preferred_provider_id,
                    Provider.institution_id == Institution.id,
                ),
            )
            .where(Institution.id.in_(missing))
        ).all()
        for institution_id, provider_id, provider_type, credentials in rows:
            self._preferences[institution_id] = (
                _Preference(provider_id, provider_type, credentials)
                if provider_id is not None
                else _VIRTUAL_PREFERENCE
            )
        # An institution that does not exist has no preference: Virtual, and not queried again.
        for institution_id in missing - self._preferences.keys():
            self._preferences[institution_id] = _VIRTUAL_PREFERENCE

    def resolve_preferred(self, db: Session, institution_id: uuid.UUID) -> ResolvedProvider:
        """Resolve the preferred provider of an institution (Virtual when there is none)."""
        self.preload_preferred(db, (institution_id,))
        preference = self._preferences[institution_id]
        return self.resolve(
            preference.provider_id, preference.provider_type, preference.credentials
        )

    # ---- one provider by id

    def resolve_provider(
        self, db: Session, institution_id: uuid.UUID, provider_id: uuid.UUID | str
    ) -> ResolvedProvider | None:
        """Load a provider scoped to the institution and resolve it. None when not found."""
        provider = load_provider(db, institution_id, provider_id)
        return None if provider is None else self.resolve_stored(provider)
