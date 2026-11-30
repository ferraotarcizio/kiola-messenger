"""Answering real inbound SMS: skip rules, storing the decision, the task and the webhook hook."""

import json
import logging
from datetime import timedelta

import pytest
from celery.exceptions import SoftTimeLimitExceeded
from sqlalchemy import select

from app.core import crypto
from app.db.session import SessionLocal  # noqa: F401  (patched in the task tests)
from app.integrations.llm import client as llm
from app.integrations.llm import urls
from app.integrations.multi_providers.base import InboundMessage
from app.modules.ai_infra import answering
from app.modules.messaging import service
from app.modules.messaging.enums import (
    ConversationStatus,
    DeliveryStatus,
    GroupStatus,
    MessageDirection,
    SenderType,
)
from app.modules.messaging.models import Conversation, Message
from app.modules.providers import webhooks
from app.workers import ai_tasks
from app.workers.celery_app import celery_app
from tests.ai_factory import (
    SENDER_ADDRESS,
    add_message,
    make_model,
    new_encryption_key,
    setup_chat,
)
from tests.test_ai_infra_query import ScriptedLLM, call, respond, turn

IN = MessageDirection.INBOUND
OUT = MessageDirection.OUTBOUND


@pytest.fixture(autouse=True)
def _environment(monkeypatch):
    monkeypatch.setenv(crypto.KEY_ENV_VAR, new_encryption_key())
    monkeypatch.setattr(urls, "_resolve", lambda host, port: ["93.184.216.34"])


@pytest.fixture
def broker(monkeypatch):
    """Records the tasks sent to Celery instead of reaching Redis."""
    sent: list[dict] = []

    def send_task(name, args=None, kwargs=None, **options):
        sent.append({"name": name, "args": args, "kwargs": kwargs, **options})

    monkeypatch.setattr(celery_app, "send_task", send_task)
    return sent


@pytest.fixture
def script(monkeypatch):
    def install(*results):
        scripted = ScriptedLLM(*results)
        monkeypatch.setattr(llm, "chat", scripted)
        return scripted

    return install


@pytest.fixture
def chat(db_session):
    chat = setup_chat(db_session)
    make_model(db_session, chat.institution_id, chat.tenant.user.id)
    chat.inbound = add_message(
        db_session, chat.conversation, IN, "Quando é a vacinação?", minutes=1
    )
    chat.now = chat.inbound.created_at + timedelta(seconds=5)
    return chat


def answer(db, chat, message=None):
    return answering.answer_inbound_message(db, (message or chat.inbound).id, now=chat.now)


def ai_messages(db, chat):
    return list(
        db.scalars(
            select(Message)
            .where(Message.conversation_id == chat.conversation.id, Message.direction == OUT)
            .order_by(Message.created_at, Message.id)
        )
    )


def conversation_of(db, chat) -> Conversation:
    db.expire_all()
    return db.get(Conversation, chat.conversation.id)


# --------------------------------------------------------------------------- decisions


def test_a_reply_is_stored_as_ai_messages_in_order_and_one_send_is_queued(
    db_session, chat, script, broker
):
    script(turn(respond("Segunda-feira.", "No centro de saúde.", "Leve o cartão.")))
    assert answer(db_session, chat) == "replied"
    stored = ai_messages(db_session, chat)
    assert [m.body for m in stored] == ["Segunda-feira.", "No centro de saúde.", "Leve o cartão."]
    for message in stored:
        assert message.direction == OUT
        assert message.sender_type == SenderType.AI
        assert message.sender_user_id is None
        assert message.delivery_status == DeliveryStatus.PENDING
    assert conversation_of(db_session, chat).status == ConversationStatus.SOLVED
    sends = [task for task in broker if task["name"] == "send_pending_sms_task"]
    assert len(sends) == 1
    assert sends[0]["kwargs"]["message_ids"] == [str(m.id) for m in stored]


def test_the_last_message_time_follows_the_last_reply(db_session, chat, script, broker):
    script(turn(respond("Um.", "Dois.")))
    answer(db_session, chat)
    stored = ai_messages(db_session, chat)
    assert conversation_of(db_session, chat).last_message_at == stored[-1].created_at


