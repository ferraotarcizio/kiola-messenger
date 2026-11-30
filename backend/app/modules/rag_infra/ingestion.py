"""Document ingestion: extract text, cut chunks, embed them and store them with their terms.

Runs inside the Celery task `ingest_document_task`. Progress is committed after every batch,
so the page can show the real percentage.
"""

import logging
import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, insert, select, update
from sqlalchemy.orm import Session

from app.integrations.embeddings.client import embed_documents
from app.integrations.storage import client as storage
from app.modules.rag_infra.chunking import Chunk, chunk_blocks
from app.modules.rag_infra.enums import ChunkRole, DocumentStatus
from app.modules.rag_infra.extraction import PermanentTextError, extract_document
from app.modules.rag_infra.lexical import terms_of, tokenize
from app.modules.rag_infra.models import Document, DocumentChunk, DocumentChunkTerm

logger = logging.getLogger(__name__)

# Small on purpose: progress is committed after each batch, and the batch size does not change the
# throughput (measured: 1.1 s per chunk with batches of 2, 4, 8 and 16), so 4 gives the bar an
# update about every 4 seconds instead of every 18.
EMBED_BATCH_SIZE = 4
MAX_CHUNKS = 2000


class PermanentIngestionError(Exception):
    """A document that can never be processed. It is not retried. `message` is user-facing."""

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


def _chunk_rows(
    batch: list[Chunk],
    vectors: list[list[float]],
    offset: int,
    document_id: uuid.UUID,
    institution_id: uuid.UUID,
    group_id: uuid.UUID,
) -> tuple[list[dict], list[dict]]:
    """The rows of the chunks of one batch and of their terms.

    The terms and the token count come from the content, the same text that was embedded.
    """
    chunk_rows: list[dict] = []
    term_rows: list[dict] = []
    for position, (chunk, vector) in enumerate(zip(batch, vectors, strict=True)):
        chunk_id = uuid.uuid4()
        indexed = chunk.content
        chunk_rows.append(
            {
                "id": chunk_id,
                "document_id": document_id,
                "institution_id": institution_id,
                "group_id": group_id,
                "chunk_index": offset + position,
                "content": chunk.content,
                "token_count": len(tokenize(indexed)),
                "embedding": vector,
                "section_path": chunk.section_path or None,
                "page_start": chunk.page_start,
                "page_end": chunk.page_end,
                "role": ChunkRole[chunk.role.upper()],
            }
        )
        term_rows.extend(
            {
                "chunk_id": chunk_id,
                "institution_id": institution_id,
                "group_id": group_id,
                "term": term,
                "tf": count,
            }
            for term, count in terms_of(indexed).items()
        )
    return chunk_rows, term_rows


def run_ingestion(
    db: Session,
    document_id: uuid.UUID,
    *,
    fetch: Callable[[str], bytes] = storage.get_object_bytes,
    embed: Callable[[list[str]], list[list[float]]] = embed_documents,
) -> bool:
    """Process one document. Returns False when it no longer exists.

    Safe to run again after a failed attempt: it starts clean by removing earlier chunks (their
    terms go with them, through the cascade). Raises `PermanentIngestionError` for a document
    that can never succeed. Any other exception is temporary, and the task retries it.
    """
    document = db.scalars(
        select(Document).where(Document.id == document_id).with_for_update()
    ).first()
    if document is None:
        logger.info("Document %s no longer exists; nothing to ingest.", document_id)
        return False
    if document.status == DocumentStatus.READY:
        return True

    storage_key = document.storage_key
    institution_id, group_id = document.institution_id, document.group_id
    document.status = DocumentStatus.PROCESSING
    document.error = None
    document.chunk_count = 0
    document.processed_chunks = 0
    db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == document_id))
    db.commit()

    try:
        extracted = extract_document(fetch(storage_key))
        chunks = chunk_blocks(extracted.blocks)
    except PermanentTextError as exc:
        raise PermanentIngestionError(exc.message) from None
    if not chunks:
        raise PermanentIngestionError("The PDF has no extractable text.")
    if len(chunks) > MAX_CHUNKS:
        raise PermanentIngestionError("The PDF has too much text.")

    db.execute(
        update(Document)
        .where(Document.id == document_id)
        .values(chunk_count=len(chunks), meta=extracted.metadata)
    )
    db.commit()

    for offset in range(0, len(chunks), EMBED_BATCH_SIZE):
        batch = chunks[offset : offset + EMBED_BATCH_SIZE]
        chunk_rows, term_rows = _chunk_rows(
            batch,
            embed([chunk.content for chunk in batch]),
            offset,
            document_id,
            institution_id,
            group_id,
        )
        db.execute(insert(DocumentChunk), chunk_rows)
        db.execute(insert(DocumentChunkTerm), term_rows)
        db.execute(
            update(Document)
            .where(Document.id == document_id)
            .values(processed_chunks=offset + len(batch))
        )
        db.commit()

    db.execute(
        update(Document)
        .where(Document.id == document_id)
        .values(status=DocumentStatus.READY, error=None)
    )
    db.commit()
    return True


def mark_failed(db: Session, document_id: uuid.UUID, message: str) -> None:
    """Set a document to `failed` and drop its partial chunks."""
    db.rollback()
    failed_id = db.scalar(
        update(Document)
        .where(Document.id == document_id, Document.status != DocumentStatus.READY)
        .values(status=DocumentStatus.FAILED, error=message[:255])
        .returning(Document.id)
    )
    # A document that is already `ready` keeps its chunks.
    if failed_id is not None:
        db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == failed_id))
    db.commit()


def fail_stalled_documents(db: Session, minutes: int = 10) -> int:
    """Fail documents `processing` with no progress update for `minutes`. Returns how many."""
    cutoff = datetime.now(UTC) - timedelta(minutes=minutes)
    ids = db.scalars(
        update(Document)
        .where(Document.status == DocumentStatus.PROCESSING, Document.updated_at < cutoff)
        .values(status=DocumentStatus.FAILED, error="Processing was interrupted.")
        .returning(Document.id)
    ).all()
    if ids:
        db.execute(delete(DocumentChunk).where(DocumentChunk.document_id.in_(ids)))
    db.commit()
    return len(ids)
