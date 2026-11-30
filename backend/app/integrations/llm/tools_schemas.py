"""The three tools of Kiola AI, in the OpenAI function format (Requirement 8 of the ai-infra spec).

No tool takes an institution id or a group id: the server supplies both, so the model can never
choose whose documents it searches.
"""

from typing import Any

MAX_SMS_CHARACTERS = 160
MAX_REPLY_MESSAGES = 4
MAX_NOTES_CHARACTERS = 500
MAX_QUERY_CHARACTERS = 1000

SEARCH_TOOL_NAME = "search_official_responses"
RESPOND_TOOL_NAME = "respond_to_user"
ESCALATE_TOOL_NAME = "scale_to_specialist"
SILENT_TOOL_NAME = "stay_silent"
MAX_SILENT_REASON_CHARACTERS = 200

SEARCH_TOOL: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": SEARCH_TOOL_NAME,
        "description": (
            "Search the official documents of the institution for passages that answer the "
            "user's question. Always use it before answering a factual question."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "The question or key terms to search for.",
                    "minLength": 1,
                    "maxLength": MAX_QUERY_CHARACTERS,
                },
            },
            "required": ["query"],
            "additionalProperties": False,
        },
    },
}

RESPOND_TOOL: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": RESPOND_TOOL_NAME,
        "description": (
            "Send the answer to the user by SMS. This is the only way to talk to the user. "
            f"Give 1 to {MAX_REPLY_MESSAGES} messages, each with at most "
            f"{MAX_SMS_CHARACTERS} characters."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "messages": {
                    "type": "array",
                    "description": "The SMS messages, in the order they must be read.",
                    "items": {"type": "string", "maxLength": MAX_SMS_CHARACTERS},
                    "minItems": 1,
                    "maxItems": MAX_REPLY_MESSAGES,
                },
            },
            "required": ["messages"],
            "additionalProperties": False,
        },
    },
}

ESCALATE_TOOL: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": ESCALATE_TOOL_NAME,
        "description": (
            "Hand the conversation to a human specialist when no official answer exists and the "
            "question is too specific, or when it needs professional judgement."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "notes": {
                    "type": "string",
                    "description": "What the user needs and what was already tried, for the specialist.",
                    "maxLength": MAX_NOTES_CHARACTERS,
                },
                "user_message": {
                    "type": "string",
                    "description": (
                        "Short SMS to the user saying that the question was forwarded to a "
                        "specialist. Write it in the language of the user's last message, never "
                        "in another language. Examples: Portuguese 'Encaminhei a sua pergunta "
                        "para um especialista.', English 'I have forwarded your question to a "
                        "specialist.'"
                    ),
                    "minLength": 1,
                    "maxLength": MAX_SMS_CHARACTERS,
                },
            },
            "required": ["notes", "user_message"],
            "additionalProperties": False,
        },
    },
}

SILENT_TOOL: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": SILENT_TOOL_NAME,
        "description": (
            "Do not reply to the user. Use it for a message that needs no answer, such as a "
            "thank-you, or for a user who keeps insisting on a subject that has nothing to do "
            "with the group. Plain text is never sent, so this is the only way to stay silent."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "reason": {
                    "type": "string",
                    "description": "Why no reply is needed (kept in the log, never sent).",
                    "maxLength": MAX_SILENT_REASON_CHARACTERS,
                },
            },
            "required": [],
            "additionalProperties": False,
        },
    },
}

TOOLS: list[dict[str, Any]] = [SEARCH_TOOL, RESPOND_TOOL, ESCALATE_TOOL, SILENT_TOOL]
