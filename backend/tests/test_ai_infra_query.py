"""The answering pipeline with a scripted LLM: tools, validation, rounds and the outcomes."""

import copy
import json

import pytest
from sqlalchemy import func, select

from app.core import crypto
from app.integrations.embeddings import client as embeddings
from app.integrations.llm import client as llm
from app.integrations.llm import urls
from app.integrations.llm.instructions import GROUP_TITLE_PLACEHOLDER
from app.modules.ai_infra import query_service
from app.modules.ai_infra.enums import QueryOutcome
from app.modules.ai_infra.service import InvalidQueryError
from app.modules.messaging.enums import MessageDirection
from app.modules.messaging.models import Conversation, Message
from app.modules.rag_infra import service as rag_service
from tests.ai_factory import (
    add_message,
    make_broadcast,
    make_model,
    new_encryption_key,
    setup_chat,
)


class ScriptedLLM:
    """Replaces `llm.chat`: returns the scripted results and records what it was sent."""

    def __init__(self, *results):
        self.results = list(results)
        self.calls: list[dict] = []

    def __call__(self, **kwargs):
        self.calls.append(copy.deepcopy(kwargs))
        result = self.results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


def call(name, arguments, call_id="call-1"):
    raw = arguments if isinstance(arguments, str) else json.dumps(arguments)
    return llm.ToolCall(id=call_id, name=name, arguments=raw)


def turn(*calls, content=None):
    return llm.ChatResult(content=content, tool_calls=list(calls))


def respond(*texts, call_id="call-1"):
    return call("respond_to_user", {"messages": list(texts)}, call_id)


@pytest.fixture(autouse=True)
def _environment(monkeypatch):
    monkeypatch.setenv(crypto.KEY_ENV_VAR, new_encryption_key())
    monkeypatch.setattr(urls, "_resolve", lambda host, port: ["93.184.216.34"])


@pytest.fixture
def chat(db_session):
    chat = setup_chat(db_session)
    make_model(
        db_session,
        chat.institution_id,
        chat.tenant.user.id,
        api_key="sk-secret",
        model_name="gpt-x",
    )
    return chat


@pytest.fixture
def script(monkeypatch):
    def install(*results):
        scripted = ScriptedLLM(*results)
        monkeypatch.setattr(llm, "chat", scripted)
        return scripted

    return install


@pytest.fixture
def search(monkeypatch):
    """Replaces the embedding and the RAG search; records the ids the server supplied."""
    state = {"calls": [], "chunks": [], "error": None}

    def embed(question):
        return [0.0]

    def search_response(db, institution_id, group_id, question, vector, max_responses=5):
        state["calls"].append((institution_id, group_id, question, max_responses))
        if state["error"]:
            raise state["error"]
        return state["chunks"]

    monkeypatch.setattr(embeddings, "embed_question", embed)
    monkeypatch.setattr(rag_service, "search_response", search_response)
    return state


def run(db, chat, query="Quando é a vacinação?", **kwargs):
    return query_service.run_query(
        db, chat.institution_id, chat.group.id, chat.phone, query, **kwargs
    )


# --------------------------------------------------------------------------- decisions


def test_a_reply_ends_the_query_with_the_messages(db_session, chat, script):
    scripted = script(turn(respond("Segunda-feira.", "Leve o cartão.")))
    result = run(db_session, chat)
    assert result.outcome == QueryOutcome.REPLIED
    assert result.replies == ["Segunda-feira.", "Leve o cartão."]
    assert len(scripted.calls) == 1


def test_the_transcript_leaves_out_the_system_prompt(db_session, chat, script):
    script(turn(respond("Ok.")))
    result = run(db_session, chat)
    assert [message["role"] for message in result.messages] == ["user", "assistant", "tool"]
    assert result.messages[0]["content"] == "Quando é a vacinação?"
    assert result.messages[1]["tool_calls"][0]["function"]["name"] == "respond_to_user"


