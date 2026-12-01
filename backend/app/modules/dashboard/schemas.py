"""Pydantic schemas of the dashboard module (see `.kiro/specs/dashboard-overview`).

The summary has two shapes, told apart by `scope`: the numbers of one institution (an `admin` or
an `operator`) and the numbers of the whole platform (an `admin_major`).
"""
from typing import Annotated, Literal

from pydantic import BaseModel, Field


class ConversationCounts(BaseModel):
    """Status belongs to the conversation, so these count conversations and not messages."""

    solved_this_year: int
    unsolved_this_year: int
    # Every conversation that is UNSOLVED now, from any year: what waits for a person.
    awaiting_attention: int


class ActivityCounts(BaseModel):
    active: int
    inactive: int


class MonthlyMessages(BaseModel):
    """Twelve values, January first. A month that has not started yet is `null`, not 0."""

    received: list[int | None]
    sent: list[int | None]
    failed: list[int | None]


class InstitutionSummary(BaseModel):
    scope: Literal["institution"] = "institution"
    year: int
    conversations: ConversationCounts
    groups: ActivityCounts
    contacts: ActivityCounts
    messages: MonthlyMessages
    documents: int


class InstitutionStatusCounts(BaseModel):
    pending: int
    approved: int
    rejected: int
    suspended: int


class MessageTotals(BaseModel):
    received: int
    sent: int
    failed: int


class PlatformSummary(BaseModel):
    scope: Literal["platform"] = "platform"
    institutions: InstitutionStatusCounts
    contacts_total: int
    groups_total: int
    messages: MessageTotals


DashboardData = Annotated[InstitutionSummary | PlatformSummary, Field(discriminator="scope")]


class DashboardResponse(BaseModel):
    """The Kiola envelope with the summary in `data`."""

    success: bool
    message: str
    local: str
    data: DashboardData | None = None
