"""Shared HTTP client factory for the SMS provider adapters."""

import logging

import httpx

# Total time allowed for one provider call (connect, write, read and pool).
REQUEST_TIMEOUT_SECONDS = 10.0

# httpx logs every request URL at INFO. A provider URL can carry a credential value (the Twilio
# Account SID is a path segment), and credential values must stay out of the logs.
logging.getLogger("httpx").setLevel(logging.WARNING)


def make_client(transport: httpx.BaseTransport | None = None) -> httpx.Client:
    """Return the HTTP client used to call provider APIs.

    Redirects are never followed, so a stored base URL cannot be used to reach
    another host (server-side request forgery). Tests pass an
    ``httpx.MockTransport`` as ``transport``; production code passes nothing.

    The caller owns the client and must close it, for example with ``with``.
    """
    return httpx.Client(
        timeout=REQUEST_TIMEOUT_SECONDS,
        follow_redirects=False,
        transport=transport,
    )
