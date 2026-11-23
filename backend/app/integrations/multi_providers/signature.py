"""HMAC-SHA256 signature of inbound Virtual SMS webhook bodies."""

import hashlib
import hmac
import os

from app.integrations.multi_providers.base import ProviderConfigurationError

SIGNATURE_HEADER = "X-Kiola-Signature"


def _signing_secret() -> bytes:
    """Read the signing secret at call time; a blank value means "not configured"."""
    secret = os.getenv("SMS_WEBHOOK_SIGNING_SECRET", "")
    if not secret.strip():
        return b""
    return secret.encode("utf-8")


def sign_body(body: bytes) -> str:
    """Return the lowercase hex HMAC-SHA256 of the raw body.

    Raises ProviderConfigurationError when the signing secret is blank.
    """
    secret = _signing_secret()
    if not secret:
        raise ProviderConfigurationError("SMS_WEBHOOK_SIGNING_SECRET is not configured.")
    return hmac.new(secret, body, hashlib.sha256).hexdigest()


def verify_signature(body: bytes, header: str | None) -> bool:
    """Check the signature header against the raw body in constant time.

    Returns False when the secret or the header is blank, or when they do not match.
    """
    secret = _signing_secret()
    if not secret or header is None or not header.strip():
        return False
    expected = hmac.new(secret, body, hashlib.sha256).hexdigest()
    # Compare bytes so non-ASCII header values do not raise TypeError.
    return hmac.compare_digest(expected.encode("utf-8"), header.strip().encode("utf-8"))
