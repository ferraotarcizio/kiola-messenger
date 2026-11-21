"""Celery tasks for asynchronous email dispatch."""

from app.integrations.email.client import send_email
from app.workers.celery_app import celery_app


@celery_app.task(name="send_email_task")
def send_email_task(to: list[str], subject: str, content: str) -> None:
    """Dispatch an email asynchronously via Celery."""
    send_email(to=to, subject=subject, content=content)
