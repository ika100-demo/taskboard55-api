"""Task request and response models."""

import re
from datetime import date

from pydantic import BaseModel, Field, StrictStr, field_validator

_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")


class TaskCreate(BaseModel):
    """Body of POST /tasks."""

    title: StrictStr = Field(min_length=1, max_length=200)
    due_date: date | None = None

    @field_validator("title")
    @classmethod
    def _title_not_blank(cls, value: str) -> str:
        if value.strip() == "":
            raise ValueError("title must not be blank")
        return value

    @field_validator("due_date", mode="before")
    @classmethod
    def _strict_iso_date(cls, value: object) -> date | None:
        if value is None:
            return None
        if not isinstance(value, str) or _DATE_RE.fullmatch(value) is None:
            raise ValueError("due_date must be a YYYY-MM-DD date")
        return date.fromisoformat(value)


class Task(BaseModel):
    """A stored task."""

    id: int
    title: str
    due_date: date | None
