"""Celery tasks for asynchronous outbound SMS sending."""

import logging
import uuid

from app.db import registry  # noqa: F401  (the worker loads no routers, so import all models)
from app.db.session import SessionLocal
from app.integrations.sms.base import GatewayConfigurationError
from app.integrations.sms.factory import get_gateway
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
) -> int:
    """Send the PENDING outbound messages of a broadcast or a single reply through the gateway.

    Returns how many messages were processed. An invalid gateway configuration is logged and
    not retried: the messages stay PENDING.
    """
    db = SessionLocal()
    try:
        try:
            gateway = get_gateway()
        except GatewayConfigurationError:
            logger.exception(
                "SMS gateway is misconfigured; messages stay PENDING "
                "(broadcast_id=%s, message_id=%s).",
                broadcast_id,
                message_id,
            )
            return 0
        return service.send_pending_messages(
            db,
            gateway,
            broadcast_id=_to_uuid(broadcast_id),
            message_id=_to_uuid(message_id),
        )
    finally:
        db.close()