def test_an_escalation_sets_unsolved_with_the_note_and_sends_the_user_message(
    db_session, chat, script, broker
):
    script(
        turn(
            call(
                "scale_to_specialist",
                {
                    "notes": "Asks about a rare condition.",
                    "user_message": "Um técnico vai contactá-lo.",
                },
            )
        )
    )
    assert answer(db_session, chat) == "escalated"
    conversation = conversation_of(db_session, chat)
    assert conversation.status == ConversationStatus.UNSOLVED
    assert conversation.escalation_note == "Asks about a rare condition."
    assert [m.body for m in ai_messages(db_session, chat)] == ["Um técnico vai contactá-lo."]
    assert len([t for t in broker if t["name"] == "send_pending_sms_task"]) == 1


def test_an_escalation_always_tells_the_citizen(db_session, chat, script, broker):
    script(
        turn(call("scale_to_specialist", {"notes": "Needs a doctor."})),
        turn(
            call(
                "scale_to_specialist",
                {"notes": "Needs a doctor.", "user_message": "Encaminhei a sua pergunta."},
                "call-2",
            )
        ),
    )
    assert answer(db_session, chat) == "escalated"
    assert [m.body for m in ai_messages(db_session, chat)] == ["Encaminhei a sua pergunta."]
    assert conversation_of(db_session, chat).status == ConversationStatus.UNSOLVED


def test_a_model_that_never_gives_the_message_is_escalated_without_sms(
    db_session, chat, script, broker
):
    script(*[turn(call("scale_to_specialist", {"notes": "n"}, f"c{i}")) for i in range(3)])
    assert answer(db_session, chat) == "escalated"
    assert ai_messages(db_session, chat) == []
    conversation = conversation_of(db_session, chat)
    assert (conversation.status, conversation.escalation_note) == (
        ConversationStatus.UNSOLVED,
        "AI reply was invalid.",
    )
    assert broker == []


def test_silence_changes_nothing(db_session, chat, script, broker):
    script(turn(call("stay_silent", {"reason": "A thank-you needs no answer."})))
    assert answer(db_session, chat) == "silent"
    assert ai_messages(db_session, chat) == []
    conversation = conversation_of(db_session, chat)
    assert (conversation.status, conversation.escalation_note) == (ConversationStatus.SOLVED, None)
    assert broker == []


def test_without_a_model_the_conversation_goes_to_a_person_with_the_reason(
    db_session, script, broker
):
    chat = setup_chat(db_session)
    chat.inbound = add_message(db_session, chat.conversation, IN, "Olá", minutes=1)
    chat.now = chat.inbound.created_at + timedelta(seconds=5)
    scripted = script()
    assert answer(db_session, chat) == "unavailable"
    conversation = conversation_of(db_session, chat)
    assert conversation.status == ConversationStatus.UNSOLVED
    assert conversation.escalation_note == "AI unavailable. No AI model is configured."
    assert ai_messages(db_session, chat) == []
    assert scripted.calls == []
    assert broker == []


def test_a_failing_llm_goes_to_a_person_without_a_secret_in_the_note(db_session, chat, script):
    script(llm.LLMAuthError())
    assert answer(db_session, chat) == "unavailable"
    note = conversation_of(db_session, chat).escalation_note
    assert note == "AI unavailable. The AI model rejected the API key."


# --------------------------------------------------------------------------- skip rules


def _opt_out(db, chat):
    chat.contact.opted_out_at = chat.inbound.created_at
    db.commit()


def _inactive_contact(db, chat):
    chat.contact.is_active = False
    db.commit()


def _inactive_group(db, chat):
    chat.group.status = GroupStatus.INACTIVE
    db.commit()


def _unsolved(db, chat):
    db.get(Conversation, chat.conversation.id).status = ConversationStatus.UNSOLVED
    db.commit()


def _later_inbound(db, chat):
    add_message(db, chat.conversation, IN, "Still waiting", minutes=2)


def _already_answered(db, chat):
    add_message(db, chat.conversation, OUT, "A person answered", minutes=2)


