"""Celery application instance for Kiola Messenger background tasks."""

import os

from celery import Celery

celery_app = Celery(
    "kiola",
    broker=os.getenv("REDIS_URL", "redis://redis:6379/0"),
    backend=os.getenv("REDIS_URL", "redis://redis:6379/0"),
    include=["app.workers.email_tasks", "app.workers.sms_tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
)
