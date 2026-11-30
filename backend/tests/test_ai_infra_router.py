"""HTTP layer of the ai_infra module: roles, scope from the JWT, envelope, no key in responses."""
import uuid

import pytest
from fastapi.testclient import TestClient

from app.core import crypto
from app.core.security import create_access_token
from app.integrations.llm import client as llm
from app.integrations.llm import urls
from app.main import app
from tests.ai_factory import make_model, make_tenant, new_encryption_key, setup_chat

BASE = "/api/v1/ai-infra"
SECRET = "sk-very-secret-key"


@pytest.fixture
def client(api_db_override):
    return TestClient(app)


@pytest.fixture(autouse=True)
def _environment(monkeypatch):
    monkeypatch.setenv(crypto.KEY_ENV_VAR, new_encryption_key())
    monkeypatch.setenv("AI_ALLOW_PRIVATE_BASE_URL", "false")
    monkeypatch.setattr(urls, "_resolve", lambda host, port: ["93.184.216.34"])


def _headers(tenant, role="admin"):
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


def _body(name="Main", **extra):
    return {"display_name": name, "model_name": "gpt-test", "api_key": SECRET, **extra}


def test_every_route_needs_a_token(client):
    for method, path in (
        ("get", "/models"),
        ("post", "/models"),
        ("patch", f"/models/{uuid.uuid4()}"),
        ("post", f"/models/{uuid.uuid4()}/select"),
        ("delete", f"/models/{uuid.uuid4()}"),
        ("post", "/query"),
    ):
        response = getattr(client, method)(BASE + path)
        assert response.status_code == 401, path
        assert response.json()["detail"]["local"] == "permission"


def test_an_operator_cannot_manage_models(client, db_session):
    tenant = make_tenant(db_session)
    response = client.get(f"{BASE}/models", headers=_headers(tenant, "operator"))
    assert response.status_code == 401
    assert response.json()["detail"]["local"] == "permission"


def test_only_an_institution_admin_can_run_a_query(client, db_session):
    tenant = make_tenant(db_session)
    payload = {"query": "q", "group_id": str(tenant.group.id), "destination_number": "+258841234567"}
    for role in ("admin_major", "operator"):
        response = client.post(f"{BASE}/query", headers=_headers(tenant, role), json=payload)
        assert response.status_code == 401, role


def test_create_returns_the_envelope_and_never_the_key(client, db_session):
    tenant = make_tenant(db_session)
    response = client.post(f"{BASE}/models", headers=_headers(tenant), json=_body())
    body = response.json()
    assert response.status_code == 200
    assert (body["success"], body["local"]) == (True, "ai_model_creation")
    assert body["data"]["api_key"] == crypto.MASK
    assert body["data"]["is_preferred"] is True
    assert SECRET not in response.text
    listing = client.get(f"{BASE}/models", headers=_headers(tenant))
    assert listing.json()["local"] == "list_ai_models"
    assert SECRET not in listing.text


def test_the_scope_comes_from_the_token_not_the_body(client, db_session):
    tenant = make_tenant(db_session)
    other = make_tenant(db_session)
    forged = _body(institution_id=str(other.institution.id))
    client.post(f"{BASE}/models", headers=_headers(tenant), json=forged)
    assert client.get(f"{BASE}/models", headers=_headers(other)).json()["data"] == []
    assert len(client.get(f"{BASE}/models", headers=_headers(tenant)).json()["data"]) == 1


def test_admin_major_manages_the_platform_scope_only(client, db_session):
    tenant = make_tenant(db_session)
    own = make_model(db_session, tenant.institution.id, tenant.user.id, "Institution model")
    created = client.post(f"{BASE}/models", headers=_headers(tenant, "admin_major"), json=_body("Platform"))
    assert created.json()["success"] is True
    major_list = client.get(f"{BASE}/models", headers=_headers(tenant, "admin_major")).json()["data"]
    assert [item["display_name"] for item in major_list] == ["Platform"]
    # An admin_major cannot delete an institution's model...
    refused = client.delete(f"{BASE}/models/{own.id}", headers=_headers(tenant, "admin_major")).json()
    assert (refused["success"], refused["message"]) == (False, "AI model not found!")
    # ...and an admin cannot delete the platform model.
    platform_id = created.json()["data"]["id"]
    refused = client.delete(f"{BASE}/models/{platform_id}", headers=_headers(tenant)).json()
    assert (refused["success"], refused["message"]) == (False, "AI model not found!")
    removed = client.delete(f"{BASE}/models/{platform_id}", headers=_headers(tenant, "admin_major")).json()
    assert (removed["success"], removed["local"]) == (True, "ai_model_removal")


