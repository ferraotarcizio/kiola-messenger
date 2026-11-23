"""Vonage SMS API adapter (plain ``httpx``, no SDK).

Outbound: ``POST https://rest.nexmo.com/sms/json`` with form fields ``from``, ``to``
and ``text``. The API key and secret go in an ``Authorization: Basic`` header, not
in the body, as Vonage is retiring query and body credentials.

Inbound SMS and delivery receipts arrive as JSON, form or query parameters,
depending on the webhook settings of the Vonage account.

Webhook authenticity:
- With a signature secret stored, the ``sig`` parameter is checked with the
  documented signing recipe. The algorithm is a dashboard setting that is not part
  of the stored credentials, so the five documented algorithms are tried.
- Without a signature secret, the per-provider token in the URL (``?token=``) is
  compared with ``expected_token``.
"""

import hashlib
import hmac
import json
import re
import time
from collections.abc import Callable, Mapping
from typing import Any, ClassVar
from urllib.parse import parse_qsl

import httpx

from app.integrations.multi_providers.base import (
    CredentialField,
    InboundMessage,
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

SEND_URL = "https://rest.nexmo.com/sms/json"

# Longest ``callback`` value the SMS API accepts.
MAX_CALLBACK_LENGTH = 100
# Largest accepted difference between ``timestamp`` and now, in seconds.
SIGNATURE_TOLERANCE_SECONDS = 300

# GSM 03.38 basic and extension tables. Text with any other character is sent as
# ``type=unicode`` so Vonage does not replace characters.
_GSM_BASIC = (
    "@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?"
    "¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà"
)
_GSM_EXTENSION = "\f^{}\\[~]|€"
_GSM_CHARS = frozenset(_GSM_BASIC + _GSM_EXTENSION)

_ERROR_CODE_RE = re.compile(r"[A-Za-z0-9_-]{1,20}")

# Documented signing algorithms: (name, builder of the signature from string and secret).
# ``md5hash`` appends the secret to the string. The others are HMACs keyed by the secret.
_SIGNERS: tuple[tuple[str, Callable[[str, str], str]], ...] = (
    ("md5hash", lambda s, k: hashlib.md5((s + k).encode("utf-8")).hexdigest()),  # noqa: S324
    ("md5", lambda s, k: hmac.new(k.encode(), s.encode(), hashlib.md5).hexdigest()),  # noqa: S324
    ("sha1", lambda s, k: hmac.new(k.encode(), s.encode(), hashlib.sha1).hexdigest()),  # noqa: S324
    ("sha256", lambda s, k: hmac.new(k.encode(), s.encode(), hashlib.sha256).hexdigest()),
    ("sha512", lambda s, k: hmac.new(k.encode(), s.encode(), hashlib.sha512).hexdigest()),
)
SIGNATURE_ALGORITHMS = tuple(name for name, _ in _SIGNERS)


# ------------------------------------------------------------------------ helpers


def _is_gsm(text: str) -> bool:
    return all(ch in _GSM_CHARS for ch in text)


def _scalar(value: Any) -> str:
    """Convert a JSON value to the string a form parameter would carry."""
    if isinstance(value, str):
        return value
    if isinstance(value, bool):
        return "true" if value else "false"
    if value is None:
        return ""
    return str(value)


def _body_params(body: bytes) -> dict[str, str]:
    """Read the body as a JSON object or as form parameters. Raises ``ValueError``."""
    text = body.decode("utf-8").strip()
    if not text:
        return {}
    if text.startswith("{"):
        data = json.loads(text)
        if not isinstance(data, dict):
            raise ValueError("JSON body is not an object")
        return {str(k): _scalar(v) for k, v in data.items()}
    return dict(parse_qsl(text, keep_blank_values=True))


def _params(request: WebhookRequest) -> dict[str, str]:
    """Merge query and body parameters. The body wins, as in the Vonage SDK."""
    params = dict(request.query)
    params.update(_body_params(request.body))
    return params


def _signing_string(params: Mapping[str, str]) -> str:
    """Build ``&key=value...`` from sorted parameters, as documented by Vonage."""
    parts = []
    for key in sorted(params):
        value = params[key].replace("&", "_").replace("=", "_")
        parts.append(f"&{key}={value}")
    return "".join(parts)


def sign_params(params: Mapping[str, str], secret: str, algorithm: str) -> str:
    """Return the Vonage signature of ``params`` (without ``sig``) for one algorithm."""
    for name, signer in _SIGNERS:
        if name == algorithm:
            return signer(_signing_string(params), secret)
    raise ValueError(f"Unknown signature algorithm: {algorithm}")


def _tokens_equal(received: str, expected: str) -> bool:
    if not received or not expected:
        return False
    return hmac.compare_digest(received.encode("utf-8"), expected.encode("utf-8"))


# ------------------------------------------------------------------------ adapter


class VonageAdapter(ProviderAdapter):
    type_name: ClassVar[str] = "vonage"
    label: ClassVar[str] = "Vonage"
    credential_fields: ClassVar[tuple[CredentialField, ...]] = (
        CredentialField("api_key", "API Key"),
        CredentialField("api_secret", "API Secret", secret=True),
        CredentialField(
            "sender",
            "Sender",
            help="Sender ID or number that the messages are sent from.",
        ),
        CredentialField(
            "signature_secret",
            "Signature Secret",
            secret=True,
            required=False,
            help=(
                "Optional. Signature secret of the Vonage account (signed webhooks). "
                "When blank, the secret token in the webhook URL protects the webhooks."
            ),
        ),
    )
    webhook_token_required: ClassVar[bool] = True

    # ---- sending

    def convert_payload(
        self, message: OutboundMessage, credentials: Mapping[str, str]
    ) -> ProviderRequest:
        api_key = credentials.get("api_key", "")
        api_secret = credentials.get("api_secret", "")
        sender = credentials.get("sender", "")
        if not (api_key and api_secret and sender):
            raise ProviderSendError("Provider credentials are not available.")

        # Numbers go without "+". An alphanumeric sender is sent unchanged.
        sender_value = sender.lstrip("+") if sender.lstrip("+").isdigit() else sender
        data = {
            "from": sender_value,
            "to": message.to.lstrip("+"),
            "text": message.body,
        }
        if not _is_gsm(message.body):
            data["type"] = "unicode"
        # The per-message callback is limited to 100 characters. A longer URL is left
        # out and the delivery receipt goes to the URL set in the Vonage dashboard.
        if message.status_url and len(message.status_url) <= MAX_CALLBACK_LENGTH:
            data["callback"] = message.status_url

        return ProviderRequest(
            method="POST",
            url=SEND_URL,
            headers={"Accept": "application/json"},
            data=data,
            auth=(api_key, api_secret),
        )

    def parse_send_response(
        self, response: httpx.Response, credentials: Mapping[str, str]
    ) -> SendResult:
        if response.status_code >= 400:
            raise ProviderSendError(f"Vonage rejected the request (HTTP {response.status_code}).")

        payload = response.json()
        messages = payload["messages"]
        if not isinstance(messages, list) or not messages:
            raise ValueError("messages is empty")

        # A message split into parts returns one entry per part. Every part must be accepted.
        for entry in messages:
            status = _scalar(entry["status"])
            if status != "0":
                text = _scalar(entry.get("error-text", "")).strip()
                detail = f": {text}" if text else "."
                raise ProviderSendError(f"Vonage error {status}{detail}")

        message_id = _scalar(messages[0]["message-id"]).strip()
        if not message_id:
            raise ValueError("message-id is empty")
        # Only the first part id is stored (delivery receipts of other parts are unknown).
        return SendResult(message_id=message_id, delivered=False)

    # ---- webhooks

    def verify_webhook(
        self,
        request: WebhookRequest,
        credentials: Mapping[str, str],
        *,
        expected_token: str,
    ) -> bool:
        try:
            secret = credentials.get("signature_secret", "")
            if not secret:
                return _tokens_equal(request.query.get("token", ""), expected_token)
            return self._verify_signature(request, secret)
        except Exception:  # noqa: BLE001 - any malformed input means "not authentic"
            return False

    @staticmethod
    def _verify_signature(request: WebhookRequest, secret: str) -> bool:
        params = _params(request)
        received = params.pop("sig", "").strip().lower()
        if not received:
            return False

        timestamp = params.get("timestamp")
        if timestamp is not None:
            if abs(time.time() - int(timestamp)) > SIGNATURE_TOLERANCE_SECONDS:
                return False

        # The URL token is ours, not part of what Vonage signed. Accept either form,
        # because the documentation does not say whether a configured query string is signed.
        candidates = [params]
        if "token" in params:
            candidates.insert(0, {k: v for k, v in params.items() if k != "token"})

        for candidate in candidates:
            string = _signing_string(candidate)
            for _, signer in _SIGNERS:
                expected = signer(string, secret)
                if hmac.compare_digest(received.encode("utf-8"), expected.encode("utf-8")):
                    return True
        return False

    @staticmethod
    def _read_params(request: WebhookRequest) -> dict[str, str]:
        try:
            return _params(request)
        except ValueError:  # JSON errors and invalid UTF-8 are both ValueError subclasses
            raise InvalidWebhookPayloadError("The webhook body is not valid.") from None

    def convert_webhook(self, request: WebhookRequest) -> list[InboundMessage]:
        params = self._read_params(request)

        # A delivery receipt (it has a status and no text) posted to the inbound URL.
        if "status" in params and "text" not in params:
            return []

        sender = params.get("msisdn", "").strip()
        message_id = params.get("messageId", "").strip()
        if not sender or not message_id or "text" not in params:
            raise InvalidWebhookPayloadError("Missing msisdn, messageId or text.")

        return [
            InboundMessage(
                from_phone=to_e164(sender),
                to_address=to_e164(params.get("to", "").strip()),
                body=params["text"],
                provider_message_id=message_id,
            )
        ]

    def convert_status(self, request: WebhookRequest) -> list[StatusUpdate]:
        params = self._read_params(request)

        # An inbound message (it has text and no status) posted to the status URL.
        if "text" in params and "status" not in params:
            return []

        message_id = params.get("messageId", "").strip()
        status = params.get("status", "").strip().lower()
        if not message_id or not status:
            raise InvalidWebhookPayloadError("Missing messageId or status.")

        if status == "delivered":
            return [StatusUpdate(message_id, DeliveryStatus.DELIVERED, None)]
        if status in {"failed", "rejected", "expired"}:
            code = params.get("err-code", "").strip()
            error = (
                f"Vonage error {code}" if _ERROR_CODE_RE.fullmatch(code) else f"Vonage {status}."
            )
            return [StatusUpdate(message_id, DeliveryStatus.FAILED, error)]
        # accepted, buffered, unknown: not a final state, nothing to apply.
        return []

    def reply(self, success: bool, message: str, local: str = "sms_inbound") -> WebhookReply:
        """Answer 204 with an empty body, which Vonage accepts as success.

        Vonage ignores the body, and any 2xx stops its retries, so the outcome is
        not encoded in the response.
        """
        return WebhookReply(status_code=204, body="", media_type="text/plain")
