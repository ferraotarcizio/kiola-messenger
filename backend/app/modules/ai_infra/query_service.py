"""The answering pipeline of Kiola AI: history, tool loop and decision (Requirement 10).

`run_query` is pure: it reads the database and calls the LLM, and it writes nothing and sends no
SMS. The route `POST /ai-infra/query` and the inbound task share it, so the dry run shows exactly
what production would do. Only `app.modules.ai_infra.answering` stores the decision.

The institution and the group are supplied by the caller and are never a tool argument, so the
model cannot choose whose documents it searches. The text of the citizen and the passages of the
documents are untrusted: the model acts only through three tools.
"""

import json
import logging
import uuid
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from app.integrations.embeddings import client as embeddings
from app.integrations.llm import client as llm
from app.integrations.llm.instructions import build_system_prompt
from app.integrations.llm.tools_schemas import (
    ESCALATE_TOOL_NAME,
    MAX_NOTES_CHARACTERS,
    MAX_SILENT_REASON_CHARACTERS,
    MAX_QUERY_CHARACTERS,
    MAX_REPLY_MESSAGES,
    MAX_SMS_CHARACTERS,
    RESPOND_TOOL_NAME,
    SEARCH_TOOL_NAME,
    SILENT_TOOL_NAME,
    TOOLS,
)
from app.modules.ai_infra import config
from app.modules.ai_infra import service as model_service
from app.modules.ai_infra.enums import QueryOutcome
from app.modules.messaging import service as messaging_service
from app.modules.rag_infra import service as rag_service

logger = logging.getLogger(__name__)

MAX_TOOL_RESULT_CHARACTERS = 6000
# A weak model may need a second look at the rules. The third invalid call hands the conversation
# to a person.
MAX_INVALID_ATTEMPTS = 3
PLAIN_TEXT_NOTICE = (
    "Plain text is never sent to the user. Call `respond_to_user` with your answer, "
    "`scale_to_specialist` to hand the question to a person, or `stay_silent` to not reply."
)
INVALID_REPLY_NOTE = "AI reply was invalid."
NO_ANSWER_NOTE = "AI did not reach an answer."


@dataclass(frozen=True)
class QueryContext:
    """The ids the server supplies to every tool."""

    institution_id: uuid.UUID
    group_id: uuid.UUID
    phone: str


@dataclass
class QueryResult:
    """The decision of one query and the transcript that led to it."""

    outcome: QueryOutcome
    messages: list[dict[str, Any]]
    replies: list[str] = field(default_factory=list)
    user_message: str | None = None
    escalation_note: str | None = None
    reason: str | None = None


class _InvalidToolInput(Exception):
    """The arguments of a tool call break its rules. `message` goes back to the LLM."""

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


# --------------------------------------------------------------------------- history


def process_history(
    history: messaging_service.ConversationHistory, query: str
) -> list[dict[str, Any]]:
    """The messages sent to the LLM: system prompt, the recent turns, then the current question."""
    messages: list[dict[str, Any]] = [
        {
            "role": "system",
            "content": build_system_prompt(history.group_title, history.initial_message),
        }
    ]
    messages.extend({"role": turn.role, "content": turn.content} for turn in history.turns)
    messages.append({"role": "user", "content": query})
    return messages


# --------------------------------------------------------------------------- tools


def _tool_message(call_id: str, content: str) -> dict[str, Any]:
    return {"role": "tool", "tool_call_id": call_id, "content": content}


def _parse_arguments(raw: str) -> dict[str, Any] | None:
    try:
        value = json.loads(raw or "{}")
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def _pages(chunk: dict[str, Any]) -> str | None:
    start, end = chunk.get("page_start"), chunk.get("page_end")
    if start is None:
        return None
    return str(start) if end is None or end == start else f"{start}-{end}"


def _format_passages(chunks: list[dict[str, Any]]) -> str:
    """The tool result: text, section and pages only (no ids or scores), within the size limit."""
    items = [
        {"content": chunk["content"], "section": chunk.get("section"), "pages": _pages(chunk)}
        for chunk in chunks
    ]
    if not items:
        return json.dumps({"passages": [], "note": "No official passage was found."})

    def render() -> str:
        return json.dumps({"passages": items}, ensure_ascii=False)

    text = render()
    while len(text) > MAX_TOOL_RESULT_CHARACTERS and len(items) > 1:
        items.pop()
        text = render()
    if len(text) > MAX_TOOL_RESULT_CHARACTERS:
        items[0]["content"] = items[0]["content"][: MAX_TOOL_RESULT_CHARACTERS - 300]
        text = render()
    return text


