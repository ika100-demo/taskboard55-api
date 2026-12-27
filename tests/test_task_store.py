"""Unit tests for the Postgres task store (per-test database from conftest)."""

from collections.abc import Callable
from datetime import date

import pytest

from scripts.outage_proxy import OutageProxy
from taskboard55_api.tasks import TaskStorageUnavailable, TaskStore, get_task_store
from taskboard55_api.tasks.store import database_url_from_env


def test_new_store_is_empty() -> None:
    assert get_task_store().list() == []


def test_ids_and_order() -> None:
    store = get_task_store()
    created = [store.create(t, None) for t in ("a", "b", "c")]
    assert [t.id for t in created] == [1, 2, 3]
    assert [t.title for t in store.list()] == ["a", "b", "c"]


def test_due_date_stored() -> None:
    task = get_task_store().create("a", date(2027, 4, 30))
    assert task.due_date == date(2027, 4, 30)
    assert get_task_store().list()[0].due_date == date(2027, 4, 30)


def test_get_task_store_returns_shared_instance() -> None:
    assert get_task_store() is get_task_store()


def test_ids_continue_after_restart(restart_service: Callable[[], None]) -> None:
    first = get_task_store().create("a", None)
    restart_service()
    second = get_task_store().create("b", None)
    assert second.id > first.id
    assert [t.title for t in get_task_store().list()] == ["a", "b"]


def test_ensure_schema_twice() -> None:
    store = get_task_store()
    store.ensure_schema()
    store.ensure_schema()
    assert store.list() == []


def test_unset_database_url_is_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL")
    with pytest.raises(TaskStorageUnavailable):
        TaskStore(None).list()
    with pytest.raises(TaskStorageUnavailable):
        get_task_store().create("a", None)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("postgresql://h:5432/d", "postgresql+psycopg://h:5432/d"),
        ("postgres://h/d?sslmode=require", "postgresql+psycopg://h/d?sslmode=require"),
        ("postgresql+psycopg://h/d", "postgresql+psycopg://h/d"),
    ],
)
def test_scheme_normalised(monkeypatch: pytest.MonkeyPatch, raw: str, expected: str) -> None:
    monkeypatch.setenv("DATABASE_URL", raw)
    assert database_url_from_env() == expected


def test_empty_url_is_none(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "")
    assert database_url_from_env() is None


def test_cut_proxy_raises_unavailable(db_proxy: OutageProxy) -> None:
    store = get_task_store()
    store.create("a", None)
    db_proxy.cut()
    with pytest.raises(TaskStorageUnavailable):
        store.list()
    db_proxy.restore()
    assert [t.title for t in store.list()] == ["a"]
