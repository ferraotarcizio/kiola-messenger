"""`messaging.service.get_history`: initial message, roles, limits and tenant isolation."""

import uuid

import pytest

from app.modules.messaging import service
from app.modules.messaging.enums import MessageDirection, SenderType
from tests.ai_factory import (
    add_message,
    make_broadcast,
    make_contact,
    make_conversation,
    make_tenant,
    setup_chat,
)

IN = MessageDirection.INBOUND
OUT = MessageDirection.OUTBOUND


def _turns(history):
    return [(turn.role, turn.content) for turn in history.turns]


def test_the_initial_message_is_the_latest_broadcast_and_is_not_repeated(db_session):
    chat = setup_chat(db_session)
    old = make_broadcast(db_session, chat.tenant, "Old campaign")
    new = make_broadcast(db_session, chat.tenant, "New campaign")
    add_message(db_session, chat.conversation, OUT, "Old campaign", minutes=0, broadcast=old)
    add_message(db_session, chat.conversation, IN, "What is it?", minutes=1)
    add_message(db_session, chat.conversation, OUT, "New campaign", minutes=2, broadcast=new)
    add_message(db_session, chat.conversation, IN, "And dates?", minutes=3)
    history = service.get_history(db_session, chat.institution_id, chat.group.id, chat.phone)
    assert history.group_title == "Malaria Campaign"
    assert history.initial_message == "New campaign"
    assert _turns(history) == [
        ("assistant", "Old campaign"),
        ("user", "What is it?"),
        ("user", "And dates?"),
    ]


def test_inbound_is_user_and_outbound_from_ai_or_a_person_is_assistant(db_session):
    chat = setup_chat(db_session)
    add_message(db_session, chat.conversation, IN, "Question", minutes=1)
    add_message(
        db_session, chat.conversation, OUT, "AI answer", minutes=2, sender_type=SenderType.AI
    )
    add_message(
        db_session,
        chat.conversation,
        OUT,
        "Operator answer",
        minutes=3,
        sender_type=SenderType.PERSON,
        sender_user_id=chat.tenant.user.id,
    )
    history = service.get_history(db_session, chat.institution_id, chat.group.id, chat.phone)
    assert history.initial_message is None
    assert _turns(history) == [
        ("user", "Question"),
        ("assistant", "AI answer"),
        ("assistant", "Operator answer"),
    ]


def test_before_message_id_leaves_out_that_message_and_the_later_ones(db_session):
    chat = setup_chat(db_session)
    add_message(db_session, chat.conversation, IN, "one", minutes=1)
    add_message(db_session, chat.conversation, OUT, "two", minutes=2)
    current = add_message(db_session, chat.conversation, IN, "three", minutes=3)
    add_message(db_session, chat.conversation, IN, "four", minutes=4)
    history = service.get_history(
        db_session, chat.institution_id, chat.group.id, chat.phone, before_message_id=current.id
    )
    assert _turns(history) == [("user", "one"), ("assistant", "two")]


def test_a_broadcast_after_the_cut_is_not_the_initial_message(db_session):
    chat = setup_chat(db_session)
    early = make_broadcast(db_session, chat.tenant, "Early")
    late = make_broadcast(db_session, chat.tenant, "Late")
    add_message(db_session, chat.conversation, OUT, "Early", minutes=0, broadcast=early)
    current = add_message(db_session, chat.conversation, IN, "question", minutes=1)
    add_message(db_session, chat.conversation, OUT, "Late", minutes=2, broadcast=late)
    history = service.get_history(
        db_session, chat.institution_id, chat.group.id, chat.phone, before_message_id=current.id
    )
    assert history.initial_message == "Early"


def test_only_the_last_messages_are_returned_in_order(db_session):
    chat = setup_chat(db_session)
    for index in range(1, 8):
        add_message(db_session, chat.conversation, IN, f"m{index}", minutes=index)
    history = service.get_history(
        db_session, chat.institution_id, chat.group.id, chat.phone, limit=3
    )
    assert [turn.content for turn in history.turns] == ["m5", "m6", "m7"]


def test_no_conversation_gives_the_title_and_no_turns(db_session):
    tenant = make_tenant(db_session)
    history = service.get_history(
        db_session, tenant.institution.id, tenant.group.id, "+258849999999"
    )
    assert (history.group_title, history.initial_message, history.turns) == ("Group A", None, [])


def test_a_group_of_another_institution_is_not_found(db_session):
    chat = setup_chat(db_session)
    other = make_tenant(db_session)
    with pytest.raises(service.GroupNotFoundError):
        service.get_history(db_session, other.institution.id, chat.group.id, chat.phone)
    with pytest.raises(service.GroupNotFoundError):
        service.get_history(db_session, chat.institution_id, "not-a-uuid", chat.phone)
    with pytest.raises(service.GroupNotFoundError):
        service.get_history(db_session, chat.institution_id, uuid.uuid4(), chat.phone)


def test_the_same_phone_in_another_institution_never_leaks(db_session):
    chat = setup_chat(db_session)
    add_message(db_session, chat.conversation, IN, "private to the first", minutes=1)
    other = make_tenant(db_session)
    other_contact = make_contact(db_session, other, chat.phone)
    other_conversation = make_conversation(db_session, other, other_contact)
    add_message(db_session, other_conversation, IN, "private to the other", minutes=1)
    history = service.get_history(db_session, other.institution.id, other.group.id, chat.phone)
    assert _turns(history) == [("user", "private to the other")]


def test_history_uses_at_most_three_statements(db_session, statement_counter):
    chat = setup_chat(db_session)
    broadcast = make_broadcast(db_session, chat.tenant, "Start")
    add_message(db_session, chat.conversation, OUT, "Start", minutes=0, broadcast=broadcast)
    current = add_message(db_session, chat.conversation, IN, "q", minutes=1)
    ids = (chat.institution_id, chat.group.id, chat.phone, current.id)
    statement_counter.reset()
    service.get_history(db_session, ids[0], ids[1], ids[2], before_message_id=ids[3])
    assert statement_counter.count <= 3, statement_counter.statements
