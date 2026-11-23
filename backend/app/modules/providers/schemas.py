"""Pydantic schemas for the providers module.

The request models carry no Pydantic constraints on purpose: bad input (a blank name,
a missing credential, an unknown type) must come back as ``success: false`` in the
Envelope, not as a bare 422. The service and the adapters validate everything.

Secret credential values never appear in a response: they are masked by
``core.crypto.mask_secrets`` before a ``ProviderResponse`` is built.
"""

from datetime import datetime
from typing import TYPE_CHECKING

from pydantic import BaseModel

from app.modules.messaging.schemas import DataResponse, Envelope, ListResponse

if TYPE_CHECKING:
    from app.integrations.multi_providers.base import ProviderAdapter

# Identifier and display name of the implicit Virtual provider (no database row).
VIRTUAL_PROVIDER_ID = "virtual"
VIRTUAL_PROVIDER_NAME = "Virtual (teste)"


# --------------------------------------------------------------------------- requests


class ProviderCreateRequest(BaseModel):
    """Create a provider. ``credentials`` holds the fields of the chosen type."""

    # Defaults keep a body without these keys out of the bare 422: the service rejects "" with
    # a message in the envelope ("Unsupported provider type." and the name rule).
    type: str = ""
    name: str = ""
    credentials: dict[str, str] = {}


class ProviderUpdateRequest(BaseModel):
    """Only fields present in the payload are applied (``model_fields_set``).

    A secret credential that is blank or equal to the mask keeps its stored value.
    """

    name: str | None = None
    credentials: dict[str, str] | None = None


# --------------------------------------------------------------------------- responses


class CredentialFieldResponse(BaseModel):
    """Descriptor of one credential field, used to build the dynamic form."""

    name: str
    label: str
    secret: bool
    required: bool
    help: str


class ProviderTypeResponse(BaseModel):
    """One provider type with the credential fields its form needs."""

    type: str
    label: str
    fields: list[CredentialFieldResponse]
    # Groups of field names, of which at least one must be filled per group.
    required_any: list[list[str]]

    @classmethod
    def from_adapter(cls, adapter: "ProviderAdapter") -> "ProviderTypeResponse":
        """Build the descriptor from an adapter's class-level metadata."""
        return cls(
            type=adapter.type_name,
            label=adapter.label,
            fields=[
                CredentialFieldResponse(
                    name=f.name,
                    label=f.label,
                    secret=f.secret,
                    required=f.required,
                    help=f.help,
                )
                for f in adapter.credential_fields
            ],
            required_any=[list(group) for group in adapter.required_any],
        )


class WebhookUrls(BaseModel):
    """Absolute webhook URLs the admin pastes into the provider console."""

    inbound: str
    status: str


class ProviderResponse(BaseModel):
    """A provider as shown to an institution admin (secrets masked)."""

    id: str  # UUID, or "virtual" for the implicit Virtual provider
    type: str  # "virtual", "twilio", "vonage", "infobip" or "telnyx"
    name: str
    is_virtual: bool
    is_preferred: bool
    credentials: dict[str, str]  # secret fields masked, never plaintext
    # None for Virtual, or when PUBLIC_BASE_URL is unset.
    webhook_urls: WebhookUrls | None = None
    created_at: datetime | None = None  # None for Virtual


# Response aliases. The router sets the `local` value of each:
# provider_types, list_providers, provider_creation / provider_update,
# provider_selection and provider_removal.
ProviderTypeListResponse = ListResponse[ProviderTypeResponse]
ProviderListResponse = ListResponse[ProviderResponse]
ProviderDetailResponse = DataResponse[ProviderResponse]
ProviderSelectResponse = Envelope
ProviderDeleteResponse = Envelope
