"""Celery task of the ai_infra module: answer one inbound SMS with the AI.

The task runs only on the `ai` queue, served by the `worker-ai` service (one process, memory and
CPU capped). It is never retried and never acknowledged late, like the SMS task: a crash can lose
an answer but can never send one twice.
"""

import logging
import os
import uuid

from celery.exceptions import SoftTimeLimitExceeded

from app.db import registry  # noqa: F401  (the worker loads no routers, so import all models)
from app.db.session import SessionLocal
from app.modules.ai_infra import answering
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


def _soft_limit() -> int:
    """Seconds before the task is told to stop (`AI_TASK_SOFT_TIME_LIMIT_SECONDS`, default 240).

    An SMS answer that arrives after a few minutes is normal, and one answer is a model load, a
    search and two or three LLM calls. A slow or free-tier model takes 40 s for one call, so 60 s
    was too tight. The value is read when the worker starts.
    """
    try:
        value = int(os.getenv("AI_TASK_SOFT_TIME_LIMIT_SECONDS", "240"))
    except ValueError:
        return 240
    return value if value >= 30 else 240


SOFT_TIME_LIMIT_SECONDS = _soft_limit()
# The task needs a moment after the soft limit to store the escalation, so the hard limit is later.
HARD_TIME_LIMIT_SECONDS = SOFT_TIME_LIMIT_SECONDS + 60
FAILED = "failed"


@celery_app.task(
    name="answer_inbound_message_task",
    soft_time_limit=SOFT_TIME_LIMIT_SECONDS,
    time_limit=HARD_TIME_LIMIT_SECONDS,
)
def answer_inbound_message_task(message_id: str) -> str:
    """Answer the inbound message `message_id`. Returns what happened (for the worker log).

    A soft time limit or any other failure hands the conversation to a person, so the citizen
    is not left without an owner for the question. Exceptions are logged by class name only,
    because a database or SDK message may carry a key.
    """
    db = SessionLocal()
    try:
        inbound_id = uuid.UUID(str(message_id))
    except ValueError:
        logger.error("Invalid message id for the AI task.")
        db.close()
        return FAILED
    try:
        return answering.answer_inbound_message(db, inbound_id)
    except SoftTimeLimitExceeded:
        db.rollback()
        logger.warning("The AI answer for message %s timed out.", inbound_id)
        return _escalate_after_failure(db, inbound_id, answering.TIMED_OUT_NOTE)
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.error("The AI answer for message %s failed with %s.", inbound_id, type(exc).__name__)
        return _escalate_after_failure(db, inbound_id, answering.UNAVAILABLE_NOTE)
    finally:
        db.close()


def _escalate_after_failure(db, message_id: uuid.UUID, note: str) -> str:  # noqa: ANN001
    try:
        return answering.escalate(db, message_id, note)
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.error("Could not escalate message %s: %s.", message_id, type(exc).__name__)
        return FAILED
