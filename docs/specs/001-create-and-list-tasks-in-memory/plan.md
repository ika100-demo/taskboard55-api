---
spec_id: 001-create-and-list-tasks-in-memory
shape: service-python
spec_hash: fc06dfc80257
summary: POST /tasks and GET /tasks backed by a process-local in-memory store
tasks:
  - id: t1
    title: Add task models and in-memory TaskStore
    files: [src/taskboard55_api/tasks/__init__.py, src/taskboard55_api/tasks/models.py, src/taskboard55_api/tasks/store.py, tests/test_task_models.py, tests/test_task_store.py]
    covers: [AC-001.2, AC-001.5, AC-001.6, AC-001.7]
    parallel_safe: true
    depends_on: []
    done: true
  - id: t2
    title: Expose POST /tasks and GET /tasks and wire the test store fixture
    files: [src/taskboard55_api/tasks/__init__.py, src/taskboard55_api/tasks/api.py, src/taskboard55_api/main.py, tests/conftest.py]
    covers: [AC-001.1, AC-001.2, AC-001.3, AC-001.4, AC-001.5, AC-001.6, AC-001.7]
    parallel_safe: true
    depends_on: [t1]
    done: true
---

# Plan — 001 Create and list tasks in memory

Contract, module layout and validation rules: [design.md](design.md).

## t1 — Add task models and in-memory TaskStore

**Files:** src/taskboard55_api/tasks/__init__.py, src/taskboard55_api/tasks/models.py, src/taskboard55_api/tasks/store.py, tests/test_task_models.py, tests/test_task_store.py
**Covers:** AC-001.2, AC-001.5, AC-001.6, AC-001.7
**Goal:** the request/response models with every validation rule of the contract, and a thread-safe process-local store, both unit-tested without HTTP.

**Implementation notes:**
- `models.py`: `TaskCreate` with `title: StrictStr = Field(min_length=1, max_length=200)` plus an after-validator rejecting `title.strip() == ""`; title kept as sent, never trimmed.
- `TaskCreate.due_date: date | None = None` with a `mode="before"` validator: `None` passes; anything but a `str` fully matching `^\d{4}-\d{2}-\d{2}$` raises `ValueError`; then `date.fromisoformat` (its `ValueError` for `2027-02-30` propagates as a validation error). Leave `extra` at the default (ignore).
- `Task(id: int, title: str, due_date: date | None)`; JSON serialization gives `"YYYY-MM-DD"` or `null`.
- `store.py`: `TaskStore` with a list, a next-id counter starting at 1 and a `threading.Lock`; `create(title, due_date) -> Task` assigns the id under the lock; `list() -> list[Task]` returns a copy in creation order. Module-level instance and `get_task_store() -> TaskStore` returning it. No file, network or environment access.
- `__init__.py`: package docstring, re-export `TaskStore`, `get_task_store`, `Task`, `TaskCreate`.
- Unit tests: each valid/invalid title and due-date case from the design's contract (including `"2027-04-30T00:00:00"`, `20270430`, `"20270430"`, a past date, 200 vs 201 characters, unknown extra field ignored); store ids 1,2,3, order, list copy isolation, a new `TaskStore()` is empty.
- Full typing for mypy; no `Any`.

**Done when:** `devbox run quality` and `devbox run test-fast` pass with the new unit tests (acceptance tests for the HTTP endpoints still fail until t2).

## t2 — Expose POST /tasks and GET /tasks and wire the test store fixture

**Files:** src/taskboard55_api/tasks/__init__.py, src/taskboard55_api/tasks/api.py, src/taskboard55_api/main.py, tests/conftest.py
**Covers:** AC-001.1, AC-001.2, AC-001.3, AC-001.4, AC-001.5, AC-001.6, AC-001.7
**Goal:** the two public endpoints exactly as the design's contract states, mounted on the app, and the test fixtures the acceptance tests rely on.

**Implementation notes:**
- `api.py`: `router = APIRouter(tags=["tasks"])`; `@router.post("/tasks", status_code=201, response_model=Task)` taking `TaskCreate` and `store: TaskStore = Depends(get_task_store)`; `@router.get("/tasks", response_model=list[Task])`. Sync `def` handlers.
- Log `task_created` with `task_id` via `structlog.get_logger()` (structured JSON, existing config); do not log the title.
- `__init__.py`: also re-export `router`.
- `main.py`: `app.include_router(tasks.router)`; nothing else changes (health, ready, metrics untouched).
- `tests/conftest.py`: an autouse fixture installing a fresh `TaskStore` via `app.dependency_overrides[get_task_store]` for every test and removing the override afterwards; a `restart_service` fixture returning a callable that installs a new empty `TaskStore` (process restart). Keep the existing `client` fixture.
- No custom exception handler: FastAPI's native 422 body is the contract.
- Do not edit the acceptance or smoke test files.

**Done when:** the acceptance tests for AC-001.1 to AC-001.7 pass in-process, and `devbox run ci` passes.
