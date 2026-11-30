"""Celery application instance for Kiola Messenger background tasks."""

import os

from celery import Celery

celery_app = Celery(
    "kiola",
    broker=os.getenv("REDIS_URL", "redis://redis:6379/0"),
    backend=os.getenv("REDIS_URL", "redis://redis:6379/0"),
    include=[
        "app.workers.email_tasks",
        "app.workers.sms_tasks",
        "app.workers.rag_tasks",
        "app.workers.ai_tasks",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
)
# Document ingestion loads an embedding model and runs for minutes, so it has its own queue and
# its own worker (worker-rag). SMS and email tasks stay on the default queue.
celery_app.conf.task_routes = {
    "ingest_document_task": {"queue": "rag"},
    # AI answers load the embedding model and call an LLM, so they have their own worker (worker-ai).
    "answer_inbound_message_task": {"queue": "ai"},
}

celery_app.conf.beat_schedule = {
    "fail-stalled-documents": {
        "task": "fail_stalled_documents_task",
        "schedule": 60.0,
    },
}
