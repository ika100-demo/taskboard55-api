"""Unit tests for the in-memory task store."""

from datetime import date

from taskboard55_api.tasks import TaskStore, get_task_store


def test_new_store_is_empty() -> None:
    assert TaskStore().list() == []


def test_ids_and_order() -> None:
    store = TaskStore()
    created = [store.create(t, None) for t in ("a", "b", "c")]
    assert [t.id for t in created] == [1, 2, 3]
    assert [t.title for t in store.list()] == ["a", "b", "c"]


def test_due_date_stored() -> None:
    task = TaskStore().create("a", date(2027, 4, 30))
    assert task.due_date == date(2027, 4, 30)


def test_list_returns_copy() -> None:
    store = TaskStore()
    store.create("a", None)
    snapshot = store.list()
    snapshot.clear()
    assert len(store.list()) == 1


def test_get_task_store_returns_shared_instance() -> None:
    assert get_task_store() is get_task_store()
