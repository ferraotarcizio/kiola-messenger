"""Celery tasks: two attempts, permanent errors, memory release and routing."""
import uuid

import pytest

from app.modules.rag_infra import ingestion
from app.workers import rag_tasks
from app.workers.celery_app import celery_app


class FakeSession:
    def __init__(self):
        self.closed = False
        self.rolled_back = 0

    def rollback(self):
        self.rolled_back += 1

    def close(self):
        self.closed = True


@pytest.fixture
def harness(monkeypatch):
    session = FakeSession()
    state = {"runs": 0, "failed": [], "released": 0, "outcomes": []}

    monkeypatch.setattr(rag_tasks, "SessionLocal", lambda: session)

    def run(db, document_id):
        state["runs"] += 1
        outcome = state["outcomes"].pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return True

    monkeypatch.setattr(ingestion, "run_ingestion", run)
    monkeypatch.setattr(
        ingestion, "mark_failed", lambda db, document_id, message: state["failed"].append(message)
    )
    monkeypatch.setattr(
        rag_tasks, "release_model", lambda: state.__setitem__("released", state["released"] + 1)
    )
    return session, state


def _run():
    return rag_tasks.ingest_document_task.apply(args=[str(uuid.uuid4())])


def test_success_on_the_first_attempt(harness):
    session, state = harness
    state["outcomes"] = [True]
    _run()
    assert state["runs"] == 1 and state["failed"] == []
    assert session.closed and state["released"] == 1


def test_a_temporary_error_is_retried_once_and_can_succeed(harness):
    _, state = harness
    state["outcomes"] = [RuntimeError("temporary"), True]
    _run()
    assert state["runs"] == 2 and state["failed"] == []
    assert state["released"] == 2  # memory is released after every attempt


def test_two_temporary_errors_fail_the_document_for_good(harness):
    _, state = harness
    state["outcomes"] = [RuntimeError("one"), RuntimeError("two")]
    _run()
    assert state["runs"] == 2
    assert state["failed"] == [rag_tasks.FAILURE_MESSAGE]


def test_a_permanent_error_is_not_retried(harness):
    _, state = harness
    state["outcomes"] = [ingestion.PermanentIngestionError("The PDF has no extractable text.")]
    _run()
    assert state["runs"] == 1
    assert state["failed"] == ["The PDF has no extractable text."]
    assert state["released"] == 1


def test_ingestion_has_its_own_queue_and_the_watchdog_is_scheduled():
    assert celery_app.conf.task_routes["ingest_document_task"] == {"queue": "rag"}
    schedule = celery_app.conf.beat_schedule["fail-stalled-documents"]
    assert schedule["task"] == "fail_stalled_documents_task"
    assert rag_tasks.ingest_document_task.max_retries == 1
