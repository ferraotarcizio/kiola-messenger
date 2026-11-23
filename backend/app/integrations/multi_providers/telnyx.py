"""Telnyx adapter.

Plain ``httpx`` for sending and ``cryptography`` for the Ed25519 webhook signature.
No Telnyx SDK is used.

Telnyx posts every event type (``message.received``, ``message.sent``,
``message.finalized``) to one URL per message or messaging profile. Each route
therefore keeps only the events it handles and returns ``[]`` for the others.

Payload shapes follow the "Provider payload reference" of the multi-providers design.
Items the Telnyx documentation does not state are marked ``UNVERIFIED`` below.
"""

import base64
import binascii
import json
import re
import time
from collections.abc import Mapping
from typing import Any

import httpx
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import load_der_public_key

from app.integrations.multi_providers.base import (
    CredentialField,
    InboundMessage,
    InvalidCredentialsError,
    InvalidWebhookPayloadError,
    OutboundMessage,
    ProviderAdapter,
    ProviderRequest,
    ProviderSendError,
    SendResult,
    StatusUpdate,
    WebhookRequest,
    sanitise_error,
    to_e164,
)
from app.modules.messaging.enums import DeliveryStatus

SEND_URL = "https://api.telnyx.com/v2/messages"

SIGNATURE_HEADER = "telnyx-signature-ed25519"
TIMESTAMP_HEADER = "telnyx-timestamp"

# UNVERIFIED (design choice): the Telnyx documentation does not state a tolerance.
# 300 seconds on either side of the current time limits replay of a captured request.
TIMESTAMP_TOLERANCE_SECONDS = 300

PUBLIC_KEY_ERROR = "Public Key must be the base64 Ed25519 public key from the Telnyx portal."

EVENT_RECEIVED = "message.received"
EVENT_SENT = "message.sent"
EVENT_FINALIZED = "message.finalized"

# ``to[].status`` values of ``message.finalized`` (documented).
_DELIVERED = "delivered"
_FAILED_STATUSES = frozenset({"sending_failed", "delivery_failed"})
# ``delivery_unconfirmed`` and any other value are ignored: the final state is unknown.

_ED25519_RAW_LENGTH = 32
_TIMESTAMP_RE = re.compile(r"[0-9]{1,12}", re.ASCII)


def _load_public_key(value: str) -> Ed25519PublicKey:
    """Load the account public key.

    Accepts the raw 32 bytes in base64 (the format of the Telnyx portal) and, as a
    fallback (UNVERIFIED, design choice), a DER ``SubjectPublicKeyInfo`` in base64.
    Raises ``ValueError`` for anything else.
    """
    try:
        raw = base64.b64decode(value.strip(), validate=True)
    except (binascii.Error, ValueError):
        raise ValueError("The public key is not valid base64.") from None
    if len(raw) == _ED25519_RAW_LENGTH:
        return Ed25519PublicKey.from_public_bytes(raw)
    key = load_der_public_key(raw)
    if not isinstance(key, Ed25519PublicKey):
        raise ValueError("The public key is not an Ed25519 key.")
    return key


def _load_json(body: bytes) -> dict[str, Any]:
    """Decode a webhook body into a JSON object."""
    try:
        payload = json.loads(body)
    except (ValueError, UnicodeDecodeError):
        raise InvalidWebhookPayloadError("The webhook body is not valid JSON.") from None
    if not isinstance(payload, dict):
        raise InvalidWebhookPayloadError("The webhook body must be a JSON object.")
    return payload


def _text(value: object) -> str:
    """Return ``value`` as stripped text when it is a string, else ``""``."""
    return value.strip() if isinstance(value, str) else ""


def _event(body: bytes) -> tuple[str, dict[str, Any]]:
    """Return ``(event_type, payload)`` of a webhook body, checking its shape."""
    data = _load_json(body).get("data")
    if not isinstance(data, dict):
        raise InvalidWebhookPayloadError("The webhook body has no data object.")
    event_type = _text(data.get("event_type"))
    if not event_type:
        raise InvalidWebhookPayloadError("The webhook body has no event type.")
    payload = data.get("payload")
    if not isinstance(payload, dict):
        raise InvalidWebhookPayloadError("The webhook body has no payload object.")
    return event_type, payload


def _first_to(payload: dict[str, Any]) -> dict[str, Any]:
    """Return ``payload.to[0]``, or an empty dict when it is absent."""
    recipients = payload.get("to")
    if isinstance(recipients, list) and recipients and isinstance(recipients[0], dict):
        return recipients[0]
    return {}


def _error_text(payload: object, fallback: str) -> str:
    """Build an error text from Telnyx's own ``errors[]`` fields (``title`` and ``detail``)."""
    errors = payload.get("errors") if isinstance(payload, dict) else None
    if isinstance(errors, list) and errors and isinstance(errors[0], dict):
        title = _text(errors[0].get("title"))
        detail = _text(errors[0].get("detail"))
        if title and detail:
            return f"{title}: {detail}"
        if title or detail:
            return title or detail
    return fallback


