---
spec_id: 002-store-tasks-in-postgres
shape: service-python
spec_hash: dcae8133dda0
summary: Tasks stored in Postgres via SQLAlchemy Core on psycopg 3, self-bootstrapped schema, 503 on database outage
tasks:
  - id: t1
    title: Add SQLAlchemy, psycopg and the devbox Postgres package
    files: [pyproject.toml, uv.lock, devbox.json, devbox.lock]
    covers: []
    parallel_safe: true
    depends_on: []
    done: true
  - id: t2
    title: Replace the in-memory TaskStore with a Postgres-backed store
    files: [src/taskboard55_api/tasks/store.py, src/taskboard55_api/tasks/__init__.py, tests/test_task_store.py]
    covers: [AC-002.1, AC-002.2, AC-002.3, AC-002.4, AC-002.5, AC-002.6]
    parallel_safe: true
    depends_on: [t1]
    done: true
  - id: t3
    title: Wire lifespan, the 503 handler and the configuration docs
    files: [src/taskboard55_api/main.py, src/taskboard55_api/tasks/api.py, docs/env-vars.md, docs/project-notes.md]
    covers: [AC-002.1, AC-002.3, AC-002.4, AC-002.5, AC-002.6]
    parallel_safe: true
    depends_on: [t2]
    done: true
---

# Plan — 002 Store tasks in Postgres

Contract, schema, timeouts and the test fixtures: [design.md](design.md). The acceptance tests, including the rewritten `tests/conftest.py` (Postgres fixtures `postgres_url`, `database_url`, `restart_service`, `db_proxy`) and the removal of the superseded AC-001.7 test, are written before t2 and are not edited by coders.

## t1 — Add SQLAlchemy, psycopg and the devbox Postgres package

**Files:** pyproject.toml, uv.lock, devbox.json, devbox.lock
**Covers:** none (dependencies only)
**Goal:** the runtime libraries and the local Postgres binaries the tests start a throwaway cluster with, so that the acceptance tests can import and run before the store exists.

**Implementation notes:**
- `pyproject.toml` `dependencies`: add `sqlalchemy>=2.0` and `psycopg[binary]>=3.2`. Regenerate `uv.lock` through the devbox environment (`devbox run -- uv lock`). Never call `uv add` or `pip` directly.
- `devbox.json` `packages`: add `postgresql@16` (provides `initdb` and `pg_ctl` for the test fixture). Change no template recipe, and refresh `devbox.lock` (`devbox install`).
- Check that `devbox run audit` passes with the new packages.

**Done when:** `devbox run quality` and `devbox run security` pass, and `initdb --version` works inside `devbox shell`.

## t2 — Replace the in-memory TaskStore with a Postgres-backed store

**Files:** src/taskboard55_api/tasks/store.py, src/taskboard55_api/tasks/__init__.py, tests/test_task_store.py
**Covers:** AC-002.1, AC-002.2, AC-002.3, AC-002.4, AC-002.5, AC-002.6
**Goal:** `TaskStore` keeps tasks in the `tasks` table of `DATABASE_URL`, creates the table itself, and raises `TaskStorageUnavailable` on every outage. Its public methods (`create`, `list`, `get_task_store()`) keep their signatures, so `api.py` keeps working.

**Implementation notes:**
- Core `Table("tasks", ...)` exactly as design.md "Data". No ORM.
- `database_url_from_env()`: read `DATABASE_URL` and rewrite the scheme `postgres://` or `postgresql://` to `postgresql+psycopg://`. Keep `+psycopg` and query parameters. Return `None` when unset or empty.
- Engine: `create_engine(url, pool_pre_ping=True, pool_size=5, max_overflow=5, pool_timeout=3, connect_args={"connect_timeout": 3, "options": "-c statement_timeout=3000", "tcp_user_timeout": 3000})`. An unset URL or an `ArgumentError` gives `TaskStore(None)` plus one `task_storage_misconfigured` error log with no URL in it.
- `ensure_schema()`: in `engine.begin()`, run `SELECT pg_advisory_xact_lock(1952539499)`, then `metadata.create_all(conn, checkfirst=True)`, then set `_schema_ready`. `create` and `list` call it first while `_schema_ready` is false (a `threading.Lock` guards the flag).
- `create`: `insert(tasks).values(title=..., due_date=...).returning(tasks.c.id, tasks.c.title, tasks.c.due_date)` in `engine.begin()` returns a `Task`. `list`: `select(...).order_by(tasks.c.id)` returns a `list[Task]`.
- Wrap every engine use and map `OperationalError`, `InterfaceError` and `sqlalchemy.exc.TimeoutError` to `TaskStorageUnavailable`, logging `task_storage_unavailable` with the exception class name (never the URL). Other errors propagate.
- `get_task_store()` builds the module store lazily under a lock. `reset_task_store()` calls `close()` (`engine.dispose()`) and sets it to `None`. `__init__.py` re-exports `TaskStorageUnavailable` and `reset_task_store` too.
- Rewrite `tests/test_task_store.py` against the conftest's per-test database: empty store lists `[]`, ids increase and the order is kept, `due_date` round-trips, ids continue after `reset_task_store()`, `ensure_schema()` runs twice without error, an unset `DATABASE_URL` and the scheme normalisation (unit, no DB) work, and a cut `db_proxy` raises `TaskStorageUnavailable`.
- Full typing for mypy strict, no `Any` leaking from SQLAlchemy rows (build `Task` from named row fields).

**Done when:** the acceptance tests for AC-002.1 to AC-002.4 and AC-002.6 pass, AC-002.5 still fails only on status `503` and body (wired in t3), and `devbox run quality` and `devbox run test-fast` pass apart from those.

## t3 — Wire lifespan, the 503 handler and the configuration docs

**Files:** src/taskboard55_api/main.py, src/taskboard55_api/tasks/api.py, docs/env-vars.md, docs/project-notes.md
**Covers:** AC-002.1, AC-002.3, AC-002.4, AC-002.5, AC-002.6
**Goal:** outages answer `503 {"detail": "Task storage unavailable"}`, the schema is attempted at startup without blocking it, and shutdown releases the pool.

**Implementation notes:**
- `main.py`: an `asynccontextmanager` lifespan passed to `FastAPI(..., lifespan=lifespan)`. Startup runs `get_task_store().ensure_schema()` in a thread (`anyio.to_thread.run_sync`) and catches `TaskStorageUnavailable`, logging `task_schema_deferred` as a warning. Shutdown calls `reset_task_store()`.
- `main.py`: `@app.exception_handler(TaskStorageUnavailable)` returns `JSONResponse(status_code=503, content={"detail": "Task storage unavailable"})`. `/health` and `/ready` stay unchanged and never touch the store.
- `api.py`: add `responses={503: {"model": StorageUnavailable, "description": "Task storage unavailable"}}` to both routes, where `StorageUnavailable(BaseModel)` has `detail: str`. Handlers and dependencies stay unchanged.
- `docs/env-vars.md`: a "Storage" section with `DATABASE_URL` (no credentials in the example: `postgresql://<host>:5432/<db>`), the 3 s timeouts and `TEST_DATABASE_URL` (tests only).
- `docs/project-notes.md` (new): the deliberate deviation. The devbox package `postgresql@16` exists for the test cluster, so tests need `devbox shell` or `TEST_DATABASE_URL`. The service bootstraps its schema and Alembic comes with the first schema change.

**Done when:** every acceptance test for AC-002.1 to AC-002.6 passes, as do the spec-001 guard tests and `tests/test_contract.py`, and `devbox run ci` passes.