def test_the_prompt_tells_the_model_to_search_in_the_users_language_when_nothing_is_found(
    db_session, chat, script
):
    scripted = script(turn(respond("Ok.")))
    run(db_session, chat)
    assert (
        "If a search returns no results, try searching in the user's language."
        in scripted.calls[0]["messages"][0]["content"]
    )


def test_the_prompt_has_the_group_title_the_initial_message_and_the_history(
    db_session, chat, script
):
    broadcast = make_broadcast(db_session, chat.tenant, "Vacinação na segunda-feira.")
    add_message(
        db_session,
        chat.conversation,
        MessageDirection.OUTBOUND,
        "Vacinação na segunda-feira.",
        minutes=0,
        broadcast=broadcast,
    )
    add_message(db_session, chat.conversation, MessageDirection.INBOUND, "Onde?", minutes=1)
    add_message(
        db_session, chat.conversation, MessageDirection.OUTBOUND, "No centro de saúde.", minutes=2
    )
    scripted = script(turn(respond("Ok.")))
    run(db_session, chat, query="E a que horas?")
    sent = scripted.calls[0]["messages"]
    assert sent[0]["role"] == "system"
    assert "Malaria Campaign" in sent[0]["content"]
    assert GROUP_TITLE_PLACEHOLDER not in sent[0]["content"]
    assert "Vacinação na segunda-feira." in sent[0]["content"]
    assert [(m["role"], m["content"]) for m in sent[1:]] == [
        ("user", "Onde?"),
        ("assistant", "No centro de saúde."),
        ("user", "E a que horas?"),
    ]
    assert [tool["function"]["name"] for tool in scripted.calls[0]["tools"]] == [
        "search_official_responses",
        "respond_to_user",
        "scale_to_specialist",
        "stay_silent",
    ]


def test_the_credentials_reach_the_client(db_session, chat, script):
    scripted = script(turn(respond("Ok.")))
    run(db_session, chat)
    assert scripted.calls[0]["model_name"] == "gpt-x"
    assert scripted.calls[0]["api_key"] == "sk-secret"


def test_a_search_is_answered_and_the_loop_goes_on(db_session, chat, script, search):
    search["chunks"] = [
        {
            "chunk_id": "internal-id",
            "document_id": "internal-doc",
            "filename": "guide.pdf",
            "content": "A vacinação é à segunda-feira.",
            "similarity": 0.9,
            "score": 0.5,
            "section": "Calendário",
            "page_start": 3,
            "page_end": 4,
        }
    ]
    scripted = script(
        turn(call("search_official_responses", {"query": "vacinação"})),
        turn(respond("Segunda-feira.", call_id="call-2")),
    )
    result = run(db_session, chat)
    assert result.outcome == QueryOutcome.REPLIED
    # The institution and the group are supplied by the server, and the model chose only the text.
    assert search["calls"] == [(chat.institution_id, chat.group.id, "vacinação", 3)]
    tool_message = next(m for m in result.messages if m["role"] == "tool")
    payload = json.loads(tool_message["content"])
    assert payload == {
        "passages": [
            {"content": "A vacinação é à segunda-feira.", "section": "Calendário", "pages": "3-4"}
        ]
    }
    assert "internal-id" not in tool_message["content"]
    # The second call saw the result of the search.
    assert scripted.calls[1]["messages"][-1]["role"] == "tool"


def test_an_empty_search_tells_the_model_nothing_was_found(db_session, chat, script, search):
    script(
        turn(call("search_official_responses", {"query": "x"})),
        turn(
            call(
                "scale_to_specialist",
                {"notes": "No official answer.", "user_message": "Encaminhei a sua pergunta."},
                "call-2",
            )
        ),
    )
    result = run(db_session, chat)
    tool_message = next(
        m for m in result.messages if m["role"] == "tool" and "passages" in m["content"]
    )
    assert json.loads(tool_message["content"])["passages"] == []
    assert result.outcome == QueryOutcome.ESCALATED


