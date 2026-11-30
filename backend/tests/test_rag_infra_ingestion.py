"""Ingestion pipeline (design properties 6, 7 and 14), with a fake embedder: no model is loaded."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import delete, func, select, update

from app.modules.rag_infra import ingestion
from app.modules.rag_infra.enums import DocumentStatus
from app.modules.rag_infra.lexical import terms_of, tokenize
from app.modules.rag_infra.models import Document, DocumentChunk, DocumentChunkTerm
from tests.rag_factory import (
    fake_embed,
    make_chunk,
    make_document,
    make_pdf,
    make_tenant,
    sentence_lines,
)


def _chunk_rows(db, document):
    return db.execute(
        select(DocumentChunk.chunk_index, DocumentChunk.content)
        .where(DocumentChunk.document_id == document.id)
        .order_by(DocumentChunk.chunk_index)
    ).all()


def _reload(db, document):
    db.expire_all()
    return db.get(Document, document.id)


def _long_pdf() -> bytes:
    """A PDF with about 25 chunks, so that several embedding batches are needed."""
    lines = sentence_lines(100)
    return make_pdf([lines[i : i + 25] for i in range(0, 100, 25)])


def test_extract_errors_become_permanent_failures(db_session):
    tenant = make_tenant(db_session)
    document = make_document(db_session, tenant, status=DocumentStatus.PENDING)
    with pytest.raises(ingestion.PermanentIngestionError) as info:
        ingestion.run_ingestion(
            db_session, document.id, fetch=lambda key: b"%PDF-1.4 not a pdf", embed=fake_embed
        )
    assert info.value.message == "The PDF could not be read."


def test_ingestion_makes_the_document_ready_with_consistent_progress(db_session):
    tenant = make_tenant(db_session)
    document = make_document(db_session, tenant, status=DocumentStatus.PENDING)
    pdf = _long_pdf()
    batches: list[int] = []

    def embed(texts):
        batches.append(len(texts))
        return fake_embed(texts)

    assert ingestion.run_ingestion(db_session, document.id, fetch=lambda key: pdf, embed=embed)

    document = _reload(db_session, document)
    rows = _chunk_rows(db_session, document)
    assert document.status == DocumentStatus.READY
    assert document.error is None
    assert document.chunk_count == document.processed_chunks == len(rows)
    assert len(rows) > ingestion.EMBED_BATCH_SIZE
    assert [row.chunk_index for row in rows] == list(range(len(rows)))
    assert max(batches) <= ingestion.EMBED_BATCH_SIZE and len(batches) > 1


def test_every_chunk_is_stored_with_its_token_count_and_terms(db_session):
    tenant = make_tenant(db_session)
    document = make_document(db_session, tenant, status=DocumentStatus.PENDING)
    pdf = make_pdf([sentence_lines(8)])
    ingestion.run_ingestion(db_session, document.id, fetch=lambda key: pdf, embed=fake_embed)

    chunks = db_session.scalars(
        select(DocumentChunk).where(DocumentChunk.document_id == document.id)
    ).all()
    assert chunks
    for chunk in chunks:
        stored = {
            row.term: row.tf
            for row in db_session.scalars(
                select(DocumentChunkTerm).where(DocumentChunkTerm.chunk_id == chunk.id)
            )
        }
        assert chunk.token_count == len(tokenize(chunk.content)) > 0
        assert stored == dict(terms_of(chunk.content))
        terms = db_session.scalars(
            select(DocumentChunkTerm).where(DocumentChunkTerm.chunk_id == chunk.id)
        ).all()
        assert {(t.institution_id, t.group_id) for t in terms} == {
            (chunk.institution_id, chunk.group_id)
        }


def test_progress_is_committed_after_every_batch(db_session):
    tenant = make_tenant(db_session)
    document = make_document(db_session, tenant, status=DocumentStatus.PENDING)
    pdf = _long_pdf()
    seen: list[int] = []

    def embed(texts):
        db_session.expire_all()
        seen.append(db_session.get(Document, document.id).processed_chunks)
        return fake_embed(texts)

    ingestion.run_ingestion(db_session, document.id, fetch=lambda key: pdf, embed=embed)
    assert seen[0] == 0
    assert seen == sorted(seen) and len(set(seen)) == len(seen)
    assert all(value % ingestion.EMBED_BATCH_SIZE == 0 for value in seen)


def test_pdf_without_text_is_a_permanent_failure(db_session):
    tenant = make_tenant(db_session)
    document = make_document(db_session, tenant, status=DocumentStatus.PENDING)
    pdf = make_pdf([[]])
    with pytest.raises(ingestion.PermanentIngestionError) as info:
        ingestion.run_ingestion(db_session, document.id, fetch=lambda key: pdf, embed=fake_embed)
    assert info.value.message == "The PDF has no extractable text."

    ingestion.mark_failed(db_session, document.id, info.value.message)
    document = _reload(db_session, document)
    assert document.status == DocumentStatus.FAILED
    assert document.error == "The PDF has no extractable text."


def test_a_retry_after_a_failed_attempt_leaves_no_duplicate_chunks_or_terms(db_session):
    tenant = make_tenant(db_session)
    document = make_document(db_session, tenant, status=DocumentStatus.PENDING)
    pdf = _long_pdf()
    calls = {"count": 0}

    def flaky(texts):
        calls["count"] += 1
        if calls["count"] == 2:
            raise RuntimeError("temporary")
        return fake_embed(texts)

    with pytest.raises(RuntimeError):
        ingestion.run_ingestion(db_session, document.id, fetch=lambda key: pdf, embed=flaky)
    partial = _reload(db_session, document)
    assert 0 < partial.processed_chunks < partial.chunk_count
    assert partial.status == DocumentStatus.PROCESSING

    assert ingestion.run_ingestion(db_session, document.id, fetch=lambda key: pdf, embed=fake_embed)
    document = _reload(db_session, document)
    rows = _chunk_rows(db_session, document)
    assert document.status == DocumentStatus.READY
    assert [row.chunk_index for row in rows] == list(range(document.chunk_count))
    # Every term row belongs to a chunk that exists now (the first attempt's terms went with it).
    orphans = db_session.scalar(
        select(func.count())
        .select_from(DocumentChunkTerm)
        .where(DocumentChunkTerm.chunk_id.not_in(select(DocumentChunk.id)))
    )
    assert orphans == 0


def test_ingestion_of_a_missing_document_ends_quietly(db_session):
    found = ingestion.run_ingestion(db_session, uuid.uuid4(), fetch=lambda k: b"", embed=fake_embed)
    assert found is False


def test_progress_never_exceeds_the_chunk_count(db_session):
    """The CHECK constraint backs property 6 even for code that writes progress by hand."""
    from sqlalchemy.exc import IntegrityError

    tenant = make_tenant(db_session)
    document = make_document(db_session, tenant, chunk_count=2, processed_chunks=0)
    with pytest.raises(IntegrityError):
        db_session.execute(
            update(Document).where(Document.id == document.id).values(processed_chunks=3)
        )


def test_mark_failed_drops_partial_chunks_but_never_touches_a_ready_document(db_session):
    tenant = make_tenant(db_session)
    partial = make_document(db_session, tenant, status=DocumentStatus.PROCESSING)
    make_chunk(db_session, partial, 0, "half", fake_embed(["a"])[0])
    ready = make_document(db_session, tenant, status=DocumentStatus.READY)
    make_chunk(db_session, ready, 0, "whole", fake_embed(["b"])[0])

    ingestion.mark_failed(db_session, partial.id, "boom")
    ingestion.mark_failed(db_session, ready.id, "boom")

    assert _reload(db_session, partial).status == DocumentStatus.FAILED
    assert _chunk_rows(db_session, partial) == []
    assert _reload(db_session, ready).status == DocumentStatus.READY
    assert len(_chunk_rows(db_session, ready)) == 1


def test_deleting_a_chunk_removes_its_terms(db_session):
    tenant = make_tenant(db_session)
    document = make_document(db_session, tenant)
    make_chunk(db_session, document, 0, "alpha beta gamma", fake_embed(["a"])[0])
    assert db_session.scalar(select(func.count()).select_from(DocumentChunkTerm)) > 0

    db_session.execute(delete(DocumentChunk).where(DocumentChunk.document_id == document.id))
    db_session.commit()
    assert db_session.scalar(select(func.count()).select_from(DocumentChunkTerm)) == 0


# --------------------------------------------------------------------------- watchdog
def test_watchdog_fails_only_documents_without_recent_progress(db_session):
    tenant = make_tenant(db_session)
    stalled = make_document(db_session, tenant, status=DocumentStatus.PROCESSING)
    active = make_document(db_session, tenant, status=DocumentStatus.PROCESSING)
    queued = make_document(db_session, tenant, status=DocumentStatus.PENDING)
    old = datetime.now(UTC) - timedelta(minutes=11)
    db_session.execute(
        update(Document).where(Document.id.in_([stalled.id, queued.id])).values(updated_at=old)
    )
    make_chunk(db_session, stalled, 0, "half", fake_embed(["a"])[0])

    assert ingestion.fail_stalled_documents(db_session, minutes=10) == 1

    assert _reload(db_session, stalled).status == DocumentStatus.FAILED
    assert _reload(db_session, stalled).error == "Processing was interrupted."
    assert _reload(db_session, active).status == DocumentStatus.PROCESSING
    assert _reload(db_session, queued).status == DocumentStatus.PENDING
    assert db_session.scalar(select(func.count()).select_from(DocumentChunk)) == 0
