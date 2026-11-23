"""Infobip adapter.

Plain ``httpx`` against the Infobip SMS API v3. No Infobip SDK is used.

Infobip signs neither the number-forwarding (inbound) webhook nor the per-request
delivery report webhook, so both URLs carry a per-provider secret token
(``?token=``) that ``verify_webhook`` compares in constant time.

Payload shapes follow the "Provider payload reference" of the multi-providers design.
"""

import hmac
import json
import re
from collections.abc import Mapping
from typing import Any
from urllib.parse import urlsplit

import httpx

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

SEND_PATH = "/sms/3/messages"

BASE_URL_ERROR = "Base URL must be an https Infobip API host."

# Allowed hosts: the account host ``<id>.api.infobip.com`` or, for accounts outside the EU
# region, ``<id>.api-<region>.infobip.com`` (for example ``xxxxx.api-us.infobip.com``), plus the
# generic ``api[-<region>].infobip.com``. The account id is a single DNS label.
_HOST_PATTERNS = (
    re.compile(r"[a-z0-9]+\.api(?:-[a-z0-9]+)?\.infobip\.com"),
    re.compile(r"api(?:-[a-z0-9]+)?\.infobip\.com"),
)
# Characters that never belong in a bare ``https://<host>`` URL: query, fragment, backslash
# and userinfo. Rejecting them up front also covers the empty forms ("https://host?").
_FORBIDDEN_URL_CHARS = frozenset("?#\\@")

# Delivery report status groups that are final failures.
_FAILED_GROUPS = frozenset({"UNDELIVERABLE", "EXPIRED", "REJECTED"})
_DELIVERED_TO_HANDSET = "DELIVERED_TO_HANDSET"
_DELIVERED_TO_OPERATOR = "DELIVERED_TO_OPERATOR"
# ``error.name`` of a report without an error.
_NO_ERROR = "NO_ERROR"


def validate_base_url(value: object) -> str:
    """Return the normalised ``https://<host>`` base URL, or raise ``InvalidCredentialsError``.

    Accepts only an ``https`` URL without userinfo, port, query or fragment whose host is on
    the Infobip allow list. A single trailing ``/`` is tolerated. Together with the HTTP client
    that never follows redirects, this prevents server-side request forgery through a stored
    base URL. The check runs when credentials are saved and again before every send.
    """
    if not isinstance(value, str):
        raise InvalidCredentialsError(BASE_URL_ERROR)
    raw = value.strip()
    # ``urlsplit`` silently drops tabs and newlines, so whitespace and control characters
    # (and any non-ASCII text, such as look-alike letters) are refused before parsing.
    if not raw or not raw.isascii() or any(ch.isspace() or not ch.isprintable() for ch in raw):
        raise InvalidCredentialsError(BASE_URL_ERROR)
    if any(ch in _FORBIDDEN_URL_CHARS for ch in raw):
        raise InvalidCredentialsError(BASE_URL_ERROR)
    try:
        parts = urlsplit(raw)
    except ValueError:
        raise InvalidCredentialsError(BASE_URL_ERROR) from None
    if parts.scheme != "https" or parts.path not in ("", "/"):
        raise InvalidCredentialsError(BASE_URL_ERROR)
    # The whole netloc must be the host: a port (``host:443``) or anything else fails the match.
    host = parts.netloc.lower()
    if not any(pattern.fullmatch(host) for pattern in _HOST_PATTERNS):
        raise InvalidCredentialsError(BASE_URL_ERROR)
    return f"https://{host}"


def _load_json(body: bytes) -> dict[str, Any]:
    """Decode a webhook body into a JSON object."""
    try:
        payload = json.loads(body)
    except (ValueError, UnicodeDecodeError):
        raise InvalidWebhookPayloadError("The webhook body is not valid JSON.") from None
    if not isinstance(payload, dict):
        raise InvalidWebhookPayloadError("The webhook body must be a JSON object.")
    return payload


def _results(body: bytes) -> list[dict[str, Any]]:
    """Return the ``results`` array of a webhook body, checking its shape."""
    results = _load_json(body).get("results")
    if not isinstance(results, list):
        raise InvalidWebhookPayloadError("The webhook body has no results list.")
    if not all(isinstance(item, dict) for item in results):
        raise InvalidWebhookPayloadError("The webhook results are malformed.")
    return results


def _text(value: object) -> str:
    """Return ``value`` as stripped text when it is a string or a number, else ``""``."""
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        return ""
    return str(value).strip()


def _error_text(response: httpx.Response) -> str:
    """Build the error text of a failed send from Infobip's own error fields only."""
    fallback = f"Infobip rejected the request (HTTP {response.status_code})."
    try:
        payload = response.json()
    except ValueError:
        return fallback
    if not isinstance(payload, dict):
        return fallback

    # SMS API v3 error body: errorCode, description, violations[].violation.
    description = _text(payload.get("description"))
    if description:
        violations = payload.get("violations")
        if isinstance(violations, list) and violations and isinstance(violations[0], dict):
            violation = _text(violations[0].get("violation"))
            if violation:
                return f"{description} {violation}"
        return description

    # Older gateway shape: requestError.serviceException.text.
    request_error = payload.get("requestError")
    if isinstance(request_error, dict):
        exception = request_error.get("serviceException")
        if isinstance(exception, dict):
            text = _text(exception.get("text"))
            if text:
                return text
    return fallback