def _search(db: Session, ctx: QueryContext, arguments: dict[str, Any] | None) -> str:
    """Run the RAG search of the tool `search_official_responses`."""
    question = arguments.get("query") if arguments else None
    if not isinstance(question, str) or not question.strip():
        return json.dumps({"error": "invalid_query"})
    question = question.strip()[:MAX_QUERY_CHARACTERS]
    try:
        vector = embeddings.embed_question(question)
        chunks = rag_service.search_response(
            db,
            ctx.institution_id,
            ctx.group_id,
            question,
            vector,
            max_responses=config.search_max_passages(),
        )
    except Exception as exc:  # noqa: BLE001 - the search must never stop the answer
        # The Celery time limit is not a search failure: let the task see it.
        interrupt = llm.task_interrupt(exc)
        if interrupt is not None:
            raise interrupt from None
        db.rollback()
        logger.warning("The search tool failed with %s.", type(exc).__name__)
        return json.dumps({"error": "search_unavailable"})
    return _format_passages(chunks)


def _validate_replies(arguments: dict[str, Any] | None) -> list[str]:
    """1 to 4 non-blank strings of at most 160 characters, trimmed."""
    if arguments is None:
        raise _InvalidToolInput(
            'The arguments are not valid JSON. Send an object such as {"messages": ["Your text."]}, '
            "with every text between double quotes."
        )
    messages = arguments.get("messages")
    if not isinstance(messages, list) or not 1 <= len(messages) <= MAX_REPLY_MESSAGES:
        raise _InvalidToolInput(f"`messages` must be a list of 1 to {MAX_REPLY_MESSAGES} strings.")
    cleaned: list[str] = []
    for index, item in enumerate(messages, start=1):
        text = item.strip() if isinstance(item, str) else ""
        if not text:
            raise _InvalidToolInput(f"Message {index} is empty.")
        if len(text) > MAX_SMS_CHARACTERS:
            raise _InvalidToolInput(
                f"Message {index} has {len(text)} characters. "
                f"Rewrite it with at most {MAX_SMS_CHARACTERS}."
            )
        cleaned.append(text)
    return cleaned


def _validate_escalation(arguments: dict[str, Any] | None) -> tuple[str, str]:
    """The notes (cut to 500 characters) and the message to the user, which is required.

    The citizen must always learn that the question went to a person, and only the model knows the
    language to say it in, so a missing message is sent back to the model like any invalid call.
    """
    if arguments is None:
        raise _InvalidToolInput(
            'The arguments are not valid JSON. Send an object such as {"notes": "What the user '
            'needs."}, with every text between double quotes.'
        )
    notes = arguments.get("notes")
    notes = notes.strip() if isinstance(notes, str) else ""
    user_message = arguments.get("user_message")
    cleaned_message = user_message.strip() if isinstance(user_message, str) else ""
    if not cleaned_message:
        raise _InvalidToolInput(
            "`user_message` is required: write a short SMS, in the user's language, saying that "
            "the question was forwarded to a specialist."
        )
    if len(cleaned_message) > MAX_SMS_CHARACTERS:
        raise _InvalidToolInput(
            f"`user_message` has {len(cleaned_message)} characters. "
            f"Rewrite it with at most {MAX_SMS_CHARACTERS}."
        )
    return notes[:MAX_NOTES_CHARACTERS] or "No notes were given.", cleaned_message


# --------------------------------------------------------------------------- the loop


def _finish(outcome: QueryOutcome, messages: list[dict[str, Any]], **fields: Any) -> QueryResult:
    # The system prompt is internal, so the transcript starts after it.
    return QueryResult(outcome=outcome, messages=messages[1:], **fields)


def _escalated(
    messages: list[dict[str, Any]], note: str, user_message: str | None = None
) -> QueryResult:
    return _finish(
        QueryOutcome.ESCALATED,
        messages,
        replies=[],
        user_message=user_message,
        escalation_note=note,
    )


