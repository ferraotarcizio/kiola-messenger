"""SMS provider webhooks, one URL per provider configuration.

Routes (mounted in ``main.py`` outside ``/api/v1``, no JWT, the authenticity check is the
only credential):

- ``POST /webhooks/sms/virtual/{institution_id}/inbound``: Virtual provider (Test Kit),
  HMAC-SHA256 over the raw body with ``SMS_WEBHOOK_SIGNING_SECRET``. Declared first so it is
  matched before the generic routes.
- ``POST /webhooks/sms/{provider_type}/{provider_id}/inbound`` and ``.../status``: Twilio,
  Vonage, Infobip and Telnyx, verified by the adapter with the credentials of the provider
  addressed.

Status codes:
- 403 ``Forbidden.``: failed verification, and also a malformed, unknown or removed provider id,
  a type that differs from the provider's type, or unavailable credentials. They all look the
  same, so the routes do not reveal which ids exist. Nothing else is read or stored.
- 200: accepted, in the format the provider expects (``adapter.reply``). Expected resolution
  errors answer 200 with ``success: false`` so the provider does not retry a request that can
  never succeed.
- 500: unexpected error, with only the exception class name in the message. The provider may
  retry, which is safe because recording and applying are idempotent.

Any provider registered by the institution is accepted for inbound messages, whether or not it
is the preferred one, so changing the preference never loses a reply.
"""

import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass

from fastapi import APIRouter, Depends, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.crypto import CryptoConfigurationError, webhook_token
from app.db.session import get_db
from app.integrations.multi_providers.base import (
    InboundMessage,
    InvalidWebhookPayloadError,
    ProviderAdapter,
    StatusUpdate,
    WebhookRequest,
)
from app.integrations.multi_providers.registry import REAL_TYPES, get_adapter
from app.modules.messaging import service
from app.modules.messaging.schemas import Envelope
from app.modules.providers.enums import ProviderType
from app.modules.providers.models import Provider
from app.modules.providers.runtime import ProviderCredentialsUnavailableError, ProviderRuntime
from app.modules.providers.urls import public_request_url

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/webhooks/sms", tags=["webhooks"])

LOCAL_INBOUND = "sms_inbound"
LOCAL_STATUS = "sms_status"

FORBIDDEN_MESSAGE = "Forbidden."
INVALID_PAYLOAD_MESSAGE = "Invalid payload."

# Expected outcomes of resolving a message or a report. They are acknowledged with HTTP 200.
_EXPECTED_ERRORS = (
    service.NoConversationForPhoneError,
    service.InvalidInputError,
    service.MessageNotFoundError,
)


@dataclass(frozen=True)
class _Outcome:
    """Result of handling an authenticated webhook (``forbidden`` means failed verification)."""

    success: bool
    message: str
    forbidden: bool = False


_FORBIDDEN = _Outcome(False, FORBIDDEN_MESSAGE, forbidden=True)


def _envelope(status_code: int, success: bool, message: str, local: str) -> JSONResponse:
    """Build the standard envelope response."""
    payload = Envelope(success=success, message=message, local=local)
    return JSONResponse(status_code=status_code, content=payload.model_dump())


def _build_request(request: Request, raw: bytes) -> WebhookRequest:
    """Build the provider-neutral view of the request, with the public URL and the raw body."""
    return WebhookRequest(
        url=public_request_url(request),
        headers={name.lower(): value for name, value in request.headers.items()},
        query=dict(request.query_params),
        body=raw,
    )


def _parse_uuid(value: str) -> uuid.UUID | None:
    """Parse a UUID, or return None for a malformed value."""
    try:
        return uuid.UUID(value)
    except (ValueError, AttributeError, TypeError):
        return None


def _process_inbound(
    db: Session,
    institution_id: uuid.UUID,
    provider_id: uuid.UUID | None,
    request: WebhookRequest,
    adapter: ProviderAdapter,
) -> _Outcome:
    """Convert and record every inbound message. Each message commits on its own.

    All messages are processed. The first expected error decides the message of the outcome.
    """
    try:
        messages: list[InboundMessage] = adapter.convert_webhook(request)
    except InvalidWebhookPayloadError:
        return _Outcome(False, INVALID_PAYLOAD_MESSAGE)
    if not messages:
        return _Outcome(True, "Event ignored.")

    first_error: str | None = None
    recorded = 0
    for item in messages:
        try:
            _conversation, message, duplicate = service.record_inbound_message(
                db,
                institution_id=institution_id,
                provider_id=provider_id,
                from_phone=item.from_phone,
                to_address=item.to_address,
                body=item.body,
                provider_message_id=item.provider_message_id,
            )
        except _EXPECTED_ERRORS as exc:
            first_error = first_error or exc.message
            continue
        if not duplicate:
            recorded += 1
            # The message is committed. The AI answer runs later, so the provider is not kept
            # waiting (and does not retry) while the LLM works.
            service.dispatch_ai_answer(message.id)

    if first_error is not None:
        return _Outcome(False, first_error)
    return _Outcome(True, "Message recorded." if recorded else "Message already recorded.")


def _process_status(
    db: Session, institution_id: uuid.UUID, request: WebhookRequest, adapter: ProviderAdapter
) -> _Outcome:
    """Convert and apply every delivery report. Each report commits on its own."""
    try:
        updates: list[StatusUpdate] = adapter.convert_status(request)
    except InvalidWebhookPayloadError:
        return _Outcome(False, INVALID_PAYLOAD_MESSAGE)
    if not updates:
        return _Outcome(True, "Event ignored.")

    first_error: str | None = None
    for update in updates:
        try:
            service.apply_delivery_report(
                db, institution_id, update.provider_message_id, update.status, update.error
            )
        except _EXPECTED_ERRORS as exc:
            first_error = first_error or exc.message

    if first_error is not None:
        return _Outcome(False, first_error)
    return _Outcome(True, "Report applied.")


