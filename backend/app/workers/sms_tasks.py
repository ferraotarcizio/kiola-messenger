"""Celery tasks for asynchronous outbound SMS sending."""

import logging
import uuid

from app.core.crypto import CryptoConfigurationError
from app.db import registry  # noqa: F401  (the worker loads no routers, so import all models)
from app.db.session import SessionLocal
from app.modules.messaging import service
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


def _to_uuid(value: str | uuid.UUID | None) -> uuid.UUID | None:
    """Convert a JSON-serialised id back to a UUID (Celery sends strings)."""
    if value is None or isinstance(value, uuid.UUID):
        return value
    return uuid.UUID(str(value))


# Not acks_late: a crashed worker may drop a task, but it never sends a message twice.
@celery_app.task(name="send_pending_sms_task")
def send_pending_sms_task(
    broadcast_id: str | None = None,
    message_id: str | None = None,
    message_ids: list[str] | None = None,
) -> int:
    """Send the PENDING outbound messages of a broadcast or a single reply.

    Each institution's preferred provider is resolved at send time by the service, which owns
    the HTTP client and the per-chunk transactions. Returns how many messages were processed.

    A failure that escapes the service rolled back its current chunk, so those messages stay
    PENDING and earlier chunks are already committed. Such a failure is logged by exception
    class name only (never its text, which could carry credentials) and is not retried.
    """
    db = SessionLocal()
    try:
        return service.send_pending_messages(
            db,
            broadcast_id=_to_uuid(broadcast_id),
            message_id=_to_uuid(message_id),
            message_ids=[_to_uuid(item) for item in message_ids] if message_ids else None,
        )
    except CryptoConfigurationError:
        db.rollback()
        logger.error(
            "Provider encryption is not configured; messages stay PENDING "
            "(broadcast_id=%s, message_id=%s).",
            broadcast_id,
            message_id,
        )
        return 0
    except Exception as exc:
        db.rollback()
        # Class name only: the message of a database or provider error may contain secrets.
        logger.error(
            "Sending SMS failed with %s; unsent messages stay PENDING "
            "(broadcast_id=%s, message_id=%s).",
            type(exc).__name__,
            broadcast_id,
            message_id,
        )
        return 0
    finally:
        db.close()
