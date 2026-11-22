"""Inbound SMS webhook (`POST /webhooks/sms/inbound`).

Gateway-neutral and signed with HMAC-SHA256 over the raw body (header `X-Kiola-Signature`).
It is mounted in `main.py` outside `/api/v1` and needs no JWT, because the signature is the
only credential. Responses use the standard envelope with `local: "sms_inbound"`.

Status codes:
- 403: missing, wrong or unconfigured signature. Nothing is read or stored.
- 200 with `success: true`: message recorded, or already recorded (duplicate delivery).
- 200 with `success: false`: malformed body or unresolvable request. The status is 200 so
  that the gateway does not retry a request that can never succeed.
- 500: unexpected error. The gateway may retry, which is safe because recording is idempotent.
"""

import json
import logging
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.integrations.sms.signature import SIGNATURE_HEADER, verify_signature
from app.modules.messaging import service
from app.modules.messaging.schemas import Envelope

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/webhooks/sms", tags=["webhooks"])

LOCAL = "sms_inbound"
REQUIRED_FIELDS = ("from", "to", "body", "message_id")


def _envelope(status_code: int, success: bool, message: str) -> JSONResponse:
    """Build the standard envelope response."""
    payload = Envelope(success=success, message=message, local=LOCAL)
    return JSONResponse(status_code=status_code, content=payload.model_dump())


def _parse_payload(raw: bytes) -> dict[str, str] | None:
    """Return the four required fields, or None when the body is malformed or a field is blank."""
    try:
        data: Any = json.loads(raw)
    except (ValueError, RecursionError):
        # ValueError covers invalid JSON and invalid UTF-8.
        return None
    if not isinstance(data, dict):
        return None
    fields: dict[str, str] = {}
    for name in REQUIRED_FIELDS:
        value = data.get(name)
        if not isinstance(value, str) or not value.strip():
            return None
        fields[name] = value
    return fields


def _record(db: Session, fields: dict[str, str]) -> bool:
    """Record the message (the service commits or rolls back) and return `duplicate`."""
    _conversation, _message, duplicate = service.record_inbound_message(
        db,
        from_phone=fields["from"],
        to_address=fields["to"],
        body=fields["body"],
        provider_message_id=fields["message_id"],
    )
    return duplicate


@router.post("/inbound", include_in_schema=True)
async def receive_inbound_sms(request: Request, db: Session = Depends(get_db)) -> JSONResponse:
    """Verify the signature, parse the JSON body and record the inbound SMS."""
    # The signature covers the exact bytes received, so read them before any parsing.
    raw = await request.body()
    if not verify_signature(raw, request.headers.get(SIGNATURE_HEADER)):
        return _envelope(403, False, "Forbidden.")

    fields = _parse_payload(raw)
    if fields is None:
        return _envelope(200, False, "Invalid payload.")

    try:
        duplicate = await run_in_threadpool(_record, db, fields)
    except (service.NoConversationForPhoneError, service.InvalidInputError) as exc:
        # Expected outcome: acknowledge so the gateway does not retry.
        return _envelope(200, False, exc.message)
    except Exception as exc:
        # Log the full error, but answer with the class name only: exception text can carry
        # row values or data of other institutions.
        logger.exception("Unexpected error while recording an inbound SMS.")
        return _envelope(500, False, f"Something went wrong: {type(exc).__name__}")

    if duplicate:
        return _envelope(200, True, "Message already recorded.")
    return _envelope(200, True, "Message recorded.")