@pytest.mark.parametrize(
    "arrange",
    [_opt_out, _inactive_contact, _inactive_group, _unsolved, _later_inbound, _already_answered],
)
def test_a_message_that_must_not_be_answered_makes_no_llm_call_and_no_write(
    db_session, chat, script, broker, arrange
):
    scripted = script()
    arrange(db_session, chat)
    before = len(ai_messages(db_session, chat))
    assert answer(db_session, chat) == "skipped"
    assert scripted.calls == []
    assert len(ai_messages(db_session, chat)) == before
    assert broker == []


def test_an_unknown_or_outbound_message_is_skipped(db_session, chat, script):
    import uuid

    script()
    assert answering.answer_inbound_message(db_session, uuid.uuid4()) == "skipped"
    outbound = add_message(db_session, chat.conversation, OUT, "Out", minutes=3)
    assert answering.answer_inbound_message(db_session, outbound.id) == "skipped"


def test_only_the_last_message_of_a_burst_is_answered_and_it_sees_the_earlier_ones(
    db_session, chat, script, broker
):
    second = add_message(db_session, chat.conversation, IN, "E onde?", minutes=2)
    chat.now = second.created_at + timedelta(seconds=5)
    scripted = script(turn(respond("No centro de saúde.")))
    assert answer(db_session, chat, chat.inbound) == "skipped"
    assert answer(db_session, chat, second) == "replied"
    sent = scripted.calls[0]["messages"]
    assert [(m["role"], m["content"]) for m in sent[1:]] == [
        ("user", "Quando é a vacinação?"),
        ("user", "E onde?"),
    ]


def test_an_old_message_is_escalated_without_calling_the_llm(db_session, chat, script, broker):
    scripted = script()
    chat.now = chat.inbound.created_at + timedelta(minutes=11)
    assert answer(db_session, chat) == "escalated"
    assert scripted.calls == []
    conversation = conversation_of(db_session, chat)
    assert (conversation.status, conversation.escalation_note) == (
        ConversationStatus.UNSOLVED,
        "AI answer was delayed.",
    )


def test_the_age_limit_is_configurable(db_session, chat, script, monkeypatch):
    monkeypatch.setenv("AI_MAX_AGE_MINUTES", "30")
    script(turn(respond("Ok.")))
    chat.now = chat.inbound.created_at + timedelta(minutes=11)
    assert answer(db_session, chat) == "replied"


# --------------------------------------------------------------------------- races


def test_a_message_that_arrives_during_the_llm_call_discards_the_outcome(
    db_session, chat, script, broker, monkeypatch
):
    scripted = ScriptedLLM(turn(respond("Resposta antiga.")))

    def llm_that_lets_the_citizen_write_again(**kwargs):
        add_message(db_session, chat.conversation, IN, "Esqueça, outra pergunta", minutes=2)
        return scripted(**kwargs)

    monkeypatch.setattr(llm, "chat", llm_that_lets_the_citizen_write_again)
    assert answer(db_session, chat) == "discarded"
    assert ai_messages(db_session, chat) == []
    assert broker == []


def test_a_person_who_answers_during_the_llm_call_discards_the_outcome(
    db_session, chat, script, broker, monkeypatch
):
    scripted = ScriptedLLM(turn(respond("Resposta da IA.")))

    def llm_while_a_person_replies(**kwargs):
        add_message(db_session, chat.conversation, OUT, "Person here", minutes=2)
        return scripted(**kwargs)

    monkeypatch.setattr(llm, "chat", llm_while_a_person_replies)
    assert answer(db_session, chat) == "discarded"
    assert [m.body for m in ai_messages(db_session, chat)] == ["Person here"]


def test_an_opt_out_during_the_llm_call_discards_the_outcome(
    db_session, chat, script, broker, monkeypatch
):
    scripted = ScriptedLLM(turn(respond("Ok.")))

    def llm_while_the_citizen_opts_out(**kwargs):
        chat.contact.opted_out_at = chat.now
        db_session.commit()
        return scripted(**kwargs)

    monkeypatch.setattr(llm, "chat", llm_while_the_citizen_opts_out)
    assert answer(db_session, chat) == "discarded"
    assert ai_messages(db_session, chat) == []


# --------------------------------------------------------------------------- note and sending


