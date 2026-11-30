"""Run-time settings of the AI answering (Requirements 7, 10 and 11 of the ai-infra spec).

Every value is read from the environment each time it is used, so a test can change it without
restarting anything. A malformed value falls back to the default.
"""
import os


def _int(name: str, default: int) -> int:
    try:
        value = int(os.getenv(name, str(default)))
    except ValueError:
        return default
    return value if value > 0 else default


def max_rounds() -> int:
    """Most LLM calls of one query."""
    return _int("AI_MAX_ROUNDS", 5)


def history_messages() -> int:
    """Most conversation turns sent to the LLM."""
    return _int("AI_HISTORY_MESSAGES", 10)


def max_age_minutes() -> int:
    """An inbound message older than this is escalated to a person without calling the LLM."""
    return _int("AI_MAX_AGE_MINUTES", 10)


def search_max_passages() -> int:
    """Most passages the search tool returns to the LLM."""
    return min(_int("AI_SEARCH_MAX_PASSAGES", 3), 10)
