"""Shared pytest fixtures."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from taskboard55_api.main import app
from taskboard55_api.tasks.store import TaskStore, get_task_store


@pytest.fixture(autouse=True)
def fresh_task_store():
    """A fresh, empty task store per test."""
    store = TaskStore()
    app.dependency_overrides[get_task_store] = lambda: store
    yield
    app.dependency_overrides.pop(get_task_store, None)


@pytest.fixture()
def restart_service():
    """A callable that installs a new empty TaskStore, standing in for a restart."""

    def _restart() -> None:
        store = TaskStore()
        app.dependency_overrides[get_task_store] = lambda: store

    return _restart


@pytest.fixture()
def client() -> TestClient:
    """A TestClient for the FastAPI application."""
    return TestClient(app)
