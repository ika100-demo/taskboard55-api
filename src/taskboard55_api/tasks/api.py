"""Task endpoints."""

from typing import Any

import structlog
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from taskboard55_api.tasks.models import Task, TaskCreate
from taskboard55_api.tasks.store import TaskStore, get_task_store

router = APIRouter(tags=["tasks"])
logger = structlog.get_logger()


class StorageUnavailable(BaseModel):
    """Body of the 503 answer."""

    detail: str


_UNAVAILABLE: dict[int | str, dict[str, Any]] = {
    503: {"model": StorageUnavailable, "description": "Task storage unavailable"}
}


@router.post("/tasks", status_code=201, response_model=Task, responses=_UNAVAILABLE)
def create_task(body: TaskCreate, store: TaskStore = Depends(get_task_store)) -> Task:  # noqa: B008
    """Create a task."""
    task = store.create(body.title, body.due_date)
    logger.info("task_created", task_id=task.id)
    return task


@router.get("/tasks", response_model=list[Task], responses=_UNAVAILABLE)
def list_tasks(store: TaskStore = Depends(get_task_store)) -> list[Task]:  # noqa: B008
    """List tasks in creation order."""
    return store.list()
