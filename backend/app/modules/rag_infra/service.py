"""Business logic of the rag_infra module: documents of a group and the search over them.

Every function takes the institution id (from the caller's JWT, or resolved by the inbound-SMS
flow) and filters on it, so one institution can never read another's documents or passages.
"""

import hashlib
import logging
import os
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from sqlalchemy import delete, exists, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.pagination import PageInfo, PaginationParams, build_page, get_window
from app.integrations.embeddings.client import model_name
from app.integrations.reranker import client as reranker
from app.integrations.storage import client as storage
from app.modules.messaging.enums import GroupStatus
from app.modules.messaging.models import Group
from app.modules.rag_infra import config, search
from app.modules.rag_infra.enums import DocumentStatus
from app.modules.rag_infra.models import Document, DocumentChunk
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)

MAX_DOCUMENT_BYTES = 3 * 1024 * 1024
# Also bounds the search: at most 3 x 2000 chunks (see ingestion.MAX_CHUNKS) are scanned per group.
MAX_DOCUMENTS_PER_GROUP = 3
MAX_RESPONSES = 10
DEFAULT_RESPONSES = 5
INGEST_DOCUMENT_TASK = "ingest_document_task"


# --------------------------------------------------------------------------- errors
class RagInfraError(Exception):
    """Base class of expected business errors. `message` is returned in the envelope."""

    message = "Document error."

    def __init__(self, message: str | None = None) -> None:
        if message is not None:
            self.message = message
        super().__init__(self.message)


class GroupNotFoundError(RagInfraError):
    message = "Group not found!"


class GroupInactiveError(RagInfraError):
    message = "You cannot upload documents to an inactive group!"


class DocumentNotFoundError(RagInfraError):
    message = "Document not found!"


class DuplicateDocumentError(RagInfraError):
    message = "The document already exists!"


class InvalidFileError(RagInfraError):
    message = "Only PDF files are allowed!"


class DocumentLimitError(RagInfraError):
    message = "A group cannot have more than 3 documents!"


class DocumentBusyError(RagInfraError):
    message = "The document is being processed!"


class StoreDocumentError(RagInfraError):
    message = "The document could not be stored!"


class QueueDocumentError(RagInfraError):
    message = "The document could not be queued for processing!"


class InvalidInputError(RagInfraError):
    message = "Invalid input."


# --------------------------------------------------------------------------- helpers
@contextmanager
def _write(db: Session) -> Iterator[None]:
    """Commit on success, roll back before re-raising on any failure."""
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise


def _parse_uuid(value: Any, error: type[RagInfraError]) -> uuid.UUID:
    """Parse a UUID; a malformed value raises the same 'not found' error as an unknown id."""
    if isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(str(value))
    except ValueError:
        raise error() from None


def _clean_filename(raw: str | None) -> str:
    """Keep only the base name, without control characters, at most 255 characters."""
    name = os.path.basename((raw or "").replace("\\", "/")).strip()
    return "".join(ch for ch in name if ch.isprintable())[:255]


def get_group(
    db: Session, institution_id: uuid.UUID, group_id: Any, *, lock: bool = False
) -> Group:
    """Load a group of the institution, or raise `GroupNotFoundError`.

    `lock` takes a row lock until the transaction ends (it serialises uploads to one group).
    """
    gid = _parse_uuid(group_id, GroupNotFoundError)
    stmt = select(Group).where(Group.id == gid, Group.institution_id == institution_id)
    if lock:
        stmt = stmt.with_for_update()
    group = db.scalars(stmt).first()
    if group is None:
        raise GroupNotFoundError()
    return group


def _dispatch_ingestion(document_id: uuid.UUID) -> None:
    """Queue the ingestion by task name (no import of the worker module). Raises on failure."""
    celery_app.send_task(INGEST_DOCUMENT_TASK, args=[str(document_id)], retry=False)


def _discard_object(key: str) -> None:
    """Best-effort removal of a stored PDF. A failure is logged, never raised."""
    try:
        storage.delete_object(key)
    except Exception:
        logger.warning("Could not delete the stored object %s.", key)