def test_a_failing_search_is_reported_to_the_model_and_does_not_stop_it(
    db_session, chat, script, search
):
    search["error"] = RuntimeError("database password is hunter2")
    script(
        turn(call("search_official_responses", {"query": "x"})),
        turn(
            call(
                "scale_to_specialist",
                {"notes": "Search was down.", "user_message": "Encaminhei a sua pergunta."},
                "call-2",
            )
        ),
    )
    result = run(db_session, chat)
    tool_message = next(m for m in result.messages if m["role"] == "tool")
    assert json.loads(tool_message["content"]) == {"error": "search_unavailable"}
    assert "hunter2" not in json.dumps(result.messages)
    assert result.outcome == QueryOutcome.ESCALATED


def test_the_task_time_limit_is_not_swallowed_by_the_search(db_session, chat, script, search):
    from celery.exceptions import SoftTimeLimitExceeded

    search["error"] = SoftTimeLimitExceeded()
    script(turn(call("search_official_responses", {"query": "x"})))
    with pytest.raises(SoftTimeLimitExceeded):
        run(db_session, chat)


def test_a_long_search_result_is_cut(db_session, chat, script, search):
    search["chunks"] = [{"content": "a" * 5000, "section": None, "page_start": None}] * 3
    script(
        turn(call("search_official_responses", {"query": "x"})), turn(respond("Ok.", call_id="c2"))
    )
    result = run(db_session, chat)
    tool_message = next(m for m in result.messages if m["role"] == "tool")
    assert len(tool_message["content"]) <= query_service.MAX_TOOL_RESULT_CHARACTERS


def test_escalation_keeps_the_notes_and_the_message_to_the_user(db_session, chat, script):
    script(
        turn(
            call(
                "scale_to_specialist",
                {"notes": "n" * 800, "user_message": "Um técnico vai contactá-lo."},
            )
        )
    )
    result = run(db_session, chat)
    assert result.outcome == QueryOutcome.ESCALATED
    assert result.replies == []
    assert result.user_message == "Um técnico vai contactá-lo."
    assert result.escalation_note == "n" * 500


def test_silence_is_the_explicit_tool_and_keeps_its_reason(db_session, chat, script):
    script(turn(call("stay_silent", {"reason": "A thank-you needs no answer."})))
    result = run(db_session, chat)
    assert result.outcome == QueryOutcome.SILENT
    assert result.replies == []
    assert result.reason == "A thank-you needs no answer."


def test_silence_needs_no_reason_and_a_long_one_is_cut(db_session, chat, script):
    script(turn(call("stay_silent", {})))
    assert run(db_session, chat).reason is None
    script(turn(call("stay_silent", {"reason": "r" * 500})))
    assert len(run(db_session, chat).reason) == 200


def test_plain_text_is_never_read_as_silence_and_the_model_is_told_so(db_session, chat, script):
    """A weak model writes its answer as plain text. It must get another turn, not be dropped."""
    scripted = script(
        turn(content="Sim, malária pode ser prevenida com rede mosquiteira."),
        turn(respond("Use rede mosquiteira.", call_id="call-2")),
    )
    result = run(db_session, chat)
    assert (result.outcome, result.replies) == (QueryOutcome.REPLIED, ["Use rede mosquiteira."])
    notice = scripted.calls[1]["messages"][-1]
    assert notice["role"] == "user"
    assert "Plain text is never sent" in notice["content"]
    assert "`stay_silent`" in notice["content"]


def test_plain_text_then_the_silence_tool_is_silence(db_session, chat, script):
    script(turn(content="De nada!"), turn(call("stay_silent", {"reason": "thanks"}, "call-2")))
    result = run(db_session, chat)
    assert (result.outcome, result.reason) == (QueryOutcome.SILENT, "thanks")


def test_a_model_that_only_writes_plain_text_is_escalated_after_three_turns(
    db_session, chat, script
):
    scripted = script(*[turn(content=f"text {index}") for index in range(3)])
    result = run(db_session, chat)
    assert result.outcome == QueryOutcome.ESCALATED
    assert result.escalation_note == query_service.INVALID_REPLY_NOTE
    assert result.replies == []
    assert len(scripted.calls) == query_service.MAX_INVALID_ATTEMPTS


