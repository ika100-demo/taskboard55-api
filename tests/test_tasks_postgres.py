"""Acceptance tests for spec 002: tasks are stored in Postgres."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from scripts.outage_proxy import OutageProxy

UNAVAILABLE = {"detail": "Task storage unavailable"}


def _table_exists(database_url: str) -> bool:
    with psycopg.connect(database_url, autocommit=True) as conn:
        row = conn.execute("SELECT to_regclass('public.tasks')").fetchone()
    return row is not None and row[0] is not None


def _rows(database_url: str) -> list[tuple[Any, ...]]:
    """The rows of the tasks table; the table must exist (the service stores tasks there)."""
    assert _table_exists(database_url), "the service did not create the tasks table"
    with psycopg.connect(database_url, autocommit=True) as conn:
        return conn.execute("SELECT id, title, due_date FROM tasks ORDER BY id").fetchall()


def _row_count(client: TestClient, database_url: str) -> int:
    client.get("/tasks")  # makes sure the schema exists, so that an empty table can be told apart
    return len(_rows(database_url))


def test_restart_keeps_tasks(
    client: TestClient, database_url: str, restart_service: Callable[[], None]
) -> None:  # AC-002.1
    a = client.post("/tasks", json={"title": "A", "due_date": "2027-04-30"}).json()
    b = client.post("/tasks", json={"title": "B"}).json()
    before = client.get("/tasks").json()
    assert [t["id"] for t in before] == [a["id"], b["id"]]
    assert [r[1] for r in _rows(database_url)] == ["A", "B"]
    restart_service()
    response = client.get("/tasks")
    assert response.status_code == 200
    assert response.json() == before
    assert response.json() == [
        {"id": a["id"], "title": "A", "due_date": "2027-04-30"},
        {"id": b["id"], "title": "B", "due_date": None},
    ]


def test_new_task_after_restart_gets_greater_id(
    client: TestClient, database_url: str, restart_service: Callable[[], None]
) -> None:  # AC-002.2
    for title in ("A", "B"):
        client.post("/tasks", json={"title": title})
    listed_ids = [t["id"] for t in client.get("/tasks").json()]
    assert [r[0] for r in _rows(database_url)] == listed_ids
    restart_service()
    response = client.post("/tasks", json={"title": "C"})
    assert response.status_code == 201
    assert response.json()["id"] > max(listed_ids)


def test_schema_is_created_on_empty_database(
    client: TestClient, database_url: str
) -> None:  # AC-002.3
    assert not _table_exists(database_url)
    response = client.get("/tasks")
    assert response.status_code == 200
    assert response.json() == []
    assert _table_exists(database_url)


@pytest.mark.parametrize(
    "body",
    [
        {"title": "Buy milk"},
        {"title": "File taxes", "due_date": "2027-04-30"},
        {"title": "x" * 200},
        {"title": "Old", "due_date": "2001-01-01"},
    ],
    ids=["plain", "due-date", "200-chars", "past-due-date"],
)
def test_valid_task_is_stored(
    client: TestClient, database_url: str, body: dict[str, Any]
) -> None:  # AC-002.4
    response = client.post("/tasks", json=body)
    assert response.status_code == 201
    created = response.json()
    assert isinstance(created["id"], int) and not isinstance(created["id"], bool)
    assert created["title"] == body["title"]
    assert created["due_date"] == body.get("due_date")
    rows = _rows(database_url)
    assert len(rows) == 1
    assert rows[0][0] == created["id"]
    assert rows[0][1] == body["title"]
    sent_due = body.get("due_date")
    assert (rows[0][2].isoformat() if rows[0][2] else None) == sent_due
    listed = client.get("/tasks").json()
    assert listed == [{"id": created["id"], "title": body["title"], "due_date": sent_due}]


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"title": ""},
        {"title": "   "},
        {"title": "x" * 201},
        {"title": "Bad", "due_date": "2027-02-30"},
        {"title": "Bad", "due_date": "30.04.2027"},
        {"title": "Bad", "due_date": "2027-04-30T10:00:00"},
    ],
    ids=["missing", "empty", "blank", "201-chars", "feb-30", "dotted", "datetime"],
)
def test_rejected_task_stores_no_row(
    client: TestClient, database_url: str, body: dict[str, Any]
) -> None:  # AC-002.4
    response = client.post("/tasks", json=body)
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert isinstance(detail, list)
    field = "due_date" if "due_date" in body else "title"
    assert field in [part for entry in detail for part in entry["loc"]]
    if body.get("title") == "   ":
        assert any(entry["type"] == "value_error" for entry in detail)
    assert _row_count(client, database_url) == 0


def test_outage_answers_503(
    client: TestClient, database_url: str, db_proxy: OutageProxy
) -> None:  # AC-002.5
    assert client.post("/tasks", json={"title": "Before"}).status_code == 201
    db_proxy.cut()
    for send in (
        lambda: client.get("/tasks"),
        lambda: client.post("/tasks", json={"title": "During"}),
    ):
        started = time.monotonic()
        response = send()
        assert time.monotonic() - started < 5
        assert response.status_code == 503
        assert response.json() == UNAVAILABLE
    assert client.get("/ready").status_code == 200
    assert [r[1] for r in _rows(database_url)] == ["Before"]


def test_recovers_without_restart(
    client: TestClient, database_url: str, db_proxy: OutageProxy
) -> None:  # AC-002.6
    assert client.get("/tasks").status_code == 200
    db_proxy.cut()
    assert client.get("/tasks").status_code == 503
    db_proxy.restore()
    assert client.get("/tasks").status_code == 200
    response = client.post("/tasks", json={"title": "After"})
    assert response.status_code == 201
    assert [r[1] for r in _rows(database_url)] == ["After"]
