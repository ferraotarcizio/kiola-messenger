"""Virtual provider adapter: accepts and delivers every message at once, no network.

The Virtual provider is implicit: it has no database row and no credentials. It backs
the Test Kit, where the "phones" are virtual devices inside the app.
"""

import json
import uuid
from collections.abc import Mapping
from typing import Any, ClassVar

import httpx

from app.integrations.multi_providers.base import (
    CredentialField,
    InboundMessage,
    InvalidWebhookPayloadError,
    OutboundMessage,
    ProviderAdapter,
    ProviderRequest,
    SendResult,
    StatusUpdate,
    WebhookRequest,
)
from app.integrations.multi_providers.signature import SIGNATURE_HEADER, verify_signature

REQUIRED_FIELDS = ("from", "to", "body", "message_id")


def new_message_id() -> str:
    """Return a Virtual message id: "VG" followed by 32 lowercase hex characters."""
    return "VG" + uuid.uuid4().hex


class VirtualAdapter(ProviderAdapter):
    """Adapter that never fails and reports every message as delivered."""

    type_name: ClassVar[str] = "virtual"
    label: ClassVar[str] = "Virtual (teste)"
    credential_fields: ClassVar[tuple[CredentialField, ...]] = ()

    def convert_payload(
        self, message: OutboundMessage, credentials: Mapping[str, str]
    ) -> ProviderRequest:
        # Virtual sends nothing over HTTP, so there is no request to build.
        raise NotImplementedError("The Virtual provider does not build HTTP requests.")

    def parse_send_response(
        self, response: httpx.Response, credentials: Mapping[str, str]
    ) -> SendResult:
        raise NotImplementedError("The Virtual provider does not receive HTTP responses.")

    def send(
        self,
        message: OutboundMessage,
        credentials: Mapping[str, str],
        client: httpx.Client,
    ) -> SendResult:
        """Accept the message and report it as delivered. The client is not used."""
        return SendResult(message_id=new_message_id(), delivered=True)

    def verify_webhook(
        self,
        request: WebhookRequest,
        credentials: Mapping[str, str],
        *,
        expected_token: str,
    ) -> bool:
        """HMAC-SHA256 of the raw body. False when the secret or the header is blank."""
        return verify_signature(request.body, request.headers.get(SIGNATURE_HEADER.lower()))

    def convert_webhook(self, request: WebhookRequest) -> list[InboundMessage]:
        """Read the JSON body ``{from, to, body, message_id}``."""
        try:
            data: Any = json.loads(request.body)
        except (ValueError, RecursionError):
            # ValueError covers invalid JSON and invalid UTF-8.
            raise InvalidWebhookPayloadError("Invalid payload.") from None
        if not isinstance(data, dict):
            raise InvalidWebhookPayloadError("Invalid payload.")

        fields: dict[str, str] = {}
        for name in REQUIRED_FIELDS:
            value = data.get(name)
            if not isinstance(value, str) or not value.strip():
                raise InvalidWebhookPayloadError("Invalid payload.")
            fields[name] = value

        return [
            InboundMessage(
                from_phone=fields["from"],
                to_address=fields["to"],
                body=fields["body"],
                provider_message_id=fields["message_id"],
            )
        ]

    def convert_status(self, request: WebhookRequest) -> list[StatusUpdate]:
        """Virtual messages are delivered at send time, so it has no status webhook."""
        return []