# --------------------------------------------------------------------------- documents
def upload_document(
    db: Session,
    institution_id: uuid.UUID,
    user_id: uuid.UUID,
    group_id: Any,
    filename: str | None,
    content: bytes,
) -> tuple[Document, str]:
    """Validate and store a PDF, create the document as PENDING and queue its ingestion.

    Returns the document and the group name. Raises `RagInfraError` subclasses.
    """
    name = _clean_filename(filename)
    if not name.lower().endswith(".pdf"):
        raise InvalidFileError("Only PDF files are allowed!")
    if not content:
        raise InvalidFileError("The file is empty!")
    if len(content) > MAX_DOCUMENT_BYTES:
        raise InvalidFileError("The file exceeds the 3 MB limit!")
    if not content.startswith(b"%PDF-"):
        raise InvalidFileError("Only PDF files are allowed!")

    # The group row stays locked until the commit below, so two uploads to the same group
    # cannot both pass the limit check.
    group = get_group(db, institution_id, group_id, lock=True)
    if group.status != GroupStatus.ACTIVE:
        raise GroupInactiveError()

    digest = hashlib.sha256(content).hexdigest()
    already = db.scalar(
        select(exists().where(Document.group_id == group.id, Document.sha256 == digest))
    )
    if already:
        raise DuplicateDocumentError()
    if count_documents(db, institution_id, group.id) >= MAX_DOCUMENTS_PER_GROUP:
        raise DocumentLimitError()

    document_id = uuid.uuid4()
    key = f"documents/{institution_id}/{group.id}/{document_id}.pdf"
    group_name = group.name
    document = Document(
        id=document_id,
        institution_id=institution_id,
        group_id=group.id,
        filename=name,
        size_bytes=len(content),
        sha256=digest,
        storage_key=key,
        status=DocumentStatus.PENDING,
        embedding_model=model_name(),
        created_by=user_id,
    )
    stored = False
    try:
        db.add(document)
        db.flush()
        storage.put_pdf(key, content)
        stored = True
        db.commit()
    except IntegrityError:
        # A concurrent upload of the same file won the unique (group_id, sha256) race.
        db.rollback()
        raise DuplicateDocumentError() from None
    except storage.StorageError:
        db.rollback()
        raise StoreDocumentError() from None
    except BaseException:
        db.rollback()
        if stored:
            _discard_object(key)
        raise

    try:
        _dispatch_ingestion(document_id)
    except Exception:
        logger.exception("Could not queue the ingestion of document %s.", document_id)
        db.execute(delete(Document).where(Document.id == document_id))
        db.commit()
        _discard_object(key)
        raise QueueDocumentError() from None

    db.refresh(document)
    return document, group_name


def count_documents(db: Session, institution_id: uuid.UUID, group_id: uuid.UUID) -> int:
    """Documents of a group that count towards the limit. A `failed` one does not (unusable)."""
    return db.scalar(
        select(func.count(Document.id)).where(
            Document.institution_id == institution_id,
            Document.group_id == group_id,
            Document.status != DocumentStatus.FAILED,
        )
    )


def list_documents(
    db: Session,
    institution_id: uuid.UUID,
    params: PaginationParams,
    group_id: Any = None,
    statuses: list[DocumentStatus] | None = None,
) -> tuple[list[tuple[Document, str]], PageInfo]:
    """One page of documents with their group name, in one query (newest first)."""
    stmt = (
        select(Document, Group.name)
        .join(Group, Group.id == Document.group_id)
        .where(Document.institution_id == institution_id)
    )
    if group_id is not None:
        stmt = stmt.where(Document.group_id == _parse_uuid(group_id, GroupNotFoundError))
    if statuses:
        stmt = stmt.where(Document.status.in_(statuses))
    limit, offset = get_window(params)
    stmt = stmt.order_by(Document.created_at.desc(), Document.id).limit(limit).offset(offset)
    rows = [(row[0], row[1]) for row in db.execute(stmt).all()]
    return build_page(rows, params)


def get_document(db: Session, institution_id: uuid.UUID, document_id: Any) -> tuple[Document, str]:
    """One document of the institution with its group name."""
    did = _parse_uuid(document_id, DocumentNotFoundError)
    row = db.execute(
        select(Document, Group.name)
        .join(Group, Group.id == Document.group_id)
        .where(Document.id == did, Document.institution_id == institution_id)
    ).first()
    if row is None:
        raise DocumentNotFoundError()
    return row[0], row[1]


def delete_document(db: Session, institution_id: uuid.UUID, document_id: Any) -> None:
    """Delete a document, its chunks (cascade) and its stored PDF.

    The row is locked first. The ingestion takes the same lock before it sets `processing`,
    so the two cannot overlap: a document seen here as `processing` is refused.
    """
    did = _parse_uuid(document_id, DocumentNotFoundError)
    with _write(db):
        document = db.scalars(
            select(Document)
            .where(Document.id == did, Document.institution_id == institution_id)
            .with_for_update()
        ).first()
        if document is None:
            raise DocumentNotFoundError()
        if document.status == DocumentStatus.PROCESSING:
            raise DocumentBusyError()
        key = document.storage_key
        db.execute(delete(Document).where(Document.id == did))
    _discard_object(key)


