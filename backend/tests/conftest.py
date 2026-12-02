"""Shared pytest configuration and database fixtures.

Safety rules of this module:

* `DATABASE_URL` is pointed at a dedicated test database BEFORE any `app` module is imported,
  because `app.db.session` reads it at import time and builds the engine from it.
* The run aborts unless the database name ends with `_test`, so the tests can never touch
  development data (the "kiola_test" guard).
* The test database is created if missing and migrated with `alembic upgrade head` once per
  session. Each test then runs inside an outer transaction that is rolled back at teardown.

No `app` import may appear at module level in this file.
"""

import os
import re
import sys
from collections.abc import Callable, Iterator, Mapping
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path

import pytest
from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

BACKEND_DIR = Path(__file__).resolve().parent.parent

# Same default as `app.db.session` (the development URL inside Docker Compose).
DEVELOPMENT_DATABASE_URL = "postgresql+psycopg://kiola:kiola@db:5432/kiola"
DEFAULT_TEST_DATABASE_NAME = "kiola_test"
DEFAULT_TEST_DATABASE_HOST = "localhost"
TEST_DATABASE_SUFFIX = "_test"

# Statements that only manage savepoints. They are emitted by the per-test rollback strategy
# and are not queries of the code under test, so the statement counter ignores them.
_SAVEPOINT_STATEMENT = re.compile(
    r"^\s*(SAVEPOINT|RELEASE SAVEPOINT|ROLLBACK TO SAVEPOINT)\b", re.I
)

if str(BACKEND_DIR) not in sys.path:
    # Alembic's env.py imports the `app` package, so `backend/` must be importable.
    sys.path.insert(0, str(BACKEND_DIR))


class UnsafeTestDatabaseError(RuntimeError):
    """Raised when the configured database is not a dedicated test database."""


def build_test_database_url(environ: Mapping[str, str]) -> URL:
    """Return the test database URL.

    `TEST_DATABASE_URL` wins. Otherwise the `DATABASE_URL` of the environment is reused with only
    the database name replaced by `kiola_test`, so the default works inside the Compose containers
    (host `db`). When `DATABASE_URL` is not set at all (tests run on the host), the development
    default is used with the host `localhost`, where Compose publishes PostgreSQL.
    """
    explicit = environ.get("TEST_DATABASE_URL", "").strip()
    if explicit:
        return make_url(explicit)
    configured = environ.get("DATABASE_URL", "").strip()
    if configured:
        return make_url(configured).set(database=DEFAULT_TEST_DATABASE_NAME)
    return make_url(DEVELOPMENT_DATABASE_URL).set(
        host=DEFAULT_TEST_DATABASE_HOST, database=DEFAULT_TEST_DATABASE_NAME
    )


def assert_test_database(url: URL | str) -> None:
    """Raise `UnsafeTestDatabaseError` unless the database name ends with `_test`."""
    database = make_url(url).database if isinstance(url, str) else url.database
    if not database or not database.endswith(TEST_DATABASE_SUFFIX):
        raise UnsafeTestDatabaseError(
            f"Refusing to run tests against database {database!r}: "
            f"the name must end with {TEST_DATABASE_SUFFIX!r}."
        )


# Configure the environment before any `app` import (see the module docstring).
TEST_DATABASE_URL = build_test_database_url(os.environ)
assert_test_database(TEST_DATABASE_URL)
os.environ["DATABASE_URL"] = TEST_DATABASE_URL.render_as_string(hide_password=False)


