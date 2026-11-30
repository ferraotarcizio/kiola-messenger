"""Python enums for the ai_infra module."""
import enum


class QueryOutcome(str, enum.Enum):
    """The decision of one query (see Requirement 10 of the ai-infra spec)."""

    REPLIED = "replied"
    ESCALATED = "escalated"
    SILENT = "silent"
    UNAVAILABLE = "unavailable"
