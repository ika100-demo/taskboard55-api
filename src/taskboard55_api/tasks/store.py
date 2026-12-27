"""In-memory task store."""

import threading
from datetime import date

from taskboard55_api.tasks.models import Task


class TaskStore:
    """Thread-safe in-memory list of tasks."""

    def __init__(self) -> None:
        self._tasks: list[Task] = []
        self._next_id = 1
        self._lock = threading.Lock()

    def create(self, title: str, due_date: date | None) -> Task:
        with self._lock:
            task = Task(id=self._next_id, title=title, due_date=due_date)
            self._next_id += 1
            self._tasks.append(task)
            return task

    def list(self) -> list[Task]:
        with self._lock:
            return self._tasks.copy()


_store = TaskStore()


def get_task_store() -> TaskStore:
    return _store
