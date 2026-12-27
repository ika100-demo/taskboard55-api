"""Unit tests for task models."""

from datetime import date

import pytest
from pydantic import ValidationError

from taskboard55_api.tasks import Task, TaskCreate


def test_valid_title_and_due_date() -> None:
    t = TaskCreate.model_validate({"title": "Buy milk", "due_date": "2027-04-30"})
    assert t.title == "Buy milk"
    assert t.due_date == date(2027, 4, 30)


def test_due_date_optional() -> None:
    assert TaskCreate.model_validate({"title": "x"}).due_date is None
    assert TaskCreate.model_validate({"title": "x", "due_date": None}).due_date is None


def test_past_date_accepted() -> None:
    t = TaskCreate.model_validate({"title": "x", "due_date": "2000-01-01"})
    assert t.due_date == date(2000, 1, 1)


def test_title_kept_as_sent() -> None:
    assert TaskCreate.model_validate({"title": "  pad  "}).title == "  pad  "


def test_title_length_limits() -> None:
    assert TaskCreate.model_validate({"title": "a" * 200}).title == "a" * 200
    with pytest.raises(ValidationError):
        TaskCreate.model_validate({"title": "a" * 201})


@pytest.mark.parametrize("title", ["", " ", " \t\n ", 5, None, ["a"]])
def test_invalid_title(title: object) -> None:
    with pytest.raises(ValidationError):
        TaskCreate.model_validate({"title": title})


def test_missing_title() -> None:
    with pytest.raises(ValidationError):
        TaskCreate.model_validate({})


@pytest.mark.parametrize(
    "value",
    [
        "2027-02-30",
        "30.04.2027",
        "2027-04-30T10:00:00",
        "2027-04-30T00:00:00",
        "20270430",
        20270430,
        "",
        "2027-4-30",
        True,
    ],
)
def test_invalid_due_date(value: object) -> None:
    with pytest.raises(ValidationError):
        TaskCreate.model_validate({"title": "x", "due_date": value})


def test_unknown_field_ignored() -> None:
    t = TaskCreate.model_validate({"title": "x", "bogus": 1})
    assert not hasattr(t, "bogus")


def test_task_serializes_date_as_iso_or_null() -> None:
    assert Task(id=1, title="x", due_date=date(2027, 4, 30)).model_dump(mode="json") == {
        "id": 1,
        "title": "x",
        "due_date": "2027-04-30",
    }
    assert Task(id=2, title="x", due_date=None).model_dump(mode="json")["due_date"] is None