# --------------------------------------------------------------------------- search
def find_candidates(
    db: Session,
    institution_id: uuid.UUID,
    group_id: uuid.UUID,
    question: str,
    embedded_question: list[float],
) -> list[dict[str, Any]]:
    """Every fused candidate of the group, best first, before the admission rule.

    The semantic ranking uses the vector of the original question. The lexical ranking uses the
    terms derived from it. They are merged with Reciprocal Rank Fusion. Only chunks of `ready`
    documents with this institution id and group id are read. The search runs three statements.
    """
    semantic = search.semantic_search(db, institution_id, group_id, embedded_question)
    lexical = search.lexical_search(db, institution_id, group_id, question)
    fused = search.fuse_rankings(
        [[hit.chunk_id for hit in semantic], [hit.chunk_id for hit in lexical]],
        [config.fusion_weight_semantic(), config.fusion_weight_lexical()],
    )
    if not fused:
        return []

    # One statement reads the text and the cosine of every fused candidate.
    distance = DocumentChunk.embedding.cosine_distance(embedded_question)
    rows = db.execute(
        select(
            DocumentChunk.id,
            DocumentChunk.document_id,
            Document.filename,
            DocumentChunk.content,
            DocumentChunk.section_path,
            DocumentChunk.page_start,
            DocumentChunk.page_end,
            DocumentChunk.role,
            (1 - distance).label("cosine"),
        )
        .join(Document, Document.id == DocumentChunk.document_id)
        .where(
            DocumentChunk.id.in_([chunk_id for chunk_id, _ in fused]),
            DocumentChunk.institution_id == institution_id,
            DocumentChunk.group_id == group_id,
        )
    ).all()
    details = {row.id: row for row in rows}
    coverage = {hit.chunk_id: hit.coverage for hit in lexical}

    candidates: list[dict[str, Any]] = []
    for chunk_id, score in fused:
        row = details.get(chunk_id)
        if row is None:
            continue
        chunk_coverage = coverage.get(chunk_id)
        candidates.append(
            {
                "chunk_id": row.id,
                "document_id": row.document_id,
                "filename": row.filename,
                "content": row.content,
                "similarity": round(float(row.cosine), 4),
                "lexical_coverage": None if chunk_coverage is None else round(chunk_coverage, 4),
                "score": round(score, 6),
                "section": row.section_path,
                "page_start": row.page_start,
                "page_end": row.page_end,
                "role": row.role.value,
            }
        )
    return rerank_candidates(question, candidates)


def rerank_candidates(question: str, candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Reorder the first `RAG_RERANK_TOP_N` candidates with the reranker, when one is set.

    The scored candidates get a `rerank_score`. In `replace` mode they are ordered by it alone, in
    `fuse` mode by Reciprocal Rank Fusion of the fusion order and the reranker order. Candidates
    beyond the top N keep their place after them. Any failure of the reranker leaves the order of
    the fusion as it was: the search never fails because of an optional model.
    """
    if not reranker.enabled() or len(candidates) < 2:
        return candidates
    head = candidates[: config.rerank_top_n()]
    tail = candidates[len(head) :]
    try:
        scores = reranker.score(question, [item["content"] for item in head])
    except reranker.RerankerError:
        logger.warning("The reranker failed. The order of the fusion is kept.", exc_info=True)
        return candidates
    for item, value in zip(head, scores, strict=True):
        item["rerank_score"] = round(value, 4)
    by_reranker = sorted(head, key=lambda item: (-item["rerank_score"], item["chunk_id"]))
    if config.rerank_mode() == "fuse":
        merged = search.fuse_rankings(
            [[item["chunk_id"] for item in head], [item["chunk_id"] for item in by_reranker]]
        )
        position = {chunk_id: index for index, (chunk_id, _) in enumerate(merged)}
        by_reranker = sorted(head, key=lambda item: position[item["chunk_id"]])
    return by_reranker + tail


def apply_admission(
    candidates: list[dict[str, Any]],
    max_responses: int,
    min_similarity: float | None,
    min_coverage: float | None,
) -> list[dict[str, Any]]:
    """The admission rule.

    A candidate is returned if its cosine reaches `min_similarity` or its lexical coverage reaches
    `min_coverage`. A switched-off (None) condition cannot admit a candidate, and with both
    switched off every candidate is admitted.
    """
    gated = min_similarity is not None or min_coverage is not None
    results: list[dict[str, Any]] = []
    for item in candidates:
        coverage = item["lexical_coverage"]
        by_cosine = min_similarity is not None and item["similarity"] >= min_similarity
        by_coverage = min_coverage is not None and coverage is not None and coverage >= min_coverage
        if gated and not (by_cosine or by_coverage):
            continue
        results.append(item)
        if len(results) == max_responses:
            break
    return results


def admit_candidates(candidates: list[dict[str, Any]], max_responses: int) -> list[dict[str, Any]]:
    """The admission rule with the thresholds of `config` (RAG_MIN_SIMILARITY and others)."""
    return apply_admission(
        candidates, max_responses, config.min_similarity(), config.min_lexical_coverage()
    )


def search_response(
    db: Session,
    institution_id: uuid.UUID,
    group_id: uuid.UUID,
    question: str,
    embedded_question: list[float],
    max_responses: int = DEFAULT_RESPONSES,
) -> list[dict[str, Any]]:
    """Return the passages of one group that best answer a question, best first.

    Hybrid search: a semantic ranking (cosine of the embeddings) and a lexical ranking (BM25 over
    the stored terms) are merged with Reciprocal Rank Fusion, then the admission rule keeps the
    passages that are close enough in meaning or that hold enough of the question's rare terms.
    A group without documents, or without an admitted candidate, gives an empty list.

    This function has no JWT: the inbound-SMS flow calls it with the ids it resolved itself.
    """
    if not 1 <= max_responses <= MAX_RESPONSES:
        raise InvalidInputError(f"max_responses must be between 1 and {MAX_RESPONSES}.")
    candidates = find_candidates(db, institution_id, group_id, question, embedded_question)
    return admit_candidates(candidates, max_responses)
