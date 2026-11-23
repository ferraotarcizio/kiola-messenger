"""Twilio adapter.

Plain ``httpx`` against the Twilio REST API. The ``twilio`` package is not used in
application code: it is a development dependency that serves as a test oracle for
the signature check only.

Payload shapes follow the "Provider payload reference" of the multi-providers design.
"""

import base64
import hashlib
import hmac
import os
from collections.abc import Mapping
from urllib.parse import parse_qsl, quote, urlsplit, urlunsplit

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
    WebhookReply,
    WebhookRequest,
    to_e164,
)
from app.modules.messaging.enums import DeliveryStatus

API_BASE_URL = "https://api.twilio.com"
SIGNATURE_HEADER = "x-twilio-signature"

# An empty TwiML document: Twilio treats it as "no reply to send".
EMPTY_TWIML = '<?xml version="1.0" encoding="UTF-8"?><Response></Response>'

# Twilio message status -> our delivery status. Statuses not listed here (queued,
# accepted, scheduled, sending, ...) are intermediate and produce no update.
_DELIVERED_STATUSES = frozenset({"delivered", "read", "partially_delivered"})
_FAILED_STATUSES = frozenset({"undelivered", "failed", "canceled"})
_SENT_STATUSES = frozenset({"sent"})


def _public_base_url() -> str:
    """Read PUBLIC_BASE_URL at call time. A blank value means "not configured"."""
    return os.getenv("PUBLIC_BASE_URL", "").strip().rstrip("/")


def _parse_form(body: bytes) -> dict[str, str]:
    """Decode a form-encoded body into a dict (last value wins for repeated names)."""
    try:
        text = body.decode("utf-8")
    except UnicodeDecodeError:
        raise InvalidWebhookPayloadError("The webhook body is not valid UTF-8.") from None
    return dict(parse_qsl(text, keep_blank_values=True))


def _signed_urls(url: str) -> list[str]:
    """Return the URL as Twilio may have signed it: as given, then with the port toggled.

    Twilio's own SDK tries both forms because the signature generation is
    inconsistent about an explicit default port.
    """
    parts = urlsplit(url)
    candidates = [url]
    if parts.port is not None:
        host_only = parts.netloc.rpartition(":")[0]
        candidates.append(urlunsplit(parts._replace(netloc=host_only)))
    else:
        default_port = 443 if parts.scheme == "https" else 80
        candidates.append(urlunsplit(parts._replace(netloc=f"{parts.netloc}:{default_port}")))
    return candidates


def _compute_signature(auth_token: str, url: str, params: list[tuple[str, str]]) -> str:
    """HMAC-SHA1 over ``url`` + sorted ``name + value`` pairs, base64 encoded."""
    grouped: dict[str, set[str]] = {}
    for name, value in params:
        grouped.setdefault(name, set()).add(value)
    signed = url
    for name in sorted(grouped):
        for value in sorted(grouped[name]):
            signed += name + value
    mac = hmac.new(auth_token.encode("utf-8"), signed.encode("utf-8"), hashlib.sha1)
    return base64.b64encode(mac.digest()).decode("ascii")


