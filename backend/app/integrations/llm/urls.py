"""Validation of the base URL of an LLM provider (Requirements 1.6 and 7.5 of the ai-infra spec).

The URL is called by the server on behalf of an institution admin, so it could be pointed at the
internal network (Redis, MinIO, the database, the cloud metadata service). It is accepted only
when it is an `https` URL without credentials whose host resolves to public addresses only.
`AI_ALLOW_PRIVATE_BASE_URL=true` lifts the address rule and also allows `http`, for a local model
server in development.

DNS can change between this check and the call. The check is therefore repeated right before each
call and the client does not follow redirects, which reduces that risk without removing it.
"""
import ipaddress
import os
import socket
from urllib.parse import urlsplit

DEFAULT_BASE_URL = "https://api.openai.com/v1"
MAX_BASE_URL_LENGTH = 500


class UnsafeBaseURLError(ValueError):
    """The base URL is malformed or points at a forbidden address. `message` is safe to show."""

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


def allow_private() -> bool:
    return os.getenv("AI_ALLOW_PRIVATE_BASE_URL", "false").strip().lower() in {"1", "true", "yes"}


def _resolve(host: str, port: int) -> list[str]:
    """Every address the host resolves to. Isolated so that tests can replace it."""
    try:
        return sorted({info[4][0] for info in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)})
    except socket.gaierror:
        raise UnsafeBaseURLError("The URL host could not be resolved.") from None


def _is_public(address: str) -> bool:
    ip = ipaddress.ip_address(address.split("%", 1)[0])
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return ip.is_global and not ip.is_multicast


def ensure_safe_url(url: str) -> None:
    """Raise `UnsafeBaseURLError` unless `url` may be called. Resolves the host (blocking)."""
    parts = urlsplit(url)
    private_ok = allow_private()
    allowed_schemes = {"https", "http"} if private_ok else {"https"}
    if parts.scheme not in allowed_schemes:
        raise UnsafeBaseURLError("The URL must start with https://.")
    if not parts.hostname:
        raise UnsafeBaseURLError("The URL is not valid.")
    if parts.username is not None or parts.password is not None:
        raise UnsafeBaseURLError("The URL must not contain credentials.")
    try:
        port = parts.port or (443 if parts.scheme == "https" else 80)
    except ValueError:
        raise UnsafeBaseURLError("The URL is not valid.") from None
    if private_ok:
        return
    if not all(_is_public(address) for address in _resolve(parts.hostname, port)):
        raise UnsafeBaseURLError("The URL must point to a public address.")


def validate_base_url(value: str | None) -> str | None:
    """Return the cleaned URL, or None for the OpenAI default (blank value).

    Raises `UnsafeBaseURLError` with a message that is safe to return to the caller.
    """
    cleaned = (value or "").strip()
    if not cleaned:
        return None
    if len(cleaned) > MAX_BASE_URL_LENGTH:
        raise UnsafeBaseURLError(f"The URL must not exceed {MAX_BASE_URL_LENGTH} characters.")
    ensure_safe_url(cleaned)
    return cleaned
