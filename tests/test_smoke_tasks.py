"""Smoke tests for spec 001 (AC-001.1, AC-001.4), reaching the service via its URL only."""

from __future__ import annotations

import json
import urllib.request
import uuid
from typing import Any

import pytest


def _call(url: str, method: str = "GET", body: Any = None) -> tuple[int, Any]:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(
        url, data=data, method=method, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        return response.status, json.load(response)


@pytest.mark.smoke
@pytest.mark.writes
def test_smoke_create_task(smoke_base_url: str) -> None:  # AC-001.1
    title = f"smoke-{uuid.uuid4()}"
    status, body = _call(smoke_base_url + "/tasks", "POST", {"title": title})
    assert status == 201
    assert isinstance(body["id"], int)
    assert body["title"] == title
    assert body["due_date"] is None


@pytest.mark.smoke
@pytest.mark.writes
def test_smoke_list_in_creation_order(smoke_base_url: str) -> None:  # AC-001.4
    run = uuid.uuid4()
    titles = [f"smoke-{run}-{n}" for n in "ABC"]
    ids = [_call(smoke_base_url + "/tasks", "POST", {"title": t})[1]["id"] for t in titles]
    status, listed = _call(smoke_base_url + "/tasks")
    assert status == 200
    mine = [(t["id"], t["title"]) for t in listed if t["title"] in titles]
    assert mine == list(zip(ids, titles, strict=True))


@pytest.mark.smoke
def test_smoke_list_answers_with_array(smoke_base_url: str) -> None:  # AC-001.4
    status, listed = _call(smoke_base_url + "/tasks")
    assert status == 200
    assert isinstance(listed, list)