def test_solving_the_conversation_clears_the_escalation_note(db_session, chat, script):
    script(
        turn(
            call(
                "scale_to_specialist",
                {"notes": "Needs a doctor.", "user_message": "Encaminhei a sua pergunta."},
            )
        )
    )
    answer(db_session, chat)
    assert conversation_of(db_session, chat).escalation_note == "Needs a doctor."
    service.set_conversation_status(
        db_session, chat.institution_id, chat.conversation.id, ConversationStatus.SOLVED
    )
    conversation = conversation_of(db_session, chat)
    assert (conversation.status, conversation.escalation_note) == (ConversationStatus.SOLVED, None)


def test_the_send_task_sends_only_the_listed_messages_in_order(db_session, chat, script, broker):
    chat.group.sender_address = SENDER_ADDRESS
    db_session.commit()
    script(turn(respond("Primeira.", "Segunda.", "Terceira.")))
    answer(db_session, chat)
    stored = ai_messages(db_session, chat)
    bystander = add_message(db_session, chat.conversation, OUT, "Pending elsewhere", minutes=5)
    bystander.delivery_status = DeliveryStatus.PENDING
    db_session.commit()
    ids = [m.id for m in stored]
    assert service.send_pending_messages(db_session, message_ids=ids) == 3
    db_session.expire_all()
    assert [db_session.get(Message, i).delivery_status for i in ids] == [
        DeliveryStatus.DELIVERED
    ] * 3
    assert db_session.get(Message, bystander.id).delivery_status == DeliveryStatus.PENDING


# --------------------------------------------------------------------------- dispatch and webhook


def test_the_answer_is_queued_by_name_on_the_ai_queue(broker, chat):
    service.dispatch_ai_answer(chat.inbound.id)
    assert broker == [
        {
            "name": "answer_inbound_message_task",
            "args": [str(chat.inbound.id)],
            "kwargs": None,
            "queue": "ai",
            "retry": False,
        }
    ]


def test_a_broker_failure_is_swallowed(monkeypatch, chat, caplog):
    def broken(*args, **kwargs):
        raise ConnectionError("redis is down")

    monkeypatch.setattr(celery_app, "send_task", broken)
    with caplog.at_level(logging.ERROR):
        service.dispatch_ai_answer(chat.inbound.id)
    assert "Could not dispatch answer_inbound_message_task" in caplog.text


class _StubAdapter:
    def __init__(self, messages):
        self._messages = messages

    def convert_webhook(self, request):
        return self._messages


def _inbound_through_the_webhook(db, chat, provider_message_id):
    chat.group.sender_address = SENDER_ADDRESS
    db.commit()
    message = InboundMessage(
        from_phone=chat.phone,
        to_address=SENDER_ADDRESS,
        body="Nova pergunta",
        provider_message_id=provider_message_id,
    )
    return webhooks._process_inbound(
        db, chat.institution_id, None, request=None, adapter=_StubAdapter([message])
    )


def test_the_webhook_queues_an_answer_for_a_new_message_only(db_session, chat, broker):
    first = _inbound_through_the_webhook(db_session, chat, "SM1")
    assert (first.success, first.message) == (True, "Message recorded.")
    queued = [t for t in broker if t["name"] == "answer_inbound_message_task"]
    assert len(queued) == 1
    recorded = db_session.scalar(select(Message).where(Message.provider_message_id == "SM1"))
    assert queued[0]["args"] == [str(recorded.id)]
    # The provider repeats the webhook: the message is a duplicate and nothing more is queued.
    again = _inbound_through_the_webhook(db_session, chat, "SM1")
    assert again.message == "Message already recorded."
    assert len([t for t in broker if t["name"] == "answer_inbound_message_task"]) == 1


def test_a_queue_failure_does_not_fail_the_webhook(db_session, chat, monkeypatch):
    def broken(*args, **kwargs):
        raise ConnectionError("redis is down")

    monkeypatch.setattr(celery_app, "send_task", broken)
    outcome = _inbound_through_the_webhook(db_session, chat, "SM2")
    assert outcome.success is True


# --------------------------------------------------------------------------- the Celery task


class _KeepOpen:
    """The test session, which the task must not really close."""

    def __init__(self, session):
        self._session = session

    def __getattr__(self, name):
        return getattr(self._session, name)

    def close(self):
        pass


@pytest.fixture
def task_db(monkeypatch, db_session):
    monkeypatch.setattr(ai_tasks, "SessionLocal", lambda: _KeepOpen(db_session))
    return db_session


