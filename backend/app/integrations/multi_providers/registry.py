"""Registry that resolves a provider adapter from a provider type.

Adapters are stateless singletons. The Virtual adapter is registered so the webhook
route and the Test Kit can resolve it, but it is not a real provider type: it has no
database row and is not listed in ``REAL_TYPES`` or by ``all_adapters``.
"""

from app.integrations.multi_providers.base import ProviderAdapter, ProviderError
from app.integrations.multi_providers.infobip import InfobipAdapter
from app.integrations.multi_providers.telnyx import TelnyxAdapter
from app.integrations.multi_providers.twilio import TwilioAdapter
from app.integrations.multi_providers.virtual import VirtualAdapter
from app.integrations.multi_providers.vonage import VonageAdapter
from app.modules.providers.enums import ProviderType

VIRTUAL_TYPE = "virtual"

# Provider types stored in the database, in the order shown by the types endpoint.
REAL_TYPES: tuple[str, ...] = ("twilio", "vonage", "infobip", "telnyx")

_ADAPTERS: dict[str, ProviderAdapter] = {
    adapter.type_name: adapter
    for adapter in (
        VirtualAdapter(),
        TwilioAdapter(),
        VonageAdapter(),
        InfobipAdapter(),
        TelnyxAdapter(),
    )
}


class UnsupportedProviderTypeError(ProviderError):
    """The provider type is not registered."""

    def __init__(self, message: str = "Unsupported provider type.") -> None:
        super().__init__(message)


def _check_consistency() -> None:
    """Fail at import time when the registry and ``ProviderType`` disagree."""
    enum_values = tuple(member.value for member in ProviderType)
    if set(enum_values) != set(REAL_TYPES) or len(enum_values) != len(REAL_TYPES):
        raise RuntimeError(
            f"ProviderType {enum_values} does not match the registry real types {REAL_TYPES}."
        )
    if set(_ADAPTERS) != {VIRTUAL_TYPE, *REAL_TYPES}:
        raise RuntimeError(f"Registered adapters {sorted(_ADAPTERS)} do not match the known types.")
    for type_name, adapter in _ADAPTERS.items():
        if adapter.type_name != type_name:
            raise RuntimeError(
                f"Adapter registered as {type_name!r} reports {adapter.type_name!r}."
            )


_check_consistency()


def get_adapter(type_name: str) -> ProviderAdapter:
    """Return the adapter for ``type_name`` (``virtual`` or a real type).

    Raises ``UnsupportedProviderTypeError`` for any other value, including non-text.
    """
    adapter = _ADAPTERS.get(type_name) if isinstance(type_name, str) else None
    if adapter is None:
        raise UnsupportedProviderTypeError()
    return adapter


def all_adapters() -> tuple[ProviderAdapter, ...]:
    """Return the real adapters in ``REAL_TYPES`` order, with their credential descriptors.

    Used by the types endpoint. The Virtual adapter is not included.
    """
    return tuple(_ADAPTERS[type_name] for type_name in REAL_TYPES)
