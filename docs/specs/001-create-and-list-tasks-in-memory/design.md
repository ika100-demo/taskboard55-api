# Design — 001 Create and list tasks in memory

## Decisions

- Tasks live in a new package `taskboard55_api.tasks` (models, store, router), mounted on the existing module-level `app` in `main.py` with `app.include_router`. No app factory: the skeleton's tests and tooling import `taskboard55_api.main:app`.
- The store is a process-local `TaskStore` (a list plus a counter behind a `threading.Lock`, since FastAPI runs sync endpoints in a thread pool). The router gets it through the FastAPI dependency `get_task_store()`, which returns one module-level instance created at import. A restart creates a new, empty instance (AC-001.7); nothing is written to disk or read from the environment. A later spec swaps the implementation behind the same three methods for durable storage.
- Validation errors keep FastAPI's native 422 body (spec A5). No custom exception handler.
- `due_date` is checked by a `mode="before"` validator, not by pydantic's lax `date` parsing alone: lax parsing accepts `"2027-04-30T00:00:00"`, Unix timestamps and (on Python 3.11+) `"20270430"`, which AC-001.6 rejects. Only a JSON string that fully matches `^\d{4}-\d{2}-\d{2}$` and then parses with `date.fromisoformat` passes.
- `title` is `StrictStr` (rejects numbers, booleans, objects) with `min_length=1`, `max_length=200` (counted in Unicode code points) plus an after-validator rejecting whitespace-only titles. The title is stored exactly as sent (spec A4).
- Unknown body fields are ignored (pydantic default `extra="ignore"`, spec A7).
- Tests get a fresh store per test through an autouse fixture in `tests/conftest.py` that sets `app.dependency_overrides[get_task_store]`; this models a freshly started service (AC-001.3) and a restart (AC-001.7).
- No ADR: every choice here is local to this in-memory first version.

## Modules

| Module | Responsibility | New / changed |
|---|---|---|
| `src/taskboard55_api/tasks/__init__.py` | re-exports `router`, `TaskStore`, `get_task_store` | new |
| `src/taskboard55_api/tasks/models.py` | `TaskCreate` (request, validation), `Task` (response) | new |
| `src/taskboard55_api/tasks/store.py` | `TaskStore`, module instance, `get_task_store()` | new |
| `src/taskboard55_api/tasks/api.py` | `APIRouter` with `POST /tasks`, `GET /tasks`; structured log `task_created` | new |
| `src/taskboard55_api/main.py` | `app.include_router(tasks.router)` | changed |
| `tests/conftest.py` | autouse fresh-store fixture, `restart_service` fixture | changed |

```python
# models.py
class TaskCreate(BaseModel):                 # extra fields ignored
    title: StrictStr = Field(min_length=1, max_length=200)   # + after-validator: title.strip() != ""
    due_date: date | None = None             # + before-validator: None, or str fullmatching ^\d{4}-\d{2}-\d{2}$ and date.fromisoformat-valid

class Task(BaseModel):
    id: int
    title: str
    due_date: date | None                    # serialized "YYYY-MM-DD" or null

# store.py
class TaskStore:
    def create(self, title: str, due_date: date | None) -> Task: ...   # id = previous id + 1, first id 1 (spec A2)
    def list(self) -> list[Task]: ...                                   # creation order, a copy
def get_task_store() -> TaskStore: ...                                  # the module-level instance
```

## Contract

No authentication on either endpoint (spec non-goals). JSON in, JSON out (`application/json`).

`POST /tasks`

- Request body: `{"title": string, "due_date"?: string | null}`. `title`: a JSON string of 1–200 characters with at least one non-whitespace character, stored as sent. `due_date`: absent, `null`, or a real calendar date `"YYYY-MM-DD"`; past dates accepted. Other fields are ignored.
- `201` with `{"id": integer, "title": string, "due_date": "YYYY-MM-DD" | null}`. `id` starts at 1 in a fresh process and increases by 1 per created task (AC-001.1, AC-001.2).
- `422` when the body is not JSON, not an object, `title` is missing, not a string, empty, whitespace-only or longer than 200 characters, or `due_date` is not `null` and not a `YYYY-MM-DD` calendar date (e.g. `"2027-02-30"`, `"30.04.2027"`, `"2027-04-30T10:00:00"`, `"2027-04-30T00:00:00"`, `20270430`). No task is created and no id is consumed (AC-001.5, AC-001.6). Body, FastAPI native:

  ```json
  {"detail": [{"type": "string_too_short", "loc": ["body", "title"], "msg": "...", "input": "..."}]}
  ```

  Each entry's `loc` ends with the failing field (`"title"` or `"due_date"`). Tests assert the status and `loc[-1]`, never `msg` text or `type` for the custom checks (whitespace title and due-date format raise `value_error`).

`GET /tasks`

- `200` with a JSON array of `Task` objects (`{"id", "title", "due_date"}`), every task in the process, in creation order, no paging (AC-001.3, AC-001.4). `[]` when none.

Both routes appear in the generated OpenAPI document (`devbox run openapi-export`, run by the build's docs step).

## Testing notes

- In-process acceptance tests use the existing `client` fixture; the autouse fixture guarantees an empty store and ids from 1 in every test. `restart_service()` (a conftest fixture returning a callable) installs a new empty `TaskStore`, standing in for a process restart (AC-001.7).
- Smoke tests (AC-001.1, AC-001.4) run against a shared dev instance that may already hold tasks: they create `smoke-<uuid>` titles, are marked `@pytest.mark.smoke` and `@pytest.mark.writes`, and for AC-001.4 assert that their three tasks appear in the list in creation order with the ids the create responses returned, not that the list has exactly three items. Add one read-only smoke check (`GET /tasks` answers `200` with a JSON array) so staging and prod check the endpoint too.
- Smoke results depend on the dev instance running a single replica: with several, a list may hit a pod that did not take the create (sharing between replicas is a non-goal).
