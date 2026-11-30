"""HTTP layer of the rag_infra module: envelope, identity from the JWT, validation (property 9)."""
import uuid

import pytest
from fastapi.testclient import TestClient

from app.core.security import create_access_token
from app.integrations.storage import client as storage
from app.main import app
from app.modules.rag_infra import router as rag_router
from app.modules.rag_infra import service
from app.modules.rag_infra.enums import DocumentStatus
from tests.rag_factory import axis, make_chunk, make_document, make_tenant

BASE = "/api/v1/rag-infra"
PDF = b"%PDF-1.4\n% a tiny body\n"


@pytest.fixture
def client(api_db_override):
    return TestClient(app)


@pytest.fixture(autouse=True)
def _no_outside_world(monkeypatch):
    monkeypatch.setattr(storage, "put_pdf", lambda key, data: None)
    monkeypatch.setattr(storage, "delete_object", lambda key: None)
    monkeypatch.setattr(service, "_dispatch_ingestion", lambda document_id: None)
    monkeypatch.setenv("RAG_MIN_SIMILARITY", "0.30")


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


def _upload(client, tenant, group, content=PDF, filename="guide.pdf", headers=None):
    return client.post(
        f"{BASE}/upload-documents",
        headers=headers or _headers(tenant),
        data={"group_id": str(group.id)},
        files={"file": (filename, content, "application/pdf")},
    )


def test_every_route_needs_a_member_token(client):
    for method, path in (
        ("post", "/upload-documents"),
        ("get", "/documents"),
        ("get", f"/documents/{uuid.uuid4()}"),
        ("delete", f"/documents/{uuid.uuid4()}"),
        ("post", "/responses"),
    ):
        response = getattr(client, method)(BASE + path)
        assert response.status_code == 401
        assert response.json()["detail"]["local"] == "permission"


def test_platform_admin_without_institution_is_refused(client, db_session):
    tenant = make_tenant(db_session)
    response = client.get(f"{BASE}/documents", headers=_headers(tenant, "admin_major"))
    assert response.status_code == 401


def test_upload_success_and_duplicate_use_the_envelope(client, db_session):
    tenant = make_tenant(db_session)
    first = _upload(client, tenant, tenant.group).json()
    assert first["success"] is True
    assert first["local"] == "upload_documents"
    assert first["data"]["status"] == "pending"
    assert first["data"]["group_name"] == tenant.group.name

    second = _upload(client, tenant, tenant.group).json()
    assert second == {
        "success": False,
        "message": "The document already exists!",
        "local": "upload_documents",
        "data": None,
    }


def test_upload_rejections_use_the_envelope(client, db_session):
    tenant = make_tenant(db_session)
    wrong_type = _upload(client, tenant, tenant.group, filename="a.docx").json()
    assert (wrong_type["success"], wrong_type["message"]) == (False, "Only PDF files are allowed!")

    unknown = _upload(client, tenant, type("G", (), {"id": uuid.uuid4()})()).json()
    assert (unknown["success"], unknown["message"]) == (False, "Group not found!")


def test_an_operator_can_upload_too(client, db_session):
    tenant = make_tenant(db_session)
    body = _upload(client, tenant, tenant.group, headers=_headers(tenant, "operator")).json()
    assert body["success"] is True


def test_listing_a_document_of_another_institution_is_impossible(client, db_session):
    tenant_a = make_tenant(db_session)
    tenant_b = make_tenant(db_session)
    document = make_document(db_session, tenant_a)

    own = client.get(f"{BASE}/documents/{document.id}", headers=_headers(tenant_a)).json()
    assert own["success"] and own["data"]["id"] == str(document.id)

    foreign = client.get(f"{BASE}/documents/{document.id}", headers=_headers(tenant_b)).json()
    assert (foreign["success"], foreign["message"]) == (False, "Document not found!")
    listing = client.get(f"{BASE}/documents", headers=_headers(tenant_b)).json()
    assert listing["success"] and listing["data"] == []
    deleted = client.delete(f"{BASE}/documents/{document.id}", headers=_headers(tenant_b)).json()
    assert (deleted["success"], deleted["local"]) == (False, "document_delete")


