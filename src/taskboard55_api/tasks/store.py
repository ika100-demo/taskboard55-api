"""Postgres-backed task store (SQLAlchemy 2 Core on psycopg 3)."""

import os
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date

import structlog
from sqlalchemy import (
    BigInteger,
    Column,
    Date,
    DateTime,
    Engine,
    Identity,
    MetaData,
    Table,
    Text,
    create_engine,
    func,
    insert,
    select,
    text,
)
from sqlalchemy import exc as sa_exc

from taskboard55_api.tasks.models import Task

log = structlog.get_logger(__name__)

_SCHEMA_LOCK_KEY = 1952539499  # 0x7461736B, "task"

metadata = MetaData()
tasks = Table(
    "tasks",
    metadata,
    Column("id", BigInteger, Identity(always=True), primary_key=True),
    Column("title", Text, nullable=False),
    Column("due_date", Date, nullable=True),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
)


class TaskStorageUnavailable(Exception):  # noqa: N818 - name fixed by design 002
    """The database cannot be reached, timed out, or is not configured."""


def database_url_from_env() -> str | None:
    """DATABASE_URL with the scheme normalised to postgresql+psycopg; None when unset."""
    url = os.environ.get("DATABASE_URL", "").strip()
    if not url:
        return None
    for prefix in ("postgresql://", "postgres://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    return url


class TaskStore:
    """Tasks in the `tasks` table; every outage raises TaskStorageUnavailable."""

    def __init__(self, engine: Engine | None) -> None:
        self._engine = engine
        self._schema_ready = False
        self._lock = threading.Lock()

    @contextmanager
    def _guard(self) -> Iterator[Engine]:
        if self._engine is None:
            raise TaskStorageUnavailable("DATABASE_URL is not configured")
        try:
            yield self._engine
        except (sa_exc.OperationalError, sa_exc.InterfaceError, sa_exc.TimeoutError) as exc:
            log.warning("task_storage_unavailable", error=type(exc).__name__)
            raise TaskStorageUnavailable(type(exc).__name__) from None

    def ensure_schema(self) -> None:
        with self._guard() as engine, engine.begin() as conn:
            conn.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": _SCHEMA_LOCK_KEY})
            metadata.create_all(conn, checkfirst=True)
        with self._lock:
            self._schema_ready = True

    def _ensure_schema_once(self) -> None:
        with self._lock:
            ready = self._schema_ready
        if not ready:
            self.ensure_schema()

    def create(self, title: str, due_date: date | None) -> Task:
        self._ensure_schema_once()
        stmt = (
            insert(tasks)
            .values(title=title, due_date=due_date)
            .returning(tasks.c.id, tasks.c.title, tasks.c.due_date)
        )
        with self._guard() as engine, engine.begin() as conn:
            row = conn.execute(stmt).one()
        return Task(id=row.id, title=row.title, due_date=row.due_date)

    def list(self) -> list[Task]:
        self._ensure_schema_once()
        stmt = select(tasks.c.id, tasks.c.title, tasks.c.due_date).order_by(tasks.c.id)
        with self._guard() as engine, engine.connect() as conn:
            rows = conn.execute(stmt).all()
        return [Task(id=r.id, title=r.title, due_date=r.due_date) for r in rows]

    def close(self) -> None:
        if self._engine is not None:
            self._engine.dispose()


def _build_store() -> TaskStore:
    url = database_url_from_env()
    if url is None:
        log.error("task_storage_misconfigured", reason="DATABASE_URL is not set")
        return TaskStore(None)
    try:
        engine = create_engine(
            url,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=5,
            pool_timeout=3,
            connect_args={
                "connect_timeout": 3,
                "options": "-c statement_timeout=3000",
                "tcp_user_timeout": 3000,
            },
        )
    except sa_exc.ArgumentError:
        log.error("task_storage_misconfigured", reason="DATABASE_URL is not parsable")
        return TaskStore(None)
    return TaskStore(engine)


_store: TaskStore | None = None
_store_lock = threading.Lock()


def get_task_store() -> TaskStore:
    global _store
    with _store_lock:
        if _store is None:
            _store = _build_store()
        return _store


def reset_task_store() -> None:
    global _store
    with _store_lock:
        store, _store = _store, None
    if store is not None:
        store.close()
