"""Acceptance tests for spec 001: create and list tasks in memory."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient


def _create(client: TestClient, body: Any) -> Any:
    return client.post("/tasks", json=body)


def test_create_task_without_due_date() -> None:  # AC-001.1
    from taskboard55_api.main import app

    client = TestClient(app)
    response = _create(client, {"title": "Buy milk"})
    assert response.status_code == 201
    body = response.json()
    assert isinstance(body["id"], int) and not isinstance(body["id"], bool)
    assert body["title"] == "Buy milk"
    assert body["due_date"] is None


def test_create_task_with_due_date(client: TestClient) -> None:  # AC-001.2
    response = _create(client, {"title": "File taxes", "due_date": "2027-04-30"})
    assert response.status_code == 201
    assert response.json()["due_date"] == "2027-04-30"


def test_create_task_with_past_due_date(client: TestClient) -> None:  # AC-001.2
    response = _create(client, {"title": "Old", "due_date": "2001-01-01"})
    assert response.status_code == 201
    assert response.json()["due_date"] == "2001-01-01"


def test_create_task_title_of_200_chars_accepted(client: TestClient) -> None:  # AC-001.2
    response = _create(client, {"title": "x" * 200})
    assert response.status_code == 201


def test_list_is_empty_when_fresh(client: TestClient) -> None:  # AC-001.3
    response = client.get("/tasks")
    assert response.status_code == 200
    assert response.json() == []


def test_list_returns_tasks_in_creation_order(client: TestClient) -> None:  # AC-001.4
    created = [_create(client, {"title": t}).json() for t in ("A", "B", "C")]
    response = client.get("/tasks")
    assert response.status_code == 200
    listed = response.json()
    assert [t["title"] for t in listed] == ["A", "B", "C"]
    assert [t["id"] for t in listed] == [c["id"] for c in created]
    for task in listed:
        assert set(task) >= {"id", "title", "due_date"}


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"title": 5},
        {"title": None},
        {"title": ["a"]},
        {"title": ""},
        {"title": "   "},
        {"title": "x" * 201},
    ],
    ids=["missing", "int", "null", "list", "empty", "whitespace", "too-long"],
)
def test_invalid_title_rejected(client: TestClient, body: dict[str, Any]) -> None:  # AC-001.5
    response = _create(client, body)
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"][-1] == "title"
    assert client.get("/tasks").json() == []


@pytest.mark.parametrize(
    "due",
    ["2027-02-30", "30.04.2027", "2027-04-30T10:00:00", "2027-04-30T00:00:00", 20270430],
)
def test_invalid_due_date_rejected(client: TestClient, due: Any) -> None:  # AC-001.6
    response = _create(client, {"title": "Bad date", "due_date": due})
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"][-1] == "due_date"
    assert client.get("/tasks").json() == []


def test_restart_clears_tasks(client: TestClient, restart_service: Any) -> None:  # AC-001.7
    assert _create(client, {"title": "Gone soon"}).status_code == 201
    assert len(client.get("/tasks").json()) == 1
    restart_service()
    response = client.get("/tasks")
    assert response.status_code == 200
    assert response.json() == []
