"""The dashboard numbers: scope, year and month limits, the definitions, and the statement count."""
from datetime import UTC, datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.core.security import create_access_token
from app.main import app
from app.modules.dashboard import service
from app.modules.institutions.enums import InstitutionStatus
from app.modules.messaging.enums import (
    ConversationStatus,
    DeliveryStatus,
    GroupStatus,
    MessageDirection,
)
from app.modules.rag_infra.enums import DocumentStatus
from tests.ai_factory import add_message, make_contact, make_conversation
from tests.rag_factory import make_document, make_tenant

IN = MessageDirection.INBOUND
OUT = MessageDirection.OUTBOUND
NOW = datetime(2026, 3, 20, 12, 0, tzinfo=UTC)
BASE = "/api/v1/dashboard/summary"


def utc(year, month, day, hour=0, minute=0, second=0):
    return datetime(year, month, day, hour, minute, second, tzinfo=UTC)


def make_chat(db, tenant, phone, status, last_message_at, *, active=True, opted_out=False):
    """A contact of the first group of the tenant with its conversation."""
    contact = make_contact(db, tenant, phone)
    contact.is_active = active
    if opted_out:
        contact.opted_out_at = utc(2026, 1, 5)
    db.commit()
    conversation = make_conversation(db, tenant, contact, status)
    conversation.last_message_at = last_message_at
    db.commit()
    return SimpleNamespace(contact=contact, conversation=conversation)


def add(db, chat, direction, created_at, status=None):
    message = add_message(db, chat.conversation, direction, "x", created_at=created_at)
    if status is not None:
        message.delivery_status = status
        db.commit()
    return message


@pytest.fixture
def populated(db_session):
    """An institution with every case that matters, and a second one that must never leak in."""
    db = db_session
    tenant = make_tenant(db, ("Active group", "Inactive group"))
    tenant.groups[1].status = GroupStatus.INACTIVE
    db.commit()

    solved = ConversationStatus.SOLVED
    unsolved = ConversationStatus.UNSOLVED
    chats = [
        # SOLVED this year, SOLVED on the last second of last year, UNSOLVED on the first second of
        # this year, UNSOLVED of last year, SOLVED this year.
        make_chat(db, tenant, "+258840000001", solved, utc(2026, 2, 1)),
        make_chat(db, tenant, "+258840000002", solved, utc(2025, 12, 31, 23, 59, 59), active=False),
        make_chat(db, tenant, "+258840000003", unsolved, utc(2026, 1, 1), opted_out=True),
        make_chat(db, tenant, "+258840000004", unsolved, utc(2025, 6, 1)),
        make_chat(db, tenant, "+258840000005", solved, utc(2026, 3, 10)),
    ]
    first = chats[0]
    # January: 2 received (the 15th and the first second of the year), 1 delivered.
    add(db, first, IN, utc(2026, 1, 15))
    add(db, first, IN, utc(2026, 1, 1, 0, 0, 0))
    add(db, first, OUT, utc(2026, 1, 20), DeliveryStatus.DELIVERED)
    # 23:30 at UTC-2 is 01:30 of 1 February in UTC, so it is a February message.
    add(db, first, IN, datetime(2026, 1, 31, 23, 30, tzinfo=timezone(timedelta(hours=-2))))
    # March: 1 received, 1 sent, 1 failed, and 1 pending that counts for nothing.
    add(db, first, IN, utc(2026, 3, 2))
    add(db, first, OUT, utc(2026, 3, 5), DeliveryStatus.SENT)
    add(db, first, OUT, utc(2026, 3, 6), DeliveryStatus.FAILED)
    add(db, first, OUT, utc(2026, 3, 7), DeliveryStatus.PENDING)
    # Outside the year: the last second of last year and the first of the next one.
    add(db, first, IN, utc(2025, 12, 31, 23, 59, 59))
    add(db, first, IN, utc(2027, 1, 1))

    make_document(db, tenant, status=DocumentStatus.READY)
    make_document(db, tenant, status=DocumentStatus.PENDING)
    make_document(db, tenant, status=DocumentStatus.FAILED)

    other = make_tenant(db, ("Other group",))
    stranger = make_chat(db, other, "+258840000099", ConversationStatus.UNSOLVED, utc(2026, 3, 1))
    add(db, stranger, IN, utc(2026, 3, 1))
    add(db, stranger, OUT, utc(2026, 3, 2), DeliveryStatus.FAILED)
    make_document(db, other, status=DocumentStatus.READY)
    return SimpleNamespace(tenant=tenant, other=other, institution_id=tenant.institution.id)


# --------------------------------------------------------------------------- institution


def test_conversations_are_counted_by_status_in_the_year_of_their_last_message(db_session, populated):
    summary = service.institution_summary(db_session, populated.institution_id, NOW)
    assert summary.scope == "institution"
    assert summary.year == 2026
    assert summary.conversations.solved_this_year == 2
    assert summary.conversations.unsolved_this_year == 1
    # Both UNSOLVED conversations wait for a person, from this year or from last year.
    assert summary.conversations.awaiting_attention == 2