class TwilioAdapter(ProviderAdapter):
    """Twilio Programmable Messaging."""

    type_name = "twilio"
    label = "Twilio"
    credential_fields = (
        CredentialField("account_sid", "Account SID"),
        CredentialField("auth_token", "Auth Token", secret=True),
        CredentialField(
            "from_number",
            "Phone number",
            required=False,
            help="Twilio number in E.164 format. Fill this or the Messaging Service SID.",
        ),
        CredentialField(
            "messaging_service_sid",
            "Messaging Service SID",
            required=False,
            help="Used instead of the phone number when filled.",
        ),
    )
    required_any = (("from_number", "messaging_service_sid"),)
    webhook_token_required = False

    # ---- credentials

    def validate_credentials(self, credentials: Mapping[str, str]) -> dict[str, str]:
        cleaned = super().validate_credentials(credentials)
        # The Account SID becomes a URL path segment, so only letters and digits pass.
        sid = cleaned["account_sid"]
        if not (sid.isascii() and sid.isalnum()):
            raise InvalidCredentialsError("Account SID must contain only letters and digits.")
        return cleaned

    # ---- sending

    def convert_payload(
        self, message: OutboundMessage, credentials: Mapping[str, str]
    ) -> ProviderRequest:
        data: dict[str, str] = {"To": to_e164(message.to), "Body": message.body}
        # A Messaging Service wins over a fixed number.
        service_sid = credentials.get("messaging_service_sid", "").strip()
        if service_sid:
            data["MessagingServiceSid"] = service_sid
        else:
            data["From"] = to_e164(credentials.get("from_number", ""))
        if message.status_url:
            data["StatusCallback"] = message.status_url

        account_sid = credentials["account_sid"]
        return ProviderRequest(
            method="POST",
            url=f"{API_BASE_URL}/2010-04-01/Accounts/{quote(account_sid, safe='')}/Messages.json",
            headers={"Accept": "application/json"},
            data=data,
            auth=(account_sid, credentials["auth_token"]),
        )

    def parse_send_response(
        self, response: httpx.Response, credentials: Mapping[str, str]
    ) -> SendResult:
        try:
            payload = response.json()
        except ValueError:
            payload = None
        if not isinstance(payload, dict):
            payload = {}

        if response.status_code >= 400:
            # Twilio error body: {"code": 21211, "message": "...", "status": 400, ...}
            code = payload.get("code")
            text = payload.get("message")
            if isinstance(text, str) and text.strip():
                prefix = f"Twilio error {code}: " if isinstance(code, int) else "Twilio error: "
                raise ProviderSendError(prefix + text)
            raise ProviderSendError(f"Twilio rejected the message (HTTP {response.status_code}).")

        sid = payload.get("sid")
        if not isinstance(sid, str) or not sid:
            raise ProviderSendError("The provider returned an unexpected response.")

        status = str(payload.get("status") or "").lower()
        if status in {"failed", "undelivered", "canceled"}:
            code = payload.get("error_code")
            text = payload.get("error_message")
            detail = text if isinstance(text, str) and text.strip() else f"status {status}"
            prefix = f"Twilio error {code}: " if code is not None else "Twilio error: "
            raise ProviderSendError(prefix + detail)

        return SendResult(message_id=sid, delivered=False)

    # ---- webhooks

    def verify_webhook(
        self,
        request: WebhookRequest,
        credentials: Mapping[str, str],
        *,
        expected_token: str,
    ) -> bool:
        """Check ``X-Twilio-Signature`` (HMAC-SHA1, base64) in constant time.

        The signed URL is PUBLIC_BASE_URL plus the request path and query: behind a
        proxy the URL the backend sees differs from the one Twilio signed. Without
        PUBLIC_BASE_URL verification fails. ``expected_token`` is not used by Twilio.
        """
        try:
            base = _public_base_url()
            auth_token = credentials.get("auth_token", "")
            header = ""
            for name, value in request.headers.items():
                if name.lower() == SIGNATURE_HEADER:
                    header = value.strip()
                    break
            if not base or not auth_token or not header:
                return False

            parts = urlsplit(request.url)
            suffix = parts.path + (f"?{parts.query}" if parts.query else "")
            params = parse_qsl(request.body.decode("utf-8"), keep_blank_values=True)

            provided = header.encode("utf-8")
            matched = False
            for url in _signed_urls(base + suffix):
                expected = _compute_signature(auth_token, url, params).encode("utf-8")
                # Evaluate every candidate so timing does not reveal which one matched.
                matched |= hmac.compare_digest(expected, provided)
            return matched
        except Exception:  # noqa: BLE001 - any malformed input means "not authentic"
            return False

    def convert_webhook(self, request: WebhookRequest) -> list[InboundMessage]:
        form = _parse_form(request.body)
        sid = form.get("MessageSid", "").strip()
        sender = form.get("From", "").strip()
        recipient = form.get("To", "").strip()
        if not sid or not sender or not recipient or "Body" not in form:
            raise InvalidWebhookPayloadError("The inbound payload is missing required fields.")
        # A message without text (for example media only) has nothing to answer.
        if not form["Body"].strip():
            return []
        return [
            InboundMessage(
                from_phone=to_e164(sender),
                to_address=to_e164(recipient),
                body=form["Body"],
                provider_message_id=sid,
            )
        ]

    def convert_status(self, request: WebhookRequest) -> list[StatusUpdate]:
        form = _parse_form(request.body)
        sid = form.get("MessageSid", "").strip()
        raw_status = form.get("MessageStatus", "").strip().lower()
        if not sid or not raw_status:
            raise InvalidWebhookPayloadError("The status payload is missing required fields.")

        if raw_status in _DELIVERED_STATUSES:
            return [StatusUpdate(sid, DeliveryStatus.DELIVERED, None)]
        if raw_status in _SENT_STATUSES:
            return [StatusUpdate(sid, DeliveryStatus.SENT, None)]
        if raw_status in _FAILED_STATUSES:
            code = form.get("ErrorCode", "").strip()
            error = f"Twilio error {code}" if code.isdigit() else f"Twilio status {raw_status}"
            return [StatusUpdate(sid, DeliveryStatus.FAILED, error)]
        return []

    def reply(self, success: bool, message: str, local: str = "sms_inbound") -> WebhookReply:
        """Always answer with an empty TwiML document, whatever the outcome.

        Twilio logs error 12300 for a response that is not valid TwiML, and a request
        that can never succeed would otherwise be reported as an error.
        """
        return WebhookReply(status_code=200, body=EMPTY_TWIML, media_type="text/xml")
