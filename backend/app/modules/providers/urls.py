"""Webhook URL building for providers.

URLs are built from ``PUBLIC_BASE_URL`` (read at call time, like the Twilio adapter, so
the environment can change between calls). The only secret that can appear in a URL is
the per-provider ``?token=`` of adapters with ``webhook_token_required`` (Infobip and
Vonage), derived by ``core.crypto.webhook_token``. No credential is ever included.
"""

import os
import uuid
from urllib.parse import quote

from fastapi import Request

from app.core.crypto import CryptoConfigurationError, webhook_token
from app.integrations.multi_providers.registry import get_adapter
from app.modules.providers.enums import ProviderType
from app.modules.providers.schemas import WebhookUrls

WEBHOOK_PREFIX = "/webhooks/sms"


def public_base_url() -> str:
    """Return PUBLIC_BASE_URL without a trailing slash. Blank means "not configured"."""
    return os.getenv("PUBLIC_BASE_URL", "").strip().rstrip("/")


def public_request_url(request: Request) -> str:
    """Return the URL of ``request`` as the provider saw it.

    It is PUBLIC_BASE_URL plus the request path and query, never the internal host,
    because behind a proxy the backend sees a different origin than the one the
    provider called (and Twilio signed). Without PUBLIC_BASE_URL only the path and
    query are returned, so signature verification fails.
    """
    url = public_base_url() + request.url.path
    if request.url.query:
        url += "?" + request.url.query
    return url


def virtual_inbound_url(institution_id: uuid.UUID) -> str | None:
    """Return the Virtual inbound URL of an institution, or None without PUBLIC_BASE_URL.

    The Virtual route is verified with an HMAC over the body, so the URL carries no token.
    """
    base = public_base_url()
    if not base:
        return None
    return f"{base}{WEBHOOK_PREFIX}/virtual/{institution_id}/inbound"


def webhook_urls(provider_type: str | ProviderType, provider_id: uuid.UUID) -> WebhookUrls | None:
    """Return the inbound and status webhook URLs of a real provider.

    Returns None when PUBLIC_BASE_URL is unset. For adapters that need the URL token
    (Infobip, Vonage) it is appended as ``?token=``; when the encryption key is missing
    the token cannot be derived and None is returned, because a URL without it would
    be rejected by the webhook.

    Raises ``UnsupportedProviderTypeError`` for an unknown type.
    """
    base = public_base_url()
    if not base:
        return None

    # The column returns a ProviderType member, whose hash differs from its value's.
    type_name = provider_type.value if isinstance(provider_type, ProviderType) else provider_type
    adapter = get_adapter(type_name)

    suffix = ""
    if adapter.webhook_token_required:
        try:
            suffix = "?token=" + quote(webhook_token(provider_id), safe="")
        except CryptoConfigurationError:
            return None

    root = f"{base}{WEBHOOK_PREFIX}/{adapter.type_name}/{provider_id}"
    return WebhookUrls(inbound=f"{root}/inbound{suffix}", status=f"{root}/status{suffix}")
