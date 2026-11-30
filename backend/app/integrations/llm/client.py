"""Client of any OpenAI-compatible Chat Completions API (Requirement 7 of the ai-infra spec).

One SDK client is built per call, because every institution has its own key and URL. Failures are
mapped to three exceptions with fixed messages: nothing the SDK or the provider says (which may
contain the key, the URL or the request) is ever copied into an exception or a log.
"""

import logging
import os
from dataclasses import dataclass, field
from typing import Any

import httpx
import openai
from celery.exceptions import SoftTimeLimitExceeded

from app.integrations.llm import urls

logger = logging.getLogger(__name__)


class LLMError(Exception):
    """Base of the client errors. `message` is fixed text, safe to log and to return."""

    message = "The AI model failed."

    def __init__(self) -> None:
        super().__init__(self.message)


class LLMAuthError(LLMError):
    message = "The AI model rejected the API key."


class LLMTimeoutError(LLMError):
    message = "The AI model took too long to answer."


class LLMUnavailableError(LLMError):
    message = "The AI model is unavailable."


class LLMRateLimitError(LLMUnavailableError):
    """HTTP 429: the account or the model is over its quota or its concurrency limit."""

    message = "The AI model is rate limited. Try again in a moment."


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments: str  # raw JSON text, parsed by the caller


@dataclass(frozen=True)
class ChatResult:
    """The assistant message of one completion."""

    content: str | None
    tool_calls: list[ToolCall] = field(default_factory=list)

    def assistant_message(self) -> dict[str, Any]:
        """The message in the OpenAI format, to append to the conversation."""
        message: dict[str, Any] = {"role": "assistant", "content": self.content}
        if self.tool_calls:
            message["tool_calls"] = [
                {
                    "id": call.id,
                    "type": "function",
                    "function": {"name": call.name, "arguments": call.arguments},
                }
                for call in self.tool_calls
            ]
        return message


def task_interrupt(exc: BaseException) -> SoftTimeLimitExceeded | None:
    """The Celery soft time limit in `exc` or in its causes, else None.

    The limit arrives as an exception at any point of the running code. The SDK may wrap it in a
    connection error and retry, and a `catch` that treats it as a model failure would hide it, so
    the task would run on until the hard limit kills the process.
    """
    seen: set[int] = set()
    current: BaseException | None = exc
    while current is not None and id(current) not in seen:
        if isinstance(current, SoftTimeLimitExceeded):
            return current
        seen.add(id(current))
        current = current.__cause__ or current.__context__
    return None


def timeout_seconds() -> float:
    try:
        value = float(os.getenv("AI_REQUEST_TIMEOUT_SECONDS", "90"))
    except ValueError:
        return 90.0
    return value if value > 0 else 90.0


def chat(
    *,
    model_name: str,
    api_key: str,
    base_url: str | None,
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]],
) -> ChatResult:
    """Run one Chat Completions call. Raises only `LLMError` subclasses."""
    url = base_url or urls.DEFAULT_BASE_URL
    try:
        urls.ensure_safe_url(url)
    except urls.UnsafeBaseURLError as exc:
        # The message is fixed text and safe to log: it never holds the key or the address.
        logger.warning("The LLM URL was refused: %s", exc.message)
        raise LLMUnavailableError() from None
    timeout = timeout_seconds()
    client = openai.OpenAI(
        api_key=api_key,
        base_url=url,
        timeout=timeout,
        max_retries=1,
        http_client=httpx.Client(follow_redirects=False, timeout=timeout),
    )
    try:
        response = client.chat.completions.create(
            model=model_name, messages=messages, tools=tools, tool_choice="auto"
        )
    except (openai.AuthenticationError, openai.PermissionDeniedError):
        raise LLMAuthError() from None
    except openai.APITimeoutError:
        raise LLMTimeoutError() from None
    except openai.RateLimitError:
        logger.warning("The LLM call was rate limited (HTTP 429).")
        raise LLMRateLimitError() from None
    except Exception as exc:  # noqa: BLE001 - the SDK has many error types; none may leak text
        interrupt = task_interrupt(exc)
        if interrupt is not None:
            # The Celery time limit is not an LLM failure: the task has to see it and stop.
            raise interrupt from None
        logger.warning("The LLM call failed with %s.", type(exc).__name__)
        raise LLMUnavailableError() from None
    finally:
        client.close()
    if not response.choices:
        logger.warning("The LLM returned no choices.")
        raise LLMUnavailableError()
    message = response.choices[0].message
    calls = [
        ToolCall(id=call.id, name=call.function.name, arguments=call.function.arguments or "")
        for call in (message.tool_calls or [])
        if getattr(call, "function", None) is not None
    ]
    return ChatResult(content=message.content, tool_calls=calls)
