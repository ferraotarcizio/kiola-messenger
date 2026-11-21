"""Cloudflare Turnstile verification client."""

import os

import httpx

TURNSTILE_VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"


def verify_turnstile_token(token: str) -> bool:
    """Verify a Turnstile token against Cloudflare's siteverify endpoint.

    Returns True if the token is valid, False otherwise.
    """
    secret_key = os.getenv("TURNSTILE_SECRET_KEY")

    response = httpx.post(
        TURNSTILE_VERIFY_URL,
        data={"secret": secret_key, "response": token},
        timeout=10.0,
    )
    response.raise_for_status()
    result = response.json()
    return bool(result.get("success", False))