def _quote_identifier(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _create_database_if_missing(url: URL) -> None:
    """Create the test database through an AUTOCOMMIT connection to the `postgres` database."""
    assert_test_database(url)
    admin_engine = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    try:
        with admin_engine.connect() as connection:
            exists = connection.scalar(
                text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": url.database}
            )
            if not exists:
                connection.execute(text(f"CREATE DATABASE {_quote_identifier(url.database)}"))
    finally:
        admin_engine.dispose()


def _upgrade_to_head(url: URL) -> None:
    """Run `alembic upgrade head` against the test database."""
    from alembic.config import Config

    from alembic import command

    # No ini file is loaded, so env.py skips `fileConfig` and the logging setup of the
    # tests (caplog, loggers of the app) is left untouched.
    config = Config()
    config.set_main_option("script_location", (BACKEND_DIR / "alembic").as_posix())
    config.set_main_option(
        "sqlalchemy.url", url.render_as_string(hide_password=False).replace("%", "%%")
    )
    command.upgrade(config, "head")


@pytest.fixture(scope="session")
def _prepared_database() -> URL:
    """Create `kiola_test` if missing and migrate it to the latest revision (once per session)."""
    try:
        _create_database_if_missing(TEST_DATABASE_URL)
    except OperationalError as exc:
        pytest.exit(
            "Cannot reach the test PostgreSQL server "
            f"({TEST_DATABASE_URL.host}:{TEST_DATABASE_URL.port}). "
            f"Start it with 'docker compose up -d db'. Cause: {exc.orig}",
            returncode=1,
        )
    _upgrade_to_head(TEST_DATABASE_URL)
    return TEST_DATABASE_URL


@pytest.fixture(scope="session")
def engine(_prepared_database: URL) -> Iterator[Engine]:
    """The application engine, guaranteed to point at the migrated test database."""
    from app.db.session import engine as app_engine

    # Defence in depth: fails if some plugin imported `app` before this module configured the URL.
    assert_test_database(app_engine.url)
    yield app_engine
    app_engine.dispose()


@contextmanager
def rollback_session(bind: Engine) -> Iterator[Session]:
    """Yield a session whose writes are all discarded when the block exits.

    The session joins an outer connection transaction through savepoints, so the `commit()` and
    `rollback()` calls made by the services only release or roll back a savepoint. The outer
    transaction is rolled back on exit. `autoflush=False` mirrors `SessionLocal`.
    """
    connection = bind.connect()
    outer = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint", autoflush=False)
    try:
        yield session
    finally:
        session.close()
        if outer.is_active:
            outer.rollback()
        connection.close()


@pytest.fixture
def db_session(engine: Engine) -> Iterator[Session]:
    """Per-test session that is rolled back at teardown."""
    with rollback_session(engine) as session:
        yield session


@pytest.fixture(scope="session")
def session_scope(engine: Engine) -> Callable[[], AbstractContextManager[Session]]:
    """Factory of rollback sessions for Hypothesis tests.

    Hypothesis runs the test body once per example, so the session must be opened inside the
    body (`with session_scope() as db:`), not through the function-scoped `db_session` fixture.
    """
    return lambda: rollback_session(engine)


@contextmanager
def override_get_db(session: Session) -> Iterator[None]:
    """Make the FastAPI `get_db` dependency return `session` (not closed by the app)."""
    from app.db.session import get_db
    from app.main import app

    app.dependency_overrides[get_db] = lambda: session
    try:
        yield
    finally:
        app.dependency_overrides.pop(get_db, None)


@pytest.fixture
def api_db_override(db_session: Session) -> Iterator[Session]:
    """Route every request through `db_session`, so the in-process webhook sees test data."""
    with override_get_db(db_session):
        yield db_session


@pytest.fixture(scope="session")
def api_db_override_scope() -> Callable[[Session], AbstractContextManager[None]]:
    """Same override as `api_db_override`, for Hypothesis bodies that open their own session."""
    return override_get_db


class StatementCounter:
    """Records the SQL statements executed on an engine, ignoring savepoint management."""

    def __init__(self) -> None:
        self.statements: list[str] = []

    @property
    def count(self) -> int:
        return len(self.statements)

    def reset(self) -> None:
        self.statements.clear()

    def record(self, statement: str) -> None:
        if not _SAVEPOINT_STATEMENT.match(statement):
            self.statements.append(statement)


@contextmanager
def count_statements(bind: Engine) -> Iterator[StatementCounter]:
    """Count the statements run on `bind` while the block is active (`before_cursor_execute`)."""
    counter = StatementCounter()

    def on_execute(conn, cursor, statement, parameters, context, executemany):  # noqa: ANN001
        counter.record(statement)

    event.listen(bind, "before_cursor_execute", on_execute)
    try:
        yield counter
    finally:
        event.remove(bind, "before_cursor_execute", on_execute)


@pytest.fixture
def statement_counter(engine: Engine) -> Iterator[StatementCounter]:
    """Statement counter for one test. Call `reset()` to start counting after the setup."""
    with count_statements(engine) as counter:
        yield counter


@pytest.fixture(scope="session")
def statement_counting(engine: Engine) -> Callable[[], AbstractContextManager[StatementCounter]]:
    """Factory of statement counters for Hypothesis bodies (`with statement_counting() as c:`)."""
    return lambda: count_statements(engine)


@pytest.fixture(autouse=True)
def _reranker_off_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    """The optional reranker is off in every test, whatever the environment of the developer says.

    The container `.env` names a reranker model, which would reorder the results of the tests that
    check the order of the fusion. The tests of the reranker set the variable themselves.
    """
    monkeypatch.delenv("RAG_RERANKER_MODEL", raising=False)
