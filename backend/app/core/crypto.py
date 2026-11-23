"""Field-level encryption for provider credentials and webhook token derivation.

Each secret credential field is encrypted on its own with Fernet, so that listing, masking
and merging credentials never needs to decrypt anything. The key is read from
`PROVIDER_ENCRYPTION_KEY` at call time (not at import time), so the module imports cleanly
without a key and the environment can change between calls (for example in tests).

Error messages never contain the key or any credential value.
"""

import base64
import hashlib
import hmac
import os
import uuid
from collections.abc import Collection, Mapping

from cryptography.fernet import Fernet, InvalidToken

KEY_ENV_VAR = "PROVIDER_ENCRYPTION_KEY"

# Constant shown in place of a stored secret. It reveals nothing about the real value.
MASK = "********"

_WEBHOOK_TOKEN_CONTEXT = b"kiola-webhook-token:"


class CryptoConfigurationError(RuntimeError):
    """PROVIDER_ENCRYPTION_KEY is missing or is not a valid Fernet key."""

    def __init__(self) -> None:
        super().__init__("PROVIDER_ENCRYPTION_KEY is not configured.")


class CryptoDecryptionError(RuntimeError):
    """A stored secret cannot be decrypted (wrong key or corrupted value)."""

    def __init__(self) -> None:
        super().__init__("Stored credentials cannot be decrypted.")


def _read_key() -> str:
    """Return the raw key from the environment, or raise when it is missing."""
    key = os.environ.get(KEY_ENV_VAR, "").strip()
    if not key:
        raise CryptoConfigurationError
    return key


def _fernet() -> Fernet:
    """Build a Fernet instance from the current key. Raises when the key is not valid."""
    try:
        return Fernet(_read_key().encode())
    except (ValueError, TypeError):
        # Fernet raises ValueError for a key that is not 32 url-safe base64 bytes.
        raise CryptoConfigurationError from None


def require_key() -> None:
    """Raise `CryptoConfigurationError` when the encryption key is missing or invalid."""
    _fernet()


def encrypt_secrets(values: Mapping[str, str], secret_names: Collection[str]) -> dict[str, str]:
    """Return a copy of `values` with every non-empty secret field replaced by a Fernet token.

    Fields not listed in `secret_names`, and empty secrets, are kept as they are.
    """
    fernet = _fernet()
    return {
        name: fernet.encrypt(value.encode()).decode() if name in secret_names and value else value
        for name, value in values.items()
    }


def decrypt_secrets(stored: Mapping[str, str], secret_names: Collection[str]) -> dict[str, str]:
    """Return a copy of `stored` with every non-empty secret field decrypted.

    Raises `CryptoDecryptionError` when a token is invalid or was made with another key.
    """
    fernet = _fernet()
    result: dict[str, str] = {}
    for name, value in stored.items():
        if name in secret_names and value:
            try:
                result[name] = fernet.decrypt(value.encode()).decode()
            except (InvalidToken, ValueError):
                raise CryptoDecryptionError from None
        else:
            result[name] = value
    return result


def mask_secrets(stored: Mapping[str, str], secret_names: Collection[str]) -> dict[str, str]:
    """Return `stored` with each secret shown as `MASK` when present and `""` when absent.

    Never decrypts, so it does not need the encryption key.
    """
    return {
        name: (MASK if value else "") if name in secret_names else value
        for name, value in stored.items()
    }


def webhook_token(provider_id: uuid.UUID) -> str:
    """Derive the per-provider webhook token from the provider id and the encryption key.

    Deterministic, differs per provider, needs no storage and changes when the key changes.
    Returns an unpadded base64url string.
    """
    key = _read_key()
    derived = hashlib.sha256(_WEBHOOK_TOKEN_CONTEXT + key.encode()).digest()
    digest = hmac.new(derived, provider_id.bytes, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