def test_the_first_terminal_call_wins_and_later_calls_are_ignored(db_session, chat, script):
    script(
        turn(
            respond("Resposta.", call_id="a"),
            call("scale_to_specialist", {"notes": "ignored"}, "b"),
        )
    )
    result = run(db_session, chat)
    assert result.outcome == QueryOutcome.REPLIED
    assert result.escalation_note is None


# --------------------------------------------------------------------------- validation


@pytest.mark.parametrize(
    "arguments",
    [
        {"messages": ["x" * 161]},
        {"messages": []},
        {"messages": ["a", "b", "c", "d", "e"]},
        {"messages": ["   "]},
        {"messages": "not a list"},
        {"messages": [3]},
        "not json",
    ],
)
def test_an_invalid_reply_goes_back_to_the_model_once(db_session, chat, script, arguments):
    scripted = script(
        turn(call("respond_to_user", arguments)),
        turn(respond("Resposta curta.", call_id="call-2")),
    )
    result = run(db_session, chat)
    assert result.outcome == QueryOutcome.REPLIED
    assert result.replies == ["Resposta curta."]
    assert scripted.calls[1]["messages"][-1]["role"] == "tool"


def test_the_reply_limit_is_160_characters_and_4_messages(db_session, chat, script):
    texts = ["x" * 160] * 4
    script(turn(respond(*texts)))
    assert run(db_session, chat).replies == texts


def test_the_third_invalid_reply_escalates(db_session, chat, script):
    scripted = script(
        turn(respond("x" * 200)),
        turn(respond("y" * 200, call_id="call-2")),
        turn(respond("z" * 200, call_id="call-3")),
    )
    result = run(db_session, chat)
    assert result.outcome == QueryOutcome.ESCALATED
    assert result.escalation_note == query_service.INVALID_REPLY_NOTE
    assert result.replies == []
    assert len(scripted.calls) == query_service.MAX_INVALID_ATTEMPTS == 3


def test_a_model_gets_three_chances_and_the_third_can_succeed(db_session, chat, script):
    script(
        turn(respond("x" * 200)),
        turn(respond("y" * 200, call_id="call-2")),
        turn(respond("Resposta curta.", call_id="call-3")),
    )
    result = run(db_session, chat)
    assert (result.outcome, result.replies) == (QueryOutcome.REPLIED, ["Resposta curta."])


def test_broken_json_is_explained_to_the_model_with_an_example(db_session, chat, script):
    broken = '{"messages":Malária é doença infecciosa.}'
    scripted = script(
        turn(call("respond_to_user", broken)),
        turn(call("scale_to_specialist", "{not json", "call-2")),
        turn(respond("Ok.", call_id="call-3")),
    )
    run(db_session, chat)
    first_error = scripted.calls[1]["messages"][-1]["content"]
    second_error = scripted.calls[2]["messages"][-1]["content"]
    assert "not valid JSON" in first_error and '{"messages": ["Your text."]}' in first_error
    assert "not valid JSON" in second_error and '"notes"' in second_error


def test_an_overlong_user_message_of_an_escalation_is_invalid(db_session, chat, script):
    script(
        turn(call("scale_to_specialist", {"notes": "n", "user_message": "u" * 200})),
        turn(call("scale_to_specialist", {"notes": "n", "user_message": "Ok."}, "call-2")),
    )
    result = run(db_session, chat)
    assert (result.outcome, result.user_message) == (QueryOutcome.ESCALATED, "Ok.")


def test_blank_notes_get_a_default(db_session, chat, script):
    script(turn(call("scale_to_specialist", {"notes": "  ", "user_message": "Encaminhei."})))
    assert run(db_session, chat).escalation_note == "No notes were given."