def process_llm_responses(
    db: Session,
    ctx: QueryContext,
    model: model_service.ResolvedModel,
    messages: list[dict[str, Any]],
) -> QueryResult:
    """Call the LLM until it decides. `messages` starts with the system message.

    At most `AI_MAX_ROUNDS` calls. A search is answered and the loop goes on. The first valid
    `respond_to_user` or `scale_to_specialist` ends it, and later calls of the same turn are
    ignored. Silence is the explicit tool `stay_silent`. A turn with plain text and no tool call is
    never read as silence: a weak model often writes its answer as plain text, so the model is
    told that only the tools reach the user and gets another turn. An invalid call or a plain
    text turn counts as an invalid attempt, up to `MAX_INVALID_ATTEMPTS`, and the last one
    escalates.
    """
    invalid_attempts = 0
    for _ in range(config.max_rounds()):
        # End the read transaction so no connection is held while the LLM works.
        db.rollback()
        try:
            result = llm.chat(
                model_name=model.model_name,
                api_key=model.api_key,
                base_url=model.base_url,
                messages=messages,
                tools=TOOLS,
            )
        except llm.LLMError as exc:
            return _finish(QueryOutcome.UNAVAILABLE, messages, reason=exc.message)
        messages.append(result.assistant_message())
        if not result.tool_calls:
            invalid_attempts += 1
            if invalid_attempts >= MAX_INVALID_ATTEMPTS:
                return _escalated(messages, INVALID_REPLY_NOTE)
            messages.append({"role": "user", "content": PLAIN_TEXT_NOTICE})
            continue
        for call in result.tool_calls:
            arguments = _parse_arguments(call.arguments)
            if call.name == SEARCH_TOOL_NAME:
                messages.append(_tool_message(call.id, _search(db, ctx, arguments)))
                continue
            if call.name == SILENT_TOOL_NAME:
                reason = arguments.get("reason") if arguments else None
                messages.append(_tool_message(call.id, "Done."))
                return _finish(
                    QueryOutcome.SILENT,
                    messages,
                    reason=reason.strip()[:MAX_SILENT_REASON_CHARACTERS]
                    if isinstance(reason, str) and reason.strip()
                    else None,
                )
            if call.name not in {RESPOND_TOOL_NAME, ESCALATE_TOOL_NAME}:
                messages.append(_tool_message(call.id, json.dumps({"error": "unknown_tool"})))
                continue
            try:
                if call.name == RESPOND_TOOL_NAME:
                    replies = _validate_replies(arguments)
                else:
                    notes, user_message = _validate_escalation(arguments)
            except _InvalidToolInput as exc:
                invalid_attempts += 1
                messages.append(_tool_message(call.id, exc.message))
                if invalid_attempts >= MAX_INVALID_ATTEMPTS:
                    return _escalated(messages, INVALID_REPLY_NOTE)
                continue
            messages.append(_tool_message(call.id, "Done."))
            if call.name == RESPOND_TOOL_NAME:
                return _finish(QueryOutcome.REPLIED, messages, replies=replies)
            return _escalated(messages, notes, user_message)
    return _escalated(messages, NO_ANSWER_NOTE)


def run_query(
    db: Session,
    institution_id: uuid.UUID,
    group_id: Any,
    phone: str,
    query: str,
    before_message_id: uuid.UUID | None = None,
) -> QueryResult:
    """Build the context of the conversation, resolve the model and let the LLM decide.

    Writes nothing and sends nothing. Raises `InvalidQueryError` for a bad question or number and
    the messaging errors of `get_history` (an unknown group). A missing or unusable model, or a
    failing LLM, is an `UNAVAILABLE` outcome and not an exception.
    """
    query = (query or "").strip()
    if not query:
        raise model_service.InvalidQueryError("Query must not be blank.")
    if len(query) > MAX_QUERY_CHARACTERS:
        raise model_service.InvalidQueryError(
            f"Query must not exceed {MAX_QUERY_CHARACTERS} characters."
        )
    phone = (phone or "").strip()
    if not messaging_service.PHONE_PATTERN.match(phone):
        raise model_service.InvalidQueryError("Destination number must be in E.164 format.")
    history = messaging_service.get_history(
        db,
        institution_id,
        group_id,
        phone,
        before_message_id=before_message_id,
        limit=config.history_messages(),
    )
    messages = process_history(history, query)
    try:
        model = model_service.get_ai_provider(db, institution_id)
    except (model_service.NoAIModelError, model_service.AIModelUnavailableError) as exc:
        return _finish(QueryOutcome.UNAVAILABLE, messages, reason=exc.message)
    ctx = QueryContext(
        institution_id=institution_id, group_id=uuid.UUID(str(group_id)), phone=phone
    )
    return process_llm_responses(db, ctx, model, messages)
