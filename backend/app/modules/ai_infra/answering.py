"""Answer one inbound SMS with the AI and store the decision (Requirement 11).

Called by `workers/ai_tasks.py`. There is no JWT on this path: the SMS reached the webhook through
the authenticity check of its provider, and every id used here is read from the stored message,
never from the text of the SMS.
"""

import logging
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.integrations.llm.tools_schemas import MAX_QUERY_CHARACTERS
from app.modules.ai_infra import config
from app.modules.ai_infra.enums import QueryOutcome
from app.modules.ai_infra.query_service import QueryResult, run_query
from app.modules.ai_infra.service import AIInfraError
from app.modules.messaging import service as messaging_service

logger = logging.getLogger(__name__)

SKIPPED = "skipped"
DISCARDED = "discarded"
DELAYED_NOTE = "AI answer was delayed."
UNAVAILABLE_NOTE = "AI unavailable."
TIMED_OUT_NOTE = "AI timed out."


def escalate(db: Session, message_id: uuid.UUID, note: str) -> str:
    """Hand the conversation of the message to a person, without any SMS."""
    stored = messaging_service.apply_ai_outcome(
        db, message_id, replies=[], escalate=True, escalation_note=note
    )
    return DISCARDED if stored is None else QueryOutcome.ESCALATED.value


def apply_result(db: Session, message_id: uuid.UUID, result: QueryResult) -> str:
    """Store the decision. Returns the outcome name, or `discarded` when the situation changed."""
    if result.outcome == QueryOutcome.SILENT:
        logger.info(
            "The AI chose silence for message %s: %s",
            message_id,
            result.reason or "no reason given",
        )
        return QueryOutcome.SILENT.value
    if result.outcome == QueryOutcome.UNAVAILABLE:
        logger.warning("The AI is unavailable for message %s: %s", message_id, result.reason)
        note = f"{UNAVAILABLE_NOTE} {result.reason}" if result.reason else UNAVAILABLE_NOTE
        if escalate(db, message_id, note) == DISCARDED:
            return DISCARDED
        return QueryOutcome.UNAVAILABLE.value
    if result.outcome == QueryOutcome.ESCALATED:
        replies = [result.user_message] if result.user_message else []
        stored = messaging_service.apply_ai_outcome(
            db, message_id, replies=replies, escalate=True, escalation_note=result.escalation_note
        )
    else:
        stored = messaging_service.apply_ai_outcome(
            db, message_id, replies=result.replies, escalate=False
        )
    return DISCARDED if stored is None else result.outcome.value


def answer_inbound_message(
    db: Session, message_id: uuid.UUID, *, now: datetime | None = None
) -> str:
    """Decide and store the answer to one inbound message. Returns what happened.

    Skips (no LLM call, no write) a message that must not be answered, escalates a message that
    waited longer than `AI_MAX_AGE_MINUTES`, and otherwise runs the pipeline with the history
    that precedes the message.
    """
    inbound = messaging_service.load_ai_inbound(db, message_id)
    if inbound is None:
        logger.info("Message %s is not an inbound message; nothing to answer.", message_id)
        return SKIPPED
    if inbound.skip_reason is not None:
        logger.info("Message %s is not answered: %s.", message_id, inbound.skip_reason)
        return SKIPPED
    age = (now or datetime.now(UTC)) - inbound.created_at
    if age > timedelta(minutes=config.max_age_minutes()):
        return escalate(db, message_id, DELAYED_NOTE)
    try:
        result = run_query(
            db,
            inbound.institution_id,
            inbound.group_id,
            inbound.phone,
            inbound.body[:MAX_QUERY_CHARACTERS],
            before_message_id=inbound.message_id,
        )
    except (AIInfraError, messaging_service.MessagingError) as exc:
        logger.warning("The query for message %s was refused: %s", message_id, exc.message)
        return escalate(db, message_id, f"{UNAVAILABLE_NOTE} {exc.message}")
    return apply_result(db, message_id, result)
