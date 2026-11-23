"""Provider-neutral SMS adapter contract.

Every provider (Virtual, Twilio, Vonage, Infobip, Telnyx) implements
``ProviderAdapter``. The messaging service only talks to the neutral data classes
defined here, so provider differences stay inside the adapters.
"""

import json
import re
import unicodedata
from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, ClassVar

import httpx

from app.modules.messaging.enums import DeliveryStatus

# Longest credential value and longest stored error (size of ``messages.error``).
MAX_CREDENTIAL_LENGTH = 255
MAX_ERROR_LENGTH = 255
# Credential values shorter than this are not masked in error texts.
MIN_MASKED_LENGTH = 4

_WHITESPACE_RE = re.compile(r"\s+")
_DIGITS_RE = re.compile(r"\d+")


# --------------------------------------------------------------------------- errors


class ProviderError(Exception):
    """Base class of every adapter error."""


class ProviderSendError(ProviderError):
    """A send failed. The message is sanitised and safe to store and show."""


class InvalidCredentialsError(ProviderError):
    """Credentials are incomplete or malformed. The message names the field."""


class InvalidWebhookPayloadError(ProviderError):
    """A webhook body cannot be converted to the neutral payload."""


class ProviderConfigurationError(RuntimeError):
    """A server-side setting is missing, for example SMS_WEBHOOK_SIGNING_SECRET."""


# ------------------------------------------------------------------- data classes


@dataclass(frozen=True)
class CredentialField:
    """Descriptor of one credential field, used to build and validate the form."""

    name: str
    label: str
    secret: bool = False
    required: bool = True
    help: str = ""


@dataclass(frozen=True)
class OutboundMessage:
    """Neutral outbound message."""

    to: str  # E.164 with "+"
    body: str
    # Virtual: group.sender_address. Real providers: None (their own sender is used).
    from_: str | None
    # Absolute status webhook URL, None when PUBLIC_BASE_URL is unset.
    status_url: str | None


@dataclass(frozen=True)
class ProviderRequest:
    """HTTP request an adapter wants to send, built by ``convert_payload``."""

    method: str
    url: str
    headers: Mapping[str, str] = field(default_factory=dict)
    # Form-encoded body (Twilio, Vonage). Mutually exclusive with ``json``.
    data: Mapping[str, str] | None = None
    # JSON body (Infobip, Telnyx).
    json: Any = None
    # HTTP basic auth as (username, password).
    auth: tuple[str, str] | None = None


@dataclass(frozen=True)
class SendResult:
    """Outcome of an accepted send."""

    message_id: str
    # True only for Virtual, whose final state is known at once. Otherwise SENT.
    delivered: bool


@dataclass(frozen=True)
class InboundMessage:
    """Neutral inbound message (a citizen reply)."""

    from_phone: str
    to_address: str
    body: str
    provider_message_id: str


@dataclass(frozen=True)
class StatusUpdate:
    """Neutral delivery report."""

    provider_message_id: str
    status: DeliveryStatus
    error: str | None


@dataclass(frozen=True)
class WebhookRequest:
    """Provider-neutral view of an incoming webhook request."""

    # Public URL as the provider saw it (PUBLIC_BASE_URL + path + query).
    url: str
    # Header names are lower-cased by the route.
    headers: Mapping[str, str]
    query: Mapping[str, str]
    # Exact raw body bytes, needed for signature checks.
    body: bytes


@dataclass(frozen=True)
class WebhookReply:
    """Response the webhook route sends back to the provider."""

    status_code: int
    body: str
    media_type: str


# ------------------------------------------------------------------------ helpers


def sanitise_error(text: str, credentials: Mapping[str, str]) -> str:
    """Return ``text`` safe to store or show.

    Every credential value of four or more characters is replaced with ``***``,
    whitespace is collapsed and the result is cut to 255 characters.
    """
    cleaned = text
    values = {v for v in credentials.values() if isinstance(v, str) and len(v) >= MIN_MASKED_LENGTH}
    # Longest first, so a value that contains another value is masked as a whole.
    for value in sorted(values, key=len, reverse=True):
        cleaned = cleaned.replace(value, "***")
    cleaned = _WHITESPACE_RE.sub(" ", cleaned).strip()
    return cleaned[:MAX_ERROR_LENGTH]


def to_e164(raw: str) -> str:
    """Normalise a phone number to E.164 with a leading ``+``.

    Removes whitespace and adds ``+`` to digit-only values (Vonage and Infobip send
    numbers without it). Idempotent.
    """
    number = _WHITESPACE_RE.sub("", raw or "")
    if _DIGITS_RE.fullmatch(number):
        return "+" + number
    return number


def _safe_name(value: object) -> str:
    """Make an untrusted credential key printable and short for an error message."""
    text = "".join(ch for ch in str(value) if ch.isprintable())
    return text[:50]


# ---------------------------------------------------------------------- the contract