def test_the_limits_of_the_year_are_the_first_and_last_second_in_utc(db_session, populated):
    # The SOLVED one of 31 December 23:59:59 is last year, and the UNSOLVED one of 1 January
    # 00:00:00 is this year: the counts above only add up if both limits are right.
    summary = service.institution_summary(db_session, populated.institution_id, utc(2026, 12, 31, 23, 59))
    assert summary.conversations.solved_this_year == 2
    in_next_year = service.institution_summary(db_session, populated.institution_id, utc(2027, 1, 1))
    assert in_next_year.conversations.solved_this_year == 0
    assert in_next_year.conversations.unsolved_this_year == 0
    assert in_next_year.conversations.awaiting_attention == 2


def test_groups_and_contacts_are_split_into_active_and_inactive(db_session, populated):
    summary = service.institution_summary(db_session, populated.institution_id, NOW)
    assert (summary.groups.active, summary.groups.inactive) == (1, 1)
    # Three can be reached. One is inactive and one opted out (STOP), and both count as inactive.
    assert (summary.contacts.active, summary.contacts.inactive) == (3, 2)


def test_messages_are_counted_by_month_of_the_year_in_utc(db_session, populated):
    summary = service.institution_summary(db_session, populated.institution_id, NOW)
    assert summary.messages.received[:3] == [2, 1, 1]
    assert summary.messages.sent[:3] == [1, 0, 1]
    assert summary.messages.failed[:3] == [0, 0, 1]


def test_a_pending_message_counts_as_neither_sent_nor_failed(db_session, populated):
    summary = service.institution_summary(db_session, populated.institution_id, NOW)
    assert sum(value or 0 for value in summary.messages.sent) == 2
    assert sum(value or 0 for value in summary.messages.failed) == 1


def test_months_that_have_not_started_are_null_and_the_others_are_numbers(db_session, populated):
    summary = service.institution_summary(db_session, populated.institution_id, NOW)
    for series in (summary.messages.received, summary.messages.sent, summary.messages.failed):
        assert len(series) == 12
        assert all(value is None for value in series[3:])
        assert all(isinstance(value, int) for value in series[:3])


def test_a_month_that_started_and_has_no_message_is_zero(db_session, populated):
    summary = service.institution_summary(db_session, populated.institution_id, utc(2026, 6, 1))
    assert summary.messages.received[:6] == [2, 1, 1, 0, 0, 0]
    assert summary.messages.received[6:] == [None] * 6


def test_documents_that_failed_are_not_counted(db_session, populated):
    assert service.institution_summary(db_session, populated.institution_id, NOW).documents == 2


def test_nothing_of_another_institution_is_counted(db_session, populated):
    mine = service.institution_summary(db_session, populated.institution_id, NOW)
    theirs = service.institution_summary(db_session, populated.other.institution.id, NOW)
    assert (theirs.conversations.awaiting_attention, theirs.documents) == (1, 1)
    assert sum(value or 0 for value in theirs.messages.received) == 1
    assert sum(value or 0 for value in theirs.messages.failed) == 1
    assert mine.conversations.awaiting_attention == 2
    assert (mine.groups.active + mine.groups.inactive) == 2


def test_an_institution_with_nothing_has_zeros_and_no_error(db_session):
    tenant = make_tenant(db_session, ("Empty",))
    summary = service.institution_summary(db_session, tenant.institution.id, NOW)
    assert summary.conversations.awaiting_attention == 0
    assert summary.documents == 0
    assert (summary.contacts.active, summary.contacts.inactive) == (0, 0)
    assert summary.messages.received[:3] == [0, 0, 0]


def test_the_institution_summary_takes_five_statements_at_most(db_session, populated, statement_counter):
    institution_id = populated.institution_id
    statement_counter.reset()
    service.institution_summary(db_session, institution_id, NOW)
    assert statement_counter.count <= 5, statement_counter.statements


# --------------------------------------------------------------------------- platform


@pytest.fixture
def platform(db_session):
    """Five institutions in four states, with a conversation and messages in two of them."""
    db = db_session
    tenants = [make_tenant(db, (f"Group {index}",)) for index in range(5)]
    states = [
        InstitutionStatus.PENDING,
        InstitutionStatus.APPROVED,
        InstitutionStatus.APPROVED,
        InstitutionStatus.REJECTED,
        InstitutionStatus.SUSPENDED,
    ]
    for tenant, state in zip(tenants, states, strict=True):
        tenant.institution.status = state
    db.commit()
    first = make_chat(db, tenants[0], "+258840000011", ConversationStatus.SOLVED, utc(2026, 1, 1))
    second = make_chat(db, tenants[1], "+258840000012", ConversationStatus.SOLVED, utc(2026, 1, 1))
    make_chat(db, tenants[1], "+258840000013", ConversationStatus.SOLVED, utc(2026, 1, 1))
    add(db, first, IN, utc(2025, 5, 1))
    add(db, first, OUT, utc(2026, 1, 2), DeliveryStatus.DELIVERED)
    add(db, second, IN, utc(2026, 2, 1))
    add(db, second, OUT, utc(2026, 2, 2), DeliveryStatus.FAILED)
    add(db, second, OUT, utc(2026, 2, 3), DeliveryStatus.PENDING)
    return tenants