def _handle_provider_webhook(
    db: Session,
    provider_type: str,
    provider_id: str,
    request: WebhookRequest,
    process: Callable[[Session, uuid.UUID, uuid.UUID, WebhookRequest, ProviderAdapter], _Outcome],
) -> tuple[ProviderAdapter | None, _Outcome]:
    """Resolve and verify the provider, then run ``process``. Blocking, runs in a thread.

    Returns the adapter (None when the request is forbidden) and the outcome.
    """
    pid = _parse_uuid(provider_id)
    if provider_type not in REAL_TYPES or pid is None:
        return None, _FORBIDDEN

    # One query. The provider is not compared with the preferred provider of the institution.
    provider = db.execute(
        select(Provider).where(Provider.id == pid, Provider.type == ProviderType(provider_type))
    ).scalar_one_or_none()
    if provider is None:
        return None, _FORBIDDEN

    # Read what is needed now: each committed item expires the loaded row.
    institution_id = provider.institution_id

    try:
        resolved = ProviderRuntime().resolve_stored(provider)
        adapter = resolved.adapter
        expected_token = webhook_token(pid) if adapter.webhook_token_required else ""
    except (ProviderCredentialsUnavailableError, CryptoConfigurationError):
        return None, _FORBIDDEN

    try:
        authentic = adapter.verify_webhook(
            request, resolved.credentials, expected_token=expected_token
        )
    except Exception as exc:  # noqa: BLE001 - adapters must not raise, treat it as not authentic
        logger.warning("Webhook verification raised %s.", type(exc).__name__)
        authentic = False
    if not authentic:
        return None, _FORBIDDEN

    return adapter, process(db, institution_id, pid, request, adapter)


def _reply_response(adapter: ProviderAdapter, outcome: _Outcome, local: str) -> Response:
    """Answer in the format the provider expects."""
    reply = adapter.reply(outcome.success, outcome.message, local)
    return Response(content=reply.body, status_code=reply.status_code, media_type=reply.media_type)


def _unexpected(exc: Exception, local: str) -> JSONResponse:
    """Log the full error and answer with the class name only (text can carry row values)."""
    logger.exception("Unexpected error while handling an SMS webhook (%s).", local)
    return _envelope(500, False, f"Something went wrong: {type(exc).__name__}", local)


# The Virtual route is declared first so it is matched before the generic pattern.
@router.post("/virtual/{institution_id}/inbound")
async def receive_virtual_inbound(
    institution_id: str, request: Request, db: Session = Depends(get_db)
) -> Response:
    """Verify the HMAC signature, then record a Test Kit reply (provider_id None)."""
    # The signature covers the exact bytes received, so read them before any parsing.
    raw = await request.body()
    webhook_request = _build_request(request, raw)
    adapter = get_adapter("virtual")
    if not adapter.verify_webhook(webhook_request, {}, expected_token=""):
        return _envelope(403, False, FORBIDDEN_MESSAGE, LOCAL_INBOUND)

    iid = _parse_uuid(institution_id)
    if iid is None:
        return _reply_response(adapter, _Outcome(False, "Invalid institution id."), LOCAL_INBOUND)

    try:
        outcome = await run_in_threadpool(_process_inbound, db, iid, None, webhook_request, adapter)
    except Exception as exc:  # noqa: BLE001
        return _unexpected(exc, LOCAL_INBOUND)
    return _reply_response(adapter, outcome, LOCAL_INBOUND)


@router.post("/{provider_type}/{provider_id}/inbound")
async def receive_provider_inbound(
    provider_type: str, provider_id: str, request: Request, db: Session = Depends(get_db)
) -> Response:
    """Verify the request with the adapter of the provider, then record the reply."""
    raw = await request.body()
    webhook_request = _build_request(request, raw)

    def process(
        db: Session,
        institution_id: uuid.UUID,
        pid: uuid.UUID,
        wreq: WebhookRequest,
        adapter: ProviderAdapter,
    ) -> _Outcome:
        return _process_inbound(db, institution_id, pid, wreq, adapter)

    try:
        adapter, outcome = await run_in_threadpool(
            _handle_provider_webhook, db, provider_type, provider_id, webhook_request, process
        )
    except Exception as exc:  # noqa: BLE001
        return _unexpected(exc, LOCAL_INBOUND)
    if adapter is None or outcome.forbidden:
        return _envelope(403, False, FORBIDDEN_MESSAGE, LOCAL_INBOUND)
    return _reply_response(adapter, outcome, LOCAL_INBOUND)


@router.post("/{provider_type}/{provider_id}/status")
async def receive_provider_status(
    provider_type: str, provider_id: str, request: Request, db: Session = Depends(get_db)
) -> Response:
    """Verify the request with the adapter of the provider, then apply the delivery report."""
    raw = await request.body()
    webhook_request = _build_request(request, raw)

    def process(
        db: Session,
        institution_id: uuid.UUID,
        pid: uuid.UUID,
        wreq: WebhookRequest,
        adapter: ProviderAdapter,
    ) -> _Outcome:
        return _process_status(db, institution_id, wreq, adapter)

    try:
        adapter, outcome = await run_in_threadpool(
            _handle_provider_webhook, db, provider_type, provider_id, webhook_request, process
        )
    except Exception as exc:  # noqa: BLE001
        return _unexpected(exc, LOCAL_STATUS)
    if adapter is None or outcome.forbidden:
        return _envelope(403, False, FORBIDDEN_MESSAGE, LOCAL_STATUS)
    return _reply_response(adapter, outcome, LOCAL_STATUS)