def test_list_filters_by_repeated_status_and_validates_page_size(client, db_session):
    tenant = make_tenant(db_session)
    make_document(db_session, tenant, status=DocumentStatus.READY, filename="done.pdf")
    make_document(db_session, tenant, status=DocumentStatus.PENDING, filename="queued.pdf")
    make_document(db_session, tenant, status=DocumentStatus.PROCESSING, filename="busy.pdf")

    body = client.get(
        f"{BASE}/documents?status=pending&status=processing", headers=_headers(tenant)
    ).json()
    assert sorted(item["filename"] for item in body["data"]) == ["busy.pdf", "queued.pdf"]
    assert body["pagination"]["has_next"] is False

    too_big = client.get(f"{BASE}/documents?page_size=101", headers=_headers(tenant))
    assert too_big.status_code == 422


def test_delete_through_the_api(client, db_session):
    tenant = make_tenant(db_session)
    document = make_document(db_session, tenant)
    body = client.delete(f"{BASE}/documents/{document.id}", headers=_headers(tenant)).json()
    assert body == {
        "success": True,
        "message": "Document deleted successfully!",
        "local": "document_delete",
    }
    again = client.get(f"{BASE}/documents/{document.id}", headers=_headers(tenant)).json()
    assert again["success"] is False


# --------------------------------------------------------------------------- responses
def test_responses_embeds_the_question_and_searches_only_the_given_group(
    client, db_session, monkeypatch
):
    asked: list[str] = []
    monkeypatch.setattr(rag_router, "embed_question", lambda q: asked.append(q) or axis(0))
    tenant = make_tenant(db_session, ("Mine", "Other"))
    mine = make_document(db_session, tenant, group=tenant.groups[0], filename="mine.pdf")
    other = make_document(db_session, tenant, group=tenant.groups[1], filename="other.pdf")
    make_chunk(db_session, mine, 0, "plant in November", axis(0))
    make_chunk(db_session, other, 0, "plant in May", axis(0))

    response = client.post(
        f"{BASE}/responses",
        headers=_headers(tenant),
        json={"group_id": str(tenant.groups[0].id), "question": "  When to plant?  "},
    ).json()

    assert asked == ["When to plant?"]
    assert response["success"] and response["local"] == "responses"
    assert [item["filename"] for item in response["data"]] == ["mine.pdf"]
    # Property 24: the fields of the first version stay, with the same names. New ones are added.
    original = {
        "chunk_id",
        "document_id",
        "filename",
        "content",
        "similarity",
        "lexical_coverage",
        "score",
    }
    item = response["data"][0]
    assert original <= set(item)
    assert set(item) - original <= {"section", "page_start", "page_end", "role", "rerank_score"}
    assert isinstance(item["similarity"], float) and isinstance(item["score"], float)


def test_responses_with_no_documents_is_a_successful_empty_answer(client, db_session, monkeypatch):
    monkeypatch.setattr(rag_router, "embed_question", lambda q: axis(0))
    tenant = make_tenant(db_session)
    body = client.post(
        f"{BASE}/responses",
        headers=_headers(tenant),
        json={"group_id": str(tenant.group.id), "question": "anything"},
    ).json()
    assert body["success"] is True and body["data"] == []
    assert body["message"] == "No relevant passages found."


def test_responses_ignores_an_institution_id_in_the_body_and_never_loads_the_model_for_a_bad_group(
    client, db_session, monkeypatch
):
    def boom(question):
        raise AssertionError("the model must not run for an unknown group")

    monkeypatch.setattr(rag_router, "embed_question", boom)
    tenant_a = make_tenant(db_session)
    tenant_b = make_tenant(db_session)
    body = client.post(
        f"{BASE}/responses",
        headers=_headers(tenant_b),
        json={
            "group_id": str(tenant_a.group.id),
            "institution_id": str(tenant_a.institution.id),
            "question": "hello",
        },
    ).json()
    assert (body["success"], body["message"]) == (False, "Group not found!")


@pytest.mark.parametrize(
    "payload",
    [
        {"question": "   "},
        {"question": "x" * 1001},
        {"question": "ok", "max_responses": 0},
        {"question": "ok", "max_responses": 11},
    ],
)
def test_responses_validates_the_body(client, db_session, payload):
    tenant = make_tenant(db_session)
    response = client.post(
        f"{BASE}/responses",
        headers=_headers(tenant),
        json={"group_id": str(tenant.group.id), **payload},
    )
    assert response.status_code == 422
