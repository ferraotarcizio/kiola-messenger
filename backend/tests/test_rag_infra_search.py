"""Search over the passages of one group: isolation, ordering, limits (design properties 1 to 4)."""
import uuid

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from sqlalchemy import text

from app.modules.rag_infra import service
from app.modules.rag_infra.enums import DocumentStatus
from tests.rag_factory import axis, blend, make_chunk, make_document, make_tenant

QUESTION = axis(0)


@pytest.fixture(autouse=True)
def _low_threshold(monkeypatch):
    monkeypatch.setenv("RAG_MIN_SIMILARITY", "0.30")


def _search(db, tenant, group=None, k=3, institution_id=None, vector=None, text=""):
    """The semantic search alone: `text` is empty, so the lexical ranking has no terms."""
    group = group or tenant.group
    return service.search_response(
        db, institution_id or tenant.institution.id, group.id, text, vector or QUESTION, k
    )


def test_group_without_documents_returns_empty_list(db_session):
    tenant = make_tenant(db_session)
    assert _search(db_session, tenant) == []


def test_search_never_crosses_groups_or_institutions(db_session):
    tenant_a = make_tenant(db_session, ("A1", "A2"))
    tenant_b = make_tenant(db_session, ("B1",))
    for tenant, group, label in (
        (tenant_a, tenant_a.groups[0], "a1"),
        (tenant_a, tenant_a.groups[1], "a2"),
        (tenant_b, tenant_b.groups[0], "b1"),
    ):
        document = make_document(db_session, tenant, group=group, filename=f"{label}.pdf")
        make_chunk(db_session, document, 0, f"text of {label}", axis(0))

    own = _search(db_session, tenant_a, tenant_a.groups[0])
    assert [item["filename"] for item in own] == ["a1.pdf"]

    # A forged pair: the group of A with the institution of B, and the reverse.
    forged = _search(
        db_session, tenant_a, tenant_a.groups[0], institution_id=tenant_b.institution.id
    )
    assert forged == []
    assert _search(db_session, tenant_b, tenant_a.groups[0]) == []


def test_only_ready_documents_are_searched(db_session):
    tenant = make_tenant(db_session)
    for status in (DocumentStatus.PENDING, DocumentStatus.PROCESSING, DocumentStatus.FAILED):
        document = make_document(db_session, tenant, status=status)
        make_chunk(db_session, document, 0, "partial", axis(0))
    assert _search(db_session, tenant) == []

    ready = make_document(db_session, tenant, status=DocumentStatus.READY, filename="ok.pdf")
    make_chunk(db_session, ready, 0, "complete", axis(0))
    assert [item["filename"] for item in _search(db_session, tenant)] == ["ok.pdf"]


def test_results_are_ordered_limited_and_above_the_threshold(db_session):
    tenant = make_tenant(db_session)
    document = make_document(db_session, tenant)
    weights = [0.95, 0.80, 0.60, 0.40, 0.10]
    for index, weight in enumerate(weights):
        make_chunk(db_session, document, index, f"chunk {index}", blend(weight))

    results = _search(db_session, tenant, k=10)
    assert [item["content"] for item in results] == ["chunk 0", "chunk 1", "chunk 2", "chunk 3"]
    similarities = [item["similarity"] for item in results]
    assert similarities == pytest.approx([0.95, 0.80, 0.60, 0.40], abs=1e-3)
    assert len(_search(db_session, tenant, k=2)) == 2


@pytest.mark.parametrize("bad", [0, -1, 11])
def test_max_responses_out_of_range_is_rejected(db_session, bad):
    tenant = make_tenant(db_session)
    with pytest.raises(service.InvalidInputError):
        _search(db_session, tenant, k=bad)


def test_search_runs_at_most_three_statements(db_session, statement_counter):
    tenant = make_tenant(db_session)
    document = make_document(db_session, tenant)
    make_chunk(db_session, document, 0, "alpha beta", axis(0))
    institution_id, group_id = tenant.institution.id, tenant.group.id  # load before counting

    statement_counter.reset()
    service.search_response(db_session, institution_id, group_id, "", QUESTION, 3)
    assert statement_counter.count == 2  # semantic + details; no words, so no lexical statement

    statement_counter.reset()
    service.search_response(db_session, institution_id, group_id, "alpha beta", QUESTION, 3)
    assert statement_counter.count == 3  # semantic + lexical + details


@settings(
    max_examples=15,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
@given(
    weights=st.lists(st.floats(min_value=0.0, max_value=1.0), min_size=0, max_size=8),
    k=st.integers(min_value=1, max_value=10),
)
def test_property_bounded_ordered_and_scoped(session_scope, weights, k):
    with session_scope() as db:
        tenant = make_tenant(db, ("Own", "Other"))
        own = make_document(db, tenant, group=tenant.groups[0])
        other = make_document(db, tenant, group=tenant.groups[1])
        for index, weight in enumerate(weights):
            make_chunk(db, own, index, f"own {index}", blend(weight))
        make_chunk(db, other, 0, "other", axis(0))

        results = service.search_response(
            db, tenant.institution.id, tenant.groups[0].id, "", QUESTION, k
        )

        assert len(results) <= k
        similarities = [item["similarity"] for item in results]
        assert similarities == sorted(similarities, reverse=True)
        assert all(value >= 0.30 - 1e-3 for value in similarities)
        assert all(item["content"].startswith("own") for item in results)
        expected = sum(1 for weight in weights if weight >= 0.30 + 1e-3)
        assert len(results) >= min(k, expected)


def test_unknown_group_check_uses_the_institution(db_session):
    tenant_a = make_tenant(db_session)
    tenant_b = make_tenant(db_session)
    with pytest.raises(service.GroupNotFoundError):
        service.get_group(db_session, tenant_b.institution.id, tenant_a.group.id)
    with pytest.raises(service.GroupNotFoundError):
        service.get_group(db_session, tenant_a.institution.id, "not-a-uuid")
    with pytest.raises(service.GroupNotFoundError):
        service.get_group(db_session, tenant_a.institution.id, uuid.uuid4())


def test_chunk_columns_cannot_drift_from_the_document(db_session):
    """The composite FK rejects a chunk whose institution or group differs from its document."""
    from sqlalchemy.exc import IntegrityError

    tenant_a = make_tenant(db_session)
    tenant_b = make_tenant(db_session)
    document = make_document(db_session, tenant_a)
    with pytest.raises(IntegrityError):
        db_session.execute(
            text(
                "INSERT INTO document_chunks (id, document_id, institution_id, group_id, "
                "chunk_index, content, embedding) VALUES (:id, :d, :i, :g, 0, 'x', :e)"
            ),
            {
                "id": uuid.uuid4(),
                "d": document.id,
                "i": tenant_b.institution.id,
                "g": document.group_id,
                "e": str(axis(0)),
            },
        )
