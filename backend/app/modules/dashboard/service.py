"""The numbers of the dashboard. Reads only, writes nothing.

Every figure is a conditional aggregate (`count(*) FILTER (WHERE ...)`), so each table is read once
whatever the number of rows, and nothing is read row by row. An institution takes five statements
and the platform four.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import and_, func, literal_column, not_, select
from sqlalchemy.orm import Session

from app.modules.dashboard.schemas import (
    ActivityCounts,
    ConversationCounts,
    InstitutionStatusCounts,
    InstitutionSummary,
    MessageTotals,
    MonthlyMessages,
    PlatformSummary,
)
from app.modules.institutions.enums import InstitutionStatus
from app.modules.institutions.models import Institution
from app.modules.messaging.enums import (
    ConversationStatus,
    DeliveryStatus,
    GroupStatus,
    MessageDirection,
)
from app.modules.messaging.models import Contact, Conversation, Group, Message
from app.modules.rag_infra.enums import DocumentStatus
from app.modules.rag_infra.models import Document

MONTHS = 12
# Outbound messages that the provider accepted. PENDING ones are not sent yet, so they count as
# neither sent nor failed.
_SENT_STATUSES = (DeliveryStatus.SENT, DeliveryStatus.DELIVERED)


def _year_bounds(now: datetime) -> tuple[datetime, datetime]:
    """The first instant of the year of `now` and of the next one, in UTC."""
    return (
        datetime(now.year, 1, 1, tzinfo=UTC),
        datetime(now.year + 1, 1, 1, tzinfo=UTC),
    )


def _received():
    return Message.direction == MessageDirection.INBOUND


def _sent():
    return and_(
        Message.direction == MessageDirection.OUTBOUND, Message.delivery_status.in_(_SENT_STATUSES)
    )


def _failed():
    return Message.delivery_status == DeliveryStatus.FAILED


def institution_summary(
    db: Session, institution_id: uuid.UUID, now: datetime | None = None
) -> InstitutionSummary:
    """The numbers of one institution. `now` fixes the date for the tests."""
    now = now or datetime.now(UTC)
    year_start, next_year = _year_bounds(now)

    # 1. Conversations, by status. "This year" is the year of the last message.
    in_year = and_(
        Conversation.last_message_at >= year_start, Conversation.last_message_at < next_year
    )
    solved, unsolved, awaiting = db.execute(
        select(
            func.count().filter(and_(Conversation.status == ConversationStatus.SOLVED, in_year)),
            func.count().filter(and_(Conversation.status == ConversationStatus.UNSOLVED, in_year)),
            func.count().filter(Conversation.status == ConversationStatus.UNSOLVED),
        ).where(Conversation.institution_id == institution_id)
    ).one()

    # 2. Groups.
    groups_active, groups_inactive = db.execute(
        select(
            func.count().filter(Group.status == GroupStatus.ACTIVE),
            func.count().filter(Group.status != GroupStatus.ACTIVE),
        ).where(Group.institution_id == institution_id)
    ).one()

    # 3. Contacts. A contact that opted out (STOP) cannot be reached, so it is inactive.
    reachable = and_(Contact.is_active.is_(True), Contact.opted_out_at.is_(None))
    contacts_active, contacts_inactive = db.execute(
        select(
            func.count().filter(reachable),
            func.count().filter(not_(reachable)),
        ).where(Contact.institution_id == institution_id)
    ).one()

    # 4. Messages by month of this year (UTC). The zone is written into the SQL, not bound, so
    # the expression of the SELECT and the one of the GROUP BY are the same text.
    month = func.date_part("month", func.timezone(literal_column("'UTC'"), Message.created_at))
    rows = db.execute(
        select(
            month.label("month"),
            func.count().filter(_received()),
            func.count().filter(_sent()),
            func.count().filter(_failed()),
        )
        .join(Conversation, Conversation.id == Message.conversation_id)
        .where(
            Conversation.institution_id == institution_id,
            Message.created_at >= year_start,
            Message.created_at < next_year,
        )
        .group_by(month)
    ).all()
    by_month = {int(row[0]): row[1:] for row in rows}

    def series(position: int) -> list[int | None]:
        # A month that has not started is None, so a line stops at the current month.
        return [
            None
            if number > now.month
            else (by_month[number][position] if number in by_month else 0)
            for number in range(1, MONTHS + 1)
        ]

    # 5. Documents. A document that failed to process is unusable, so it does not count.
    documents = db.scalar(
        select(func.count()).where(
            Document.institution_id == institution_id, Document.status != DocumentStatus.FAILED
        )
    )

    return InstitutionSummary(
        year=now.year,
        conversations=ConversationCounts(
            solved_this_year=solved, unsolved_this_year=unsolved, awaiting_attention=awaiting
        ),
        groups=ActivityCounts(active=groups_active, inactive=groups_inactive),
        contacts=ActivityCounts(active=contacts_active, inactive=contacts_inactive),
        messages=MonthlyMessages(received=series(0), sent=series(1), failed=series(2)),
        documents=documents or 0,
    )


def platform_summary(db: Session) -> PlatformSummary:
    """The numbers of the whole platform: every institution, from the start."""
    # 1. Institutions by status. The four states are present even when 0.
    counted = dict(
        db.execute(select(Institution.status, func.count()).group_by(Institution.status)).all()
    )

    def institutions(status: InstitutionStatus) -> int:
        return counted.get(status, 0)

    # 2. Contacts and groups, in one statement.
    contacts_total, groups_total = db.execute(
        select(
            select(func.count()).select_from(Contact).scalar_subquery(),
            select(func.count()).select_from(Group).scalar_subquery(),
        )
    ).one()

    # 3. Messages, all of them.
    received, sent, failed = db.execute(
        select(
            func.count().filter(_received()),
            func.count().filter(_sent()),
            func.count().filter(_failed()),
        ).select_from(Message)
    ).one()

    return PlatformSummary(
        institutions=InstitutionStatusCounts(
            pending=institutions(InstitutionStatus.PENDING),
            approved=institutions(InstitutionStatus.APPROVED),
            rejected=institutions(InstitutionStatus.REJECTED),
            suspended=institutions(InstitutionStatus.SUSPENDED),
        ),
        contacts_total=contacts_total,
        groups_total=groups_total,
        messages=MessageTotals(received=received, sent=sent, failed=failed),
    )