class InfobipAdapter(ProviderAdapter):
    """Infobip SMS API v3."""

    type_name = "infobip"
    label = "Infobip"
    credential_fields = (
        CredentialField("api_key", "API Key", secret=True),
        CredentialField(
            "base_url",
            "Base URL",
            help=(
                "The Base URL shown in your Infobip portal, including https://, "
                "for example https://xxxxx.api.infobip.com."
            ),
        ),
        CredentialField(
            "sender",
            "Sender",
            help="Sender ID or number registered in your Infobip account.",
        ),
    )
    # Infobip signs neither webhook, so the URLs carry a per-provider secret token.
    webhook_token_required = True

    # ---- credentials

    def validate_credentials(self, credentials: Mapping[str, str]) -> dict[str, str]:
        cleaned = super().validate_credentials(credentials)
        cleaned["base_url"] = validate_base_url(cleaned["base_url"])
        return cleaned

    # ---- sending

    def convert_payload(
        self, message: OutboundMessage, credentials: Mapping[str, str]
    ) -> ProviderRequest:
        api_key = credentials.get("api_key", "")
        sender = credentials.get("sender", "")
        if not api_key or not sender or not credentials.get("base_url"):
            raise ProviderSendError("The provider credentials are incomplete.")
        try:
            base_url = validate_base_url(credentials["base_url"])
        except InvalidCredentialsError as exc:
            # Checked again at send time, so a tampered stored value is never called.
            raise ProviderSendError(str(exc)) from None

        item: dict[str, Any] = {
            "sender": sender,
            # Infobip wants the number without a leading "+" or "00".
            "destinations": [{"to": to_e164(message.to).removeprefix("+")}],
            "content": {"text": message.body},
        }
        if message.status_url:
            item["webhooks"] = {
                "delivery": {"url": message.status_url},
                "contentType": "application/json",
            }

        return ProviderRequest(
            method="POST",
            url=f"{base_url}{SEND_PATH}",
            headers={
                "Authorization": f"App {api_key}",
                "Accept": "application/json",
            },
            json={"messages": [item]},
        )

    def parse_send_response(
        self, response: httpx.Response, credentials: Mapping[str, str]
    ) -> SendResult:
        if not response.is_success:
            raise ProviderSendError(_error_text(response))

        payload = response.json()
        messages = payload["messages"]
        if not isinstance(messages, list) or not messages or not isinstance(messages[0], dict):
            raise ProviderSendError("The provider returned an unexpected response.")
        first = messages[0]

        status = first.get("status")
        status = status if isinstance(status, dict) else {}
        # HTTP 200 can still carry a per-message rejection (for example no credit).
        if status.get("groupName") in _FAILED_GROUPS:
            reason = _text(status.get("description")) or _text(status.get("name"))
            raise ProviderSendError(reason or "The provider rejected the message.")

        message_id = _text(first.get("messageId"))
        if not message_id:
            raise ProviderSendError("The provider returned an unexpected response.")
        # PENDING_ACCEPTED means queued: delivery is confirmed later by the report.
        return SendResult(message_id=message_id, delivered=False)

    # ---- webhooks

    def verify_webhook(
        self,
        request: WebhookRequest,
        credentials: Mapping[str, str],
        *,
        expected_token: str,
    ) -> bool:
        token = request.query.get("token", "")
        if not expected_token or not token:
            return False
        return hmac.compare_digest(token.encode("utf-8"), expected_token.encode("utf-8"))

    def convert_webhook(self, request: WebhookRequest) -> list[InboundMessage]:
        messages: list[InboundMessage] = []
        for item in _results(request.body):
            message_id = _text(item.get("messageId"))
            from_phone = _text(item.get("from"))
            # ``text`` is the full message. ``cleanText`` lacks the keyword (fallback only).
            body = _text(item.get("text")) or _text(item.get("cleanText"))
            if not message_id or not from_phone or not body:
                raise InvalidWebhookPayloadError("The inbound message is incomplete.")
            to_address = _text(item.get("to"))
            messages.append(
                InboundMessage(
                    from_phone=to_e164(from_phone),
                    to_address=to_e164(to_address) if to_address else "",
                    body=body,
                    provider_message_id=message_id,
                )
            )
        return messages

    def convert_status(self, request: WebhookRequest) -> list[StatusUpdate]:
        updates: list[StatusUpdate] = []
        for item in _results(request.body):
            message_id = _text(item.get("messageId"))
            if not message_id:
                raise InvalidWebhookPayloadError("The delivery report has no message id.")
            status = item.get("status")
            if not isinstance(status, dict):
                continue
            name = _text(status.get("name"))
            group = _text(status.get("groupName"))

            if name == _DELIVERED_TO_HANDSET:
                updates.append(StatusUpdate(message_id, DeliveryStatus.DELIVERED, None))
            elif name == _DELIVERED_TO_OPERATOR:
                # In the DELIVERED group, but only the operator has the message so far.
                updates.append(StatusUpdate(message_id, DeliveryStatus.SENT, None))
            elif group in _FAILED_GROUPS:
                error = item.get("error")
                error_name = _text(error.get("name")) if isinstance(error, dict) else ""
                if error_name == _NO_ERROR:
                    error_name = ""
                reason = error_name or name or group
                updates.append(
                    StatusUpdate(message_id, DeliveryStatus.FAILED, sanitise_error(reason, {}))
                )
            # PENDING, ACCEPTED and any other state are intermediate: no update.
        return updates