def test_institutions_are_counted_by_all_four_states(db_session, platform):
    summary = service.platform_summary(db_session)
    assert summary.scope == "platform"
    states = summary.institutions
    assert (states.pending, states.approved, states.rejected, states.suspended) == (1, 2, 1, 1)


def test_the_four_states_are_present_even_when_zero(db_session):
    states = service.platform_summary(db_session).institutions
    assert (states.pending, states.approved, states.rejected, states.suspended) == (0, 0, 0, 0)


def test_contacts_and_groups_are_counted_across_every_institution(db_session, platform):
    summary = service.platform_summary(db_session)
    assert summary.groups_total == 5
    assert summary.contacts_total == 3


def test_platform_messages_cover_every_institution_and_every_year(db_session, platform):
    messages = service.platform_summary(db_session).messages
    # The inbound of 2025 counts too: the platform totals have no year.
    assert (messages.received, messages.sent, messages.failed) == (2, 1, 1)


def test_the_platform_summary_takes_four_statements_at_most(db_session, platform, statement_counter):
    statement_counter.reset()
    service.platform_summary(db_session)
    assert statement_counter.count <= 4, statement_counter.statements


# --------------------------------------------------------------------------- route


@pytest.fixture
def client(api_db_override):
    return TestClient(app)


def headers(tenant, role="admin"):
    details = {"id": str(tenant.institution.id)} if role != "admin_major" else None
    token = create_access_token(
        {
            "user_id": str(tenant.user.id),
            "name": "Test",
            "role": role,
            "type": "normal",
            "institution_details": details,
        },
        30,
    )
    return {"Authorization": f"Bearer {token}"}


def test_an_admin_and_an_operator_get_the_numbers_of_their_institution(client, db_session, populated):
    for role in ("admin", "operator"):
        body = client.get(BASE, headers=headers(populated.tenant, role)).json()
        assert (body["success"], body["local"]) == (True, "dashboard_summary"), role
        assert body["data"]["scope"] == "institution"
        assert body["data"]["documents"] == 2
        assert body["data"]["conversations"]["awaiting_attention"] == 2


def test_the_institution_comes_from_the_token_and_not_from_the_request(client, db_session, populated):
    other_id = str(populated.other.institution.id)
    body = client.get(
        BASE, params={"institution_id": other_id}, headers=headers(populated.tenant)
    ).json()
    assert body["data"]["documents"] == 2
    own_view = client.get(BASE, headers=headers(populated.other)).json()
    assert own_view["data"]["documents"] == 1


def test_an_admin_major_gets_the_numbers_of_the_platform(client, db_session, populated):
    body = client.get(BASE, headers=headers(populated.tenant, "admin_major")).json()
    assert (body["success"], body["data"]["scope"]) == (True, "platform")
    assert set(body["data"]["institutions"]) == {"pending", "approved", "rejected", "suspended"}
    assert body["data"]["groups_total"] >= 3
    assert "documents" not in body["data"]


def test_future_months_travel_as_null(client, db_session, populated):
    body = client.get(BASE, headers=headers(populated.tenant)).json()
    received = body["data"]["messages"]["received"]
    assert len(received) == 12
    current_month = datetime.now(UTC).month
    assert all(value is None for value in received[current_month:])


def test_a_request_without_a_valid_token_or_with_another_role_is_refused(client, db_session, populated):
    assert client.get(BASE).status_code == 401
    assert client.get(BASE, headers={"Authorization": "Bearer nonsense"}).status_code == 401
    refused = client.get(BASE, headers=headers(populated.tenant, "citizen"))
    assert refused.status_code == 401
    assert refused.json()["detail"]["local"] == "permission"


def test_an_unexpected_error_names_only_the_exception_class(client, db_session, populated, monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("the database says password=hunter2")

    monkeypatch.setattr(service, "institution_summary", boom)
    response = client.get(BASE, headers=headers(populated.tenant))
    assert response.json() == {
        "success": False,
        "message": "Something went wrong: RuntimeError",
        "local": "dashboard_summary",
        "data": None,
    }
    assert "hunter2" not in response.text


def test_the_route_changes_nothing(client, db_session, populated):
    from sqlalchemy import func, select

    from app.modules.messaging.models import Conversation, Message

    def snapshot():
        return (
            db_session.scalar(select(func.count(Message.id))),
            db_session.scalar(select(func.count(Conversation.id))),
        )

    before = snapshot()
    client.get(BASE, headers=headers(populated.tenant))
    client.get(BASE, headers=headers(populated.tenant, "admin_major"))
    assert snapshot() == before