class TelnyxAdapter(ProviderAdapter):
    """Telnyx Messaging API v2."""

    type_name = "telnyx"
    label = "Telnyx"
    credential_fields = (
        CredentialField("api_key", "API Key", secret=True),
        CredentialField(
            "from_number",
            "Sender number",
            required=False,
            help="A Telnyx number in E.164 format, for example +13125550001.",
        ),
        CredentialField(
            "messaging_profile_id",
            "Messaging profile ID",
            required=False,
            help="Used when no sender number is set. Fill in at least one of the two.",
        ),
        CredentialField(
            "public_key",
            "Public Key",
            help=(
                "The account public key (Keys & Credentials in the Telnyx portal), "
                "used to verify webhooks."
            ),
        ),
    )
    required_any = (("from_number", "messaging_profile_id"),)

    # ---- credentials

    def validate_credentials(self, credentials: Mapping[str, str]) -> dict[str, str]:
        cleaned = super().validate_credentials(credentials)
        try:
            _load_public_key(cleaned["public_key"])
        except ValueError:
            raise InvalidCredentialsError(PUBLIC_KEY_ERROR) from None
        return cleaned

    # ---- sending

    def convert_payload(
        self, message: OutboundMessage, credentials: Mapping[str, str]
    ) -> ProviderRequest:
        api_key = credentials.get("api_key", "")
        from_number = credentials.get("from_number", "")
        profile_id = credentials.get("messaging_profile_id", "")
        if not api_key or not (from_number or profile_id):
            raise ProviderSendError("The provider credentials are incomplete.")

        body: dict[str, Any] = {"to": to_e164(message.to), "text": message.body}
        if from_number:
            body["from"] = to_e164(from_number)
        else:
            # UNVERIFIED: the Telnyx documentation does not state that the profile id alone
            # (without ``from``) is accepted in the send body. Confirm at first real use.
            body["messaging_profile_id"] = profile_id
        if message.status_url:
            # Per-message webhook URL: it takes priority over the messaging profile URL.
            body["webhook_url"] = message.status_url

        return ProviderRequest(
            method="POST",
            url=SEND_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Accept": "application/json",
            },
            json=body,
        )

    def parse_send_response(
        self, response: httpx.Response, credentials: Mapping[str, str]
    ) -> SendResult:
        if not response.is_success:
            try:
                payload: object = response.json()
            except ValueError:
                payload = None
            raise ProviderSendError(
                _error_text(payload, f"Telnyx rejected the request (HTTP {response.status_code}).")
            )

        data = response.json()["data"]
        message_id = _text(data["id"])
        if not message_id:
            raise ProviderSendError("The provider returned an unexpected response.")
        # ``data.to[].status`` is ``queued``: delivery is confirmed later by the webhook.
        return SendResult(message_id=message_id, delivered=False)

    # ---- webhooks

    def verify_webhook(
        self,
        request: WebhookRequest,
        credentials: Mapping[str, str],
        *,
        expected_token: str,
    ) -> bool:
        """Verify the Ed25519 signature over ``{timestamp}|{raw_body}``.

        Any problem (missing header, bad key, stale timestamp, bad signature) means
        rejection. The method never raises.
        """
        try:
            signature_b64 = request.headers.get(SIGNATURE_HEADER, "").strip()
            timestamp = request.headers.get(TIMESTAMP_HEADER, "").strip()
            public_key_b64 = credentials.get("public_key", "")
            if not signature_b64 or not public_key_b64 or not _TIMESTAMP_RE.fullmatch(timestamp):
                return False
            if abs(time.time() - int(timestamp)) > TIMESTAMP_TOLERANCE_SECONDS:
                return False

            signature = base64.b64decode(signature_b64, validate=True)
            key = _load_public_key(public_key_b64)
            # Verified against the exact raw bytes, never a re-serialised JSON body.
            key.verify(signature, timestamp.encode("ascii") + b"|" + request.body)
        except Exception:  # noqa: BLE001 - every failure, including InvalidSignature, rejects
            return False
        return True

    def convert_webhook(self, request: WebhookRequest) -> list[InboundMessage]:
        event_type, payload = _event(request.body)
        if event_type != EVENT_RECEIVED:
            return []

        sender = payload.get("from")
        from_phone = _text(sender.get("phone_number")) if isinstance(sender, dict) else ""
        to_address = _text(_first_to(payload).get("phone_number"))
        body = _text(payload.get("text"))
        message_id = _text(payload.get("id"))
        if not message_id or not from_phone or not body:
            raise InvalidWebhookPayloadError("The inbound message is incomplete.")
        return [
            InboundMessage(
                from_phone=to_e164(from_phone),
                to_address=to_e164(to_address) if to_address else "",
                body=body,
                provider_message_id=message_id,
            )
        ]

    def convert_status(self, request: WebhookRequest) -> list[StatusUpdate]:
        event_type, payload = _event(request.body)
        if event_type not in (EVENT_SENT, EVENT_FINALIZED):
            return []

        # UNVERIFIED: ``payload.id`` equals ``data.id`` of the send response. The documentation
        # shows both as the message id but does not state the equality. Confirm at first real use.
        message_id = _text(payload.get("id"))
        if not message_id:
            raise InvalidWebhookPayloadError("The delivery report has no message id.")

        if event_type == EVENT_SENT:
            return [StatusUpdate(message_id, DeliveryStatus.SENT, None)]

        status = _text(_first_to(payload).get("status"))
        if status == _DELIVERED:
            return [StatusUpdate(message_id, DeliveryStatus.DELIVERED, None)]
        if status in _FAILED_STATUSES:
            reason = _error_text(payload, f"Telnyx {status.replace('_', ' ')}.")
            return [StatusUpdate(message_id, DeliveryStatus.FAILED, sanitise_error(reason, {}))]
        # delivery_unconfirmed and any other state: no update.
        return []