@pytest.mark.parametrize(
    "arguments",
    [{"notes": "n"}, {"notes": "n", "user_message": "   "}, {"notes": "n", "user_message": 7}],
)
def test_an_escalation_must_tell_the_user_and_the_model_is_asked_again(
    db_session, chat, script, arguments
):
    scripted = script(
        turn(call("scale_to_specialist", arguments)),
        turn(
            call(
                "scale_to_specialist",
                {"notes": "n", "user_message": "Encaminhei a sua pergunta para um especialista."},
                "call-2",
            )
        ),
    )
    result = run(db_session, chat)
    assert result.outcome == QueryOutcome.ESCALATED
    assert result.user_message == "Encaminhei a sua pergunta para um especialista."
    error = scripted.calls[1]["messages"][-1]["content"]
    assert "`user_message` is required" in error and "forwarded to a specialist" in error


def test_the_escalation_tool_requires_the_message_to_the_user():
    from app.integrations.llm.tools_schemas import ESCALATE_TOOL

    schema = ESCALATE_TOOL["function"]["parameters"]
    assert schema["required"] == ["notes", "user_message"]
    assert schema["properties"]["user_message"]["maxLength"] == 160


def test_an_unknown_tool_is_refused_and_the_loop_goes_on(db_session, chat, script):
    script(turn(call("delete_everything", {})), turn(respond("Ok.", call_id="call-2")))
    result = run(db_session, chat)
    assert result.outcome == QueryOutcome.REPLIED
    assert json.loads(result.messages[2]["content"]) == {"error": "unknown_tool"}


def test_the_rounds_are_limited(db_session, chat, script, search, monkeypatch):
    monkeypatch.setenv("AI_MAX_ROUNDS", "3")
    scripted = script(
        *[turn(call("search_official_responses", {"query": "x"}, f"c{i}")) for i in range(5)]
    )
    result = run(db_session, chat)
    assert result.outcome == QueryOutcome.ESCALATED
    assert result.escalation_note == query_service.NO_ANSWER_NOTE
    assert len(scripted.calls) == 3


# --------------------------------------------------------------------------- unavailable


@pytest.mark.parametrize(
    "error", [llm.LLMAuthError(), llm.LLMTimeoutError(), llm.LLMUnavailableError()]
)
def test_an_llm_failure_is_unavailable_with_a_fixed_reason(db_session, chat, script, error):
    script(error)
    result = run(db_session, chat)
    assert result.outcome == QueryOutcome.UNAVAILABLE
    assert result.reason == error.message
    assert "sk-secret" not in json.dumps(result.reason)


def test_no_model_is_unavailable(db_session, script):
    chat = setup_chat(db_session)
    scripted = script()
    result = run(db_session, chat)
    assert result.outcome == QueryOutcome.UNAVAILABLE
    assert result.reason == "No AI model is configured."
    assert scripted.calls == []


# --------------------------------------------------------------------------- purity and input


def test_run_query_writes_nothing(db_session, chat, script):
    script(turn(respond("Ok.")))
    before = (
        db_session.scalar(select(func.count(Message.id))),
        db_session.scalar(select(Conversation.last_message_at)),
        db_session.scalar(select(Conversation.status)),
    )
    run(db_session, chat)
    after = (
        db_session.scalar(select(func.count(Message.id))),
        db_session.scalar(select(Conversation.last_message_at)),
        db_session.scalar(select(Conversation.status)),
    )
    assert before == after


@pytest.mark.parametrize("query", ["", "   ", "x" * 1001])
def test_a_blank_or_long_question_is_refused(db_session, chat, script, query):
    scripted = script()
    with pytest.raises(InvalidQueryError):
        run(db_session, chat, query=query)
    assert scripted.calls == []


@pytest.mark.parametrize("phone", ["", "841234567", "+0123", "+25884abc"])
def test_a_bad_number_is_refused(db_session, chat, script, phone):
    script()
    with pytest.raises(InvalidQueryError):
        query_service.run_query(db_session, chat.institution_id, chat.group.id, phone, "q")
