"""Celery tasks of the rag_infra module."""

import gc
import logging
import os
import uuid

from app.db import registry  # noqa: F401  (the worker loads no routers, so import all models)
from app.db.session import SessionLocal
from app.integrations.embeddings.client import release_model
from app.modules.rag_infra import ingestion
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)

FAILURE_MESSAGE = "Processing failed. Please add the document again."


@celery_app.task(name="ingest_document_task", bind=True, max_retries=1, default_retry_delay=10)
def ingest_document_task(self, document_id: str) -> None:
    """Ingest one document. Two attempts at most, then the document becomes `failed`.

    The worker for the `rag` queue runs one process and replaces it after each task, so the
    model's memory returns to the system. The `finally` block also frees it explicitly.
    """
    doc_id = uuid.UUID(str(document_id))
    db = SessionLocal()
    try:
        ingestion.run_ingestion(db, doc_id)
    except ingestion.PermanentIngestionError as exc:
        logger.info("Document %s cannot be processed: %s", doc_id, exc.message)
        ingestion.mark_failed(db, doc_id, exc.message)
    except Exception as exc:
        db.rollback()
        if self.request.retries < self.max_retries:
            logger.warning("Ingestion of %s failed (%s); retrying.", doc_id, type(exc).__name__)
            raise self.retry(exc=exc) from exc
        logger.exception("Ingestion of %s failed for good.", doc_id)
        ingestion.mark_failed(db, doc_id, FAILURE_MESSAGE)
    finally:
        db.close()
        release_model()
        gc.collect()


@celery_app.task(name="fail_stalled_documents_task")
def fail_stalled_documents_task() -> int:
    """Fail documents stuck in `processing` (a crashed worker). Runs every minute (Celery Beat)."""
    minutes = int(os.getenv("RAG_STALL_MINUTES", "10"))
    db = SessionLocal()
    try:
        return ingestion.fail_stalled_documents(db, minutes=minutes)
    except Exception:
        db.rollback()
        logger.exception("The stalled-document check failed.")
        return 0
    finally:
        db.close()
