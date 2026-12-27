"""Shared pytest fixtures: a real Postgres per test (spec 002)."""

from __future__ import annotations

import os
import shutil
import socket
import subprocess
import tempfile
import uuid
from collections.abc import Callable, Iterator
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import psycopg
import pytest
from fastapi.testclient import TestClient

from scripts.outage_proxy import OutageProxy
from taskboard55_api.main import app


def _reset_task_store() -> None:
    """Call reset_task_store() of the service (the restart seam of design 002).

    Imported lazily so that a service without the seam fails the tests on missing behaviour
    instead of breaking collection.
    """
    from taskboard55_api.tasks import store

    reset = getattr(store, "reset_task_store", None)
    if reset is not None:
        reset()


def _restart() -> None:
    """A restart of the service: fails loudly when the seam is missing, never a silent no-op."""
    from taskboard55_api.tasks import store

    reset = getattr(store, "reset_task_store", None)
    if reset is None:
        pytest.fail("taskboard55_api.tasks.store.reset_task_store is missing (design 002)")
    reset()


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _with_database(admin_url: str, name: str) -> str:
    parts = urlsplit(admin_url)
    return urlunsplit(parts._replace(path=f"/{name}"))


@pytest.fixture(scope="session")
def postgres_url() -> Iterator[str]:
    """Admin URL of a Postgres server: TEST_DATABASE_URL, else a throwaway local cluster."""
    external = os.environ.get("TEST_DATABASE_URL")
    if external:
        yield external
        return
    initdb, pg_ctl = shutil.which("initdb"), shutil.which("pg_ctl")
    if not initdb or not pg_ctl:
        pytest.fail(
            "No Postgres for the tests: initdb/pg_ctl are not on the PATH. "
            "Run the tests inside `devbox shell` (devbox run test) or set TEST_DATABASE_URL."
        )
    data = Path(tempfile.mkdtemp(prefix="pgtest-"))
    port = _free_port()
    subprocess.run(
        [initdb, "-D", str(data), "-U", "postgres", "-A", "trust", "--no-sync"],
        check=True,
        capture_output=True,
    )
    options = f"-p {port} -c listen_addresses=127.0.0.1 -c unix_socket_directories='' -c fsync=off"
    # The server inherits stdout/stderr: send them to a file, never a pipe, or start never returns.
    subprocess.run(
        [pg_ctl, "-D", str(data), "-w", "-l", str(data / "server.log"), "-o", options, "start"],
        check=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        yield f"postgresql://postgres@127.0.0.1:{port}/postgres"
    finally:
        subprocess.run(
            [pg_ctl, "-D", str(data), "-m", "immediate", "stop"],
            check=False,
            capture_output=True,
        )
        shutil.rmtree(data, ignore_errors=True)


@pytest.fixture(autouse=True)
def database_url(postgres_url: str, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    """A fresh, empty database per test; DATABASE_URL points at it."""
    name = f"test_{uuid.uuid4().hex}"
    with psycopg.connect(postgres_url, autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{name}"')
    url = _with_database(postgres_url, name)
    monkeypatch.setenv("DATABASE_URL", url)
    _reset_task_store()
    try:
        yield url
    finally:
        _reset_task_store()
        with psycopg.connect(postgres_url, autocommit=True) as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')


@pytest.fixture()
def restart_service() -> Callable[[], None]:
    """A callable standing in for a process restart against the same database."""
    return _restart


@pytest.fixture()
def db_proxy(database_url: str, monkeypatch: pytest.MonkeyPatch) -> Iterator[OutageProxy]:
    """A proxy in front of the test database; the service connects through it."""
    with OutageProxy.for_url(database_url) as proxy:
        monkeypatch.setenv("DATABASE_URL", proxy.url)
        _reset_task_store()
        try:
            yield proxy
        finally:
            _reset_task_store()


@pytest.fixture()
def client() -> TestClient:
    """A TestClient for the FastAPI application."""
    return TestClient(app)