def test_the_task_answers_the_message(task_db, chat, script, broker, monkeypatch):
    script(turn(respond("Segunda-feira.")))
    monkeypatch.setattr(answering, "datetime", _FrozenDatetime(chat.now))
    assert ai_tasks.answer_inbound_message_task(str(chat.inbound.id)) == "replied"
    assert [m.body for m in ai_messages(task_db, chat)] == ["Segunda-feira."]


class _FrozenDatetime:
    def __init__(self, now):
        self._now = now

    def now(self, tz=None):
        return self._now


def test_a_soft_time_limit_hands_the_conversation_to_a_person(task_db, chat, monkeypatch):
    def too_slow(**kwargs):
        raise SoftTimeLimitExceeded()

    monkeypatch.setattr(llm, "chat", too_slow)
    monkeypatch.setattr(answering, "datetime", _FrozenDatetime(chat.now))
    assert ai_tasks.answer_inbound_message_task(str(chat.inbound.id)) == "escalated"
    conversation = conversation_of(task_db, chat)
    assert (conversation.status, conversation.escalation_note) == (
        ConversationStatus.UNSOLVED,
        "AI timed out.",
    )


def test_an_unexpected_error_escalates_and_logs_only_the_class_name(
    task_db, chat, monkeypatch, caplog
):
    def explode(**kwargs):
        raise RuntimeError("the key is sk-leaked")

    monkeypatch.setattr(llm, "chat", explode)
    monkeypatch.setattr(answering, "datetime", _FrozenDatetime(chat.now))
    with caplog.at_level(logging.INFO):
        assert ai_tasks.answer_inbound_message_task(str(chat.inbound.id)) == "escalated"
    assert "RuntimeError" in caplog.text
    assert "sk-leaked" not in caplog.text
    assert conversation_of(task_db, chat).escalation_note == "AI unavailable."


def test_the_soft_time_limit_is_configurable_and_a_bad_value_falls_back(monkeypatch):
    monkeypatch.setenv("AI_TASK_SOFT_TIME_LIMIT_SECONDS", "200")
    assert ai_tasks._soft_limit() == 200
    for bad in ("abc", "5", "-1", ""):
        monkeypatch.setenv("AI_TASK_SOFT_TIME_LIMIT_SECONDS", bad)
        assert ai_tasks._soft_limit() == 240


def test_a_soft_time_limit_inside_the_llm_client_still_reaches_the_task(task_db, chat, monkeypatch):
    """The limit raised inside the SDK call must not be turned into 'the model is unavailable'."""
    import httpx

    real_client = httpx.Client

    def handler(request):
        raise SoftTimeLimitExceeded()

    monkeypatch.setattr(
        llm,
        "httpx",
        type(
            "H",
            (),
            {
                "Client": staticmethod(
                    lambda **o: real_client(transport=httpx.MockTransport(handler), **o)
                )
            },
        ),
    )
    monkeypatch.setattr(answering, "datetime", _FrozenDatetime(chat.now))
    assert ai_tasks.answer_inbound_message_task(str(chat.inbound.id)) == "escalated"
    assert conversation_of(task_db, chat).escalation_note == "AI timed out."


def test_a_bad_message_id_is_refused(task_db):
    assert ai_tasks.answer_inbound_message_task("not-a-uuid") == "failed"


def test_the_task_has_time_limits_and_its_own_queue():
    assert (
        ai_tasks.answer_inbound_message_task.soft_time_limit,
        ai_tasks.answer_inbound_message_task.time_limit,
    ) == (240, 300)
    assert celery_app.conf.task_routes["answer_inbound_message_task"] == {"queue": "ai"}
    assert ai_tasks.answer_inbound_message_task.acks_late in (False, None)
    # The task never calls `retry` and has no automatic retry, so a message is never answered twice.
    assert not getattr(ai_tasks.answer_inbound_message_task, "autoretry_for", ())


def test_the_transcript_json_is_serialisable(db_session, chat, script):
    script(turn(respond("Ok.")))
    result = answering.run_query(db_session, chat.institution_id, chat.group.id, chat.phone, "Oi")
    json.dumps(result.messages)
