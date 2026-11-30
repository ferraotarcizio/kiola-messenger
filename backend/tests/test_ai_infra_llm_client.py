"""The LLM client against a fake HTTP server: request shape, error mapping and the URL guard."""

import json
from types import SimpleNamespace

import httpx
import pytest

from app.integrations.llm import client as llm
from app.integrations.llm import urls

KEY = "sk-never-in-an-error"
REAL_CLIENT = httpx.Client


@pytest.fixture(autouse=True)
def _public_host(monkeypatch):
    monkeypatch.setenv("AI_ALLOW_PRIVATE_BASE_URL", "false")
    monkeypatch.setattr(urls, "_resolve", lambda host, port: ["93.184.216.34"])
    monkeypatch.setattr("time.sleep", lambda seconds: None)


@pytest.fixture
def server(monkeypatch):
    """Route every HTTP call of the client to `state["handler"]` and record the requests."""
    state = {"requests": [], "handler": None, "options": None}

    def handler(request: httpx.Request) -> httpx.Response:
        state["requests"].append(request)
        return state["handler"](request)

    def make_client(**options):
        state["options"] = options
        return REAL_CLIENT(transport=httpx.MockTransport(handler), **options)

    # Replace the name the client module uses, not the attribute of the shared httpx module (the
    # SDK checks isinstance against the real `httpx.Client`).
    monkeypatch.setattr(llm, "httpx", SimpleNamespace(Client=make_client))
    return state


def _completion(message: dict) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "id": "x",
            "object": "chat.completion",
            "created": 0,
            "model": "m",
            "choices": [{"index": 0, "finish_reason": "stop", "message": message}],
        },
    )


def chat(base_url=None):
    return llm.chat(
        model_name="gpt-test",
        api_key=KEY,
        base_url=base_url,
        messages=[{"role": "user", "content": "Hi"}],
        tools=[{"type": "function", "function": {"name": "t", "parameters": {"type": "object"}}}],
    )


def test_a_tool_call_comes_back_with_its_raw_arguments(server):
    server["handler"] = lambda request: _completion(
        {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {"id": "c1", "type": "function", "function": {"name": "t", "arguments": '{"a": 1}'}}
            ],
        }
    )
    result = chat()
    assert result.tool_calls == [llm.ToolCall(id="c1", name="t", arguments='{"a": 1}')]
    assert result.assistant_message()["tool_calls"][0]["function"]["arguments"] == '{"a": 1}'


def test_plain_text_has_no_tool_calls(server):
    server["handler"] = lambda request: _completion({"role": "assistant", "content": "Hello"})
    result = chat()
    assert (result.content, result.tool_calls) == ("Hello", [])
    assert "tool_calls" not in result.assistant_message()


def test_the_request_goes_to_the_configured_url_with_the_key_and_no_sampling_options(server):
    server["handler"] = lambda request: _completion({"role": "assistant", "content": "ok"})
    chat(base_url="https://llm.example.org/v1")
    request = server["requests"][0]
    assert str(request.url) == "https://llm.example.org/v1/chat/completions"
    assert request.headers["authorization"] == f"Bearer {KEY}"
    body = json.loads(request.content)
    assert body["model"] == "gpt-test"
    assert "temperature" not in body and "max_tokens" not in body
    assert server["options"]["follow_redirects"] is False


def test_the_timeout_defaults_to_90_seconds_and_can_be_changed(server, monkeypatch):
    server["handler"] = lambda request: _completion({"role": "assistant", "content": "ok"})
    monkeypatch.delenv("AI_REQUEST_TIMEOUT_SECONDS", raising=False)
    chat()
    assert server["options"]["timeout"] == 90.0
    monkeypatch.setenv("AI_REQUEST_TIMEOUT_SECONDS", "45")
    chat()
    assert server["options"]["timeout"] == 45.0
    monkeypatch.setenv("AI_REQUEST_TIMEOUT_SECONDS", "nonsense")
    chat()
    assert server["options"]["timeout"] == 90.0


def test_the_default_url_is_openai(server):
    server["handler"] = lambda request: _completion({"role": "assistant", "content": "ok"})
    chat()
    assert str(server["requests"][0].url) == "https://api.openai.com/v1/chat/completions"


@pytest.mark.parametrize("status", [401, 403])
def test_a_rejected_key_is_an_auth_error_without_the_key(server, status):
    server["handler"] = lambda request: httpx.Response(
        status, json={"error": {"message": f"Incorrect API key provided: {KEY}"}}
    )
    with pytest.raises(llm.LLMAuthError) as raised:
        chat()
    assert KEY not in str(raised.value)
    assert raised.value.__cause__ is None


def test_a_429_is_a_rate_limit_error_with_its_own_message(server, caplog):
    server["handler"] = lambda request: httpx.Response(
        429, json={"error": {"message": f"Rate limit reached for {KEY}"}}
    )
    with caplog.at_level("WARNING"):
        with pytest.raises(llm.LLMRateLimitError) as raised:
            chat()
    assert raised.value.message == "The AI model is rate limited. Try again in a moment."
    assert isinstance(raised.value, llm.LLMUnavailableError)  # callers that expect it still work
    assert "rate limited" in caplog.text and KEY not in caplog.text


@pytest.mark.parametrize("status", [429, 500, 503, 404])
def test_other_http_failures_are_unavailable(server, status):
    server["handler"] = lambda request: httpx.Response(status, json={"error": {"message": KEY}})
    with pytest.raises(llm.LLMUnavailableError) as raised:
        chat()
    assert KEY not in str(raised.value)


def test_a_timeout_is_a_timeout_error(server):
    def handler(request):
        raise httpx.ReadTimeout("slow", request=request)

    server["handler"] = handler
    with pytest.raises(llm.LLMTimeoutError):
        chat()


def test_a_network_failure_is_unavailable(server):
    def handler(request):
        raise httpx.ConnectError("refused", request=request)

    server["handler"] = handler
    with pytest.raises(llm.LLMUnavailableError):
        chat()


def test_a_redirect_is_not_followed(server):
    server["handler"] = lambda request: httpx.Response(
        302, headers={"location": "http://10.0.0.1/"}
    )
    with pytest.raises(llm.LLMUnavailableError):
        chat()
    assert len(server["requests"]) == 1


def test_an_empty_completion_is_unavailable(server):
    server["handler"] = lambda request: httpx.Response(
        200,
        json={"id": "x", "object": "chat.completion", "created": 0, "model": "m", "choices": []},
    )
    with pytest.raises(llm.LLMUnavailableError):
        chat()


def test_an_unsafe_url_is_refused_before_any_request(server, monkeypatch):
    monkeypatch.setattr(urls, "_resolve", lambda host, port: ["10.0.0.5"])
    server["handler"] = lambda request: pytest.fail("no request may be made")
    with pytest.raises(llm.LLMUnavailableError):
        chat(base_url="https://internal.example.org/v1")
    assert server["requests"] == []