def test_update_select_and_delete_use_the_envelope(client, db_session):
    tenant = make_tenant(db_session)
    headers = _headers(tenant)
    first = client.post(f"{BASE}/models", headers=headers, json=_body("One")).json()["data"]
    second = client.post(f"{BASE}/models", headers=headers, json=_body("Two")).json()["data"]
    updated = client.patch(
        f"{BASE}/models/{second['id']}", headers=headers, json={"model_name": "gpt-next", "api_key": ""}
    ).json()
    assert (updated["success"], updated["local"]) == (True, "ai_model_update")
    assert updated["data"]["model_name"] == "gpt-next"
    selected = client.post(f"{BASE}/models/{second['id']}/select", headers=headers).json()
    assert selected == {"success": True, "message": "AI model selected successfully!", "local": "ai_model_selection"}
    listing = client.get(f"{BASE}/models", headers=headers).json()["data"]
    assert {item["id"]: item["is_preferred"] for item in listing} == {first["id"]: False, second["id"]: True}
    removed = client.delete(f"{BASE}/models/{first['id']}", headers=headers).json()
    assert removed["success"] is True


def test_bad_input_is_an_envelope_error_and_not_a_422(client, db_session):
    tenant = make_tenant(db_session)
    response = client.post(f"{BASE}/models", headers=_headers(tenant), json={})
    assert response.status_code == 200
    assert response.json()["success"] is False
    assert response.json()["local"] == "ai_model_creation"


def test_an_unsafe_url_is_refused_with_a_message(client, db_session):
    tenant = make_tenant(db_session)
    response = client.post(
        f"{BASE}/models", headers=_headers(tenant), json=_body(base_url="http://169.254.169.254/")
    ).json()
    assert response["success"] is False
    assert response["message"] == "The URL must start with https://."


def test_unexpected_errors_name_only_the_exception_class(client, db_session, monkeypatch):
    tenant = make_tenant(db_session)

    def boom(*args, **kwargs):
        raise RuntimeError(f"database says the key is {SECRET}")

    monkeypatch.setattr("app.modules.ai_infra.service.list_models", boom)
    response = client.get(f"{BASE}/models", headers=_headers(tenant))
    assert response.json()["message"] == "Something went wrong: RuntimeError"
    assert SECRET not in response.text


# --------------------------------------------------------------------------- dry-run query


def _scripted(monkeypatch, *results):
    queue = list(results)
    monkeypatch.setattr(llm, "chat", lambda **kwargs: queue.pop(0))


def _call(name, arguments, call_id="call-1"):
    import json

    return llm.ToolCall(id=call_id, name=name, arguments=json.dumps(arguments))


def test_the_dry_run_returns_the_transcript_and_the_decision(client, db_session, monkeypatch):
    chat = setup_chat(db_session)
    make_model(db_session, chat.institution_id, chat.tenant.user.id)
    _scripted(
        monkeypatch,
        llm.ChatResult(content=None, tool_calls=[_call("respond_to_user", {"messages": ["Olá!"]})]),
    )
    response = client.post(
        f"{BASE}/query",
        headers=_headers(chat.tenant),
        json={
            "query": "Oi",
            "group_id": str(chat.group.id),
            "destination_number": chat.phone,
            "institution_id": str(uuid.uuid4()),  # ignored: the institution is the token's
        },
    ).json()
    assert (response["success"], response["local"]) == (True, "ai_query")
    data = response["data"]
    assert data["outcome"] == "replied"
    assert data["replies"] == ["Olá!"]
    assert data["institution_id"] == str(chat.institution_id)
    assert [message["role"] for message in data["messages"]] == ["user", "assistant", "tool"]
    assert SECRET not in response.__repr__()


def test_the_dry_run_without_a_model_is_a_failure_with_data(client, db_session):
    chat = setup_chat(db_session)
    response = client.post(
        f"{BASE}/query",
        headers=_headers(chat.tenant),
        json={"query": "Oi", "group_id": str(chat.group.id), "destination_number": chat.phone},
    ).json()
    assert response["success"] is False
    assert response["message"] == "No AI model is configured."
    assert response["data"]["outcome"] == "unavailable"


def test_the_dry_run_validates_its_input_in_the_envelope(client, db_session):
    chat = setup_chat(db_session)
    other = make_tenant(db_session)
    headers = _headers(chat.tenant)
    cases = [
        ({"query": " ", "group_id": str(chat.group.id), "destination_number": chat.phone}, "Query must not be blank."),
        ({"query": "x" * 1001, "group_id": str(chat.group.id), "destination_number": chat.phone}, "Query must not exceed 1000 characters."),
        ({"query": "q", "group_id": str(chat.group.id), "destination_number": "841234567"}, "Destination number must be in E.164 format."),
        ({"query": "q", "group_id": "nope", "destination_number": chat.phone}, "Group not found!"),
        ({"query": "q", "group_id": str(other.group.id), "destination_number": chat.phone}, "Group not found!"),
    ]
    for payload, message in cases:
        body = client.post(f"{BASE}/query", headers=headers, json=payload).json()
        assert (body["success"], body["message"]) == (False, message), payload