class ProviderAdapter(ABC):
    """Contract every provider adapter implements.

    Adapters are stateless singletons. The HTTP client is injected into ``send`` so
    tests can use ``httpx.MockTransport``.
    """

    type_name: ClassVar[str]
    label: ClassVar[str]
    credential_fields: ClassVar[tuple[CredentialField, ...]]
    # Groups of field names, of which at least one must be filled per group.
    required_any: ClassVar[tuple[tuple[str, ...], ...]] = ()
    # True when the webhook URLs carry ``?token=`` (Infobip, Vonage).
    webhook_token_required: ClassVar[bool] = False

    # ---- credentials

    def validate_credentials(self, credentials: Mapping[str, str]) -> dict[str, str]:
        """Validate and normalise credentials.

        Strips values, rejects unknown keys, enforces ``required`` and every
        ``required_any`` group, a length of at most 255 and no control characters.
        Blank values are dropped from the result. Raises ``InvalidCredentialsError``
        with a message that names the field.
        """
        fields = {f.name: f for f in self.credential_fields}

        for key in credentials:
            if key not in fields:
                raise InvalidCredentialsError(f"Unknown credential field: {_safe_name(key)}.")

        cleaned: dict[str, str] = {}
        for name, descriptor in fields.items():
            raw = credentials.get(name)
            if raw is None:
                continue
            if not isinstance(raw, str):
                raise InvalidCredentialsError(f"{descriptor.label} must be text.")
            value = raw.strip()
            if not value:
                continue
            if len(value) > MAX_CREDENTIAL_LENGTH:
                raise InvalidCredentialsError(
                    f"{descriptor.label} must have at most {MAX_CREDENTIAL_LENGTH} characters."
                )
            if any(unicodedata.category(ch) == "Cc" for ch in value):
                raise InvalidCredentialsError(f"{descriptor.label} contains invalid characters.")
            cleaned[name] = value

        for name, descriptor in fields.items():
            if descriptor.required and name not in cleaned:
                raise InvalidCredentialsError(f"{descriptor.label} is required.")

        for group in self.required_any:
            if not any(name in cleaned for name in group):
                labels = " or ".join(fields[name].label for name in group)
                raise InvalidCredentialsError(f"Fill in at least one of: {labels}.")

        return cleaned

    # ---- sending

    @abstractmethod
    def convert_payload(
        self, message: OutboundMessage, credentials: Mapping[str, str]
    ) -> ProviderRequest:
        """Convert the neutral outbound message to the provider HTTP request."""

    @abstractmethod
    def parse_send_response(
        self, response: httpx.Response, credentials: Mapping[str, str]
    ) -> SendResult:
        """Read the provider response. Raise ``ProviderSendError`` when it rejected the send.

        The error text must come only from the provider's own error fields, never
        from request data.
        """

    def send(
        self,
        message: OutboundMessage,
        credentials: Mapping[str, str],
        client: httpx.Client,
    ) -> SendResult:
        """Send one SMS through the provider.

        Every ``ProviderSendError`` raised here has a sanitised message that
        contains no credential value. Original exceptions are not chained, because
        their text can carry the request URL or authentication data.
        """
        request = self.convert_payload(message, credentials)
        try:
            response = client.request(
                request.method,
                request.url,
                headers=dict(request.headers),
                data=dict(request.data) if request.data is not None else None,
                json=request.json,
                auth=request.auth,
            )
        except httpx.TimeoutException:
            raise ProviderSendError("The provider did not respond in time.") from None
        except httpx.HTTPError:
            raise ProviderSendError("The provider could not be reached.") from None

        try:
            return self.parse_send_response(response, credentials)
        except ProviderSendError as exc:
            raise ProviderSendError(sanitise_error(str(exc), credentials)) from None
        except (ValueError, LookupError, TypeError, AttributeError):
            # Includes JSON decode errors: the body is not what the provider documents.
            raise ProviderSendError("The provider returned an unexpected response.") from None

    # ---- webhooks

    @abstractmethod
    def verify_webhook(
        self,
        request: WebhookRequest,
        credentials: Mapping[str, str],
        *,
        expected_token: str,
    ) -> bool:
        """Return True when the request is authentic. Never raises on bad input."""

    @abstractmethod
    def convert_webhook(self, request: WebhookRequest) -> list[InboundMessage]:
        """Convert an inbound webhook. Return ``[]`` for an event it does not handle.

        Raises ``InvalidWebhookPayloadError`` for a malformed payload.
        """

    @abstractmethod
    def convert_status(self, request: WebhookRequest) -> list[StatusUpdate]:
        """Convert a status webhook. Return ``[]`` for an event it does not handle.

        Raises ``InvalidWebhookPayloadError`` for a malformed payload.
        """

    def reply(self, success: bool, message: str, local: str = "sms_inbound") -> WebhookReply:
        """Build the HTTP 200 answer for an accepted webhook.

        Default: the JSON envelope ``{success, message, local}``. Twilio overrides
        this and always returns an empty TwiML document.
        """
        body = json.dumps({"success": success, "message": message, "local": local})
        return WebhookReply(status_code=200, body=body, media_type="application/json")
