"""The system prompt: UK English rules, the group title, the initial message and the tool names."""

import pytest

from app.integrations.llm import tools_schemas
from app.integrations.llm.instructions import (
    DEFAULT_GROUP_TITLE,
    GROUP_TITLE_PLACEHOLDER,
    SYSTEM_INSTRUCTIONS,
    build_system_prompt,
)


def test_the_placeholder_is_replaced_by_the_group_title():
    prompt = build_system_prompt("Malaria Campaign", None)
    assert GROUP_TITLE_PLACEHOLDER not in prompt
    assert "questions about the Malaria Campaign" in prompt


@pytest.mark.parametrize("title", ["{0}", "Group {name}", "{Group Title}", "100% {x!r}", "a\\b"])
def test_a_title_with_braces_or_format_syntax_is_inserted_literally(title):
    prompt = build_system_prompt(title, None)
    assert f"questions about the {title}." in prompt


@pytest.mark.parametrize("title", ["", "   ", None])
def test_a_blank_title_falls_back_to_a_generic_word(title):
    assert f"questions about the {DEFAULT_GROUP_TITLE}." in build_system_prompt(title, None)


def test_the_initial_message_is_appended_only_when_there_is_one():
    assert "Initial message" not in build_system_prompt("G", None)
    assert "Initial message" not in build_system_prompt("G", "   ")
    prompt = build_system_prompt("G", " Vacinação na segunda-feira. ")
    assert prompt.endswith("Vacinação na segunda-feira.")
    assert "Initial message sent by the institution" in prompt


def test_the_rules_are_in_english_and_keep_the_decisions_of_the_product_owner():
    for text in (
        "Reply in the user's language",
        "Search the institution's official sources first",
        f"never exceed {tools_schemas.MAX_SMS_CHARACTERS} characters",
        f"up to {tools_schemas.MAX_REPLY_MESSAGES} messages",
        "stay silent and do not reply",
        "created by the Mozambican Tarcízio Ferrão",
    ):
        assert text in SYSTEM_INSTRUCTIONS, text
    for portuguese in ("Você", "Regras", "Ferramentas", "utilizador"):
        assert portuguese not in SYSTEM_INSTRUCTIONS, portuguese


def test_the_model_must_not_answer_from_general_knowledge_and_escalates_when_nothing_is_found():
    assert "do not answer from general knowledge" in SYSTEM_INSTRUCTIONS
    assert "even after searching again in the user's language" in SYSTEM_INSTRUCTIONS
    assert "Escalate to a human specialist" in SYSTEM_INSTRUCTIONS


def test_an_escalation_reports_what_the_documents_do_not_cover_and_warns_the_user():
    assert "what the official documents do not cover" in SYSTEM_INSTRUCTIONS
    assert "short `user_message`, in the user's language" in SYSTEM_INSTRUCTIONS


def test_the_message_to_the_user_is_in_the_users_language_and_the_examples_are_not_copyable():
    """A weak model copies a single example word for word, so there are several languages."""
    from app.integrations.llm.tools_schemas import ESCALATE_TOOL

    assert "language of the user's last message" in SYSTEM_INSTRUCTIONS
    assert "never copy an example that is in another language" in SYSTEM_INSTRUCTIONS
    for example in (
        "Encaminhei a sua pergunta para um especialista.",
        "I have forwarded your question to a specialist.",
        "J'ai transmis votre question à un spécialiste.",
    ):
        assert example in SYSTEM_INSTRUCTIONS
    description = ESCALATE_TOOL["function"]["parameters"]["properties"]["user_message"][
        "description"
    ]
    assert "language of the user's last message" in description
    assert "Encaminhei a sua pergunta para um especialista." in description
    assert "I have forwarded your question to a specialist." in description


def test_the_model_is_told_that_only_the_tools_reach_the_user():
    assert "Never answer with plain text. Only the tools reach the user." in SYSTEM_INSTRUCTIONS
    assert "finish without calling any tool" not in SYSTEM_INSTRUCTIONS


def test_every_tool_is_named_in_the_instructions():
    for name in (
        tools_schemas.SEARCH_TOOL_NAME,
        tools_schemas.RESPOND_TOOL_NAME,
        tools_schemas.ESCALATE_TOOL_NAME,
        tools_schemas.SILENT_TOOL_NAME,
    ):
        assert f"- {name}:" in SYSTEM_INSTRUCTIONS
