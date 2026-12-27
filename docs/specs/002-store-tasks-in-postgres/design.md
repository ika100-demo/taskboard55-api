# Design — 002 Store tasks in Postgres

## Decisions

- **Storage stack: SQLAlchemy 2 Core (no ORM) on psycopg 3** (`sqlalchemy>=2.0`, `psycopg[binary]>=3.2`). The engine's `QueuePool` with `pool_pre_ping=True` checks every pooled connection on checkout and opens a fresh one when the old one died, synchronously and without background threads. That is the "fresh connection from the pool on every request" the spec's timeouts ask for, and it gives recovery without a restart (AC-002.6). psycopg_pool's background reconnect loop with its `reconnect_timeout` give-up was rejected because it is harder to reason about during an outage. ADR to create (outlives the feature): `cplat adr add postgres-storage-sqlalchemy-core --decision "Services store data in Postgres through SQLAlchemy 2 Core on psycopg 3; the service bootstraps its own schema until a migration tool is needed"`.
- **The service creates its schema itself** (AC-002.3), with `CREATE TABLE IF NOT EXISTS` (`metadata.create_all(checkfirst=True)`). The statement runs inside a transaction that first takes `pg_advisory_xact_lock(1952539499)` (the constant is `0x7461736B`, "task"), so that two replicas starting at once do not race on the catalog. Alembic is not introduced: there is one table, nothing to migrate, and the template was bootstrapped without migrations. The first schema change after this spec brings Alembic in (`/platform:update --data needs_migrations=true`).
- **The schema is ensured lazily and also at startup.** The FastAPI lifespan tries it once at startup. If the database is down, it logs `task_schema_deferred` and the service still starts, because `/ready` stays 200 (spec note, AC-002.5). Each `TaskStore` also keeps a `_schema_ready` flag and ensures the schema before its first operation until that succeeds. So a service started during an outage becomes healthy once the database is back, and a `TestClient(app)` used without a `with` block (no lifespan) still works (guard AC-002.4).
- **The connection comes from `DATABASE_URL` only** (spec note). The `PG*` variables are ignored. The scheme `postgres://` or `postgresql://` is rewritten to `postgresql+psycopg://` because SQLAlchemy's default `postgresql` driver is psycopg2. A URL that already names `+psycopg` is kept, and query parameters such as `sslmode` pass through. When `DATABASE_URL` is unset or unparsable, the service still starts, the task endpoints answer `503`, and `task_storage_misconfigured` is logged at error level (no URL in the log).
- **Timeouts** (spec: Task API to Postgres): libpq `connect_timeout=3`, server `statement_timeout=3000` ms via `options=-c statement_timeout=3000`, `tcp_user_timeout=3000` (Linux; stops a silently dropped connection from hanging a pre-ping), and `pool_timeout=3`. Pool size 5 with 5 overflow per process.
- **Outage mapping:** the store turns `sqlalchemy.exc.OperationalError`, `sqlalchemy.exc.InterfaceError` and `sqlalchemy.exc.TimeoutError` (pool exhausted) into `TaskStorageUnavailable`. Statement timeouts (`QueryCanceled`) are `OperationalError`s and so become `503` too. An app-level exception handler answers `503 {"detail": "Task storage unavailable"}`. Any other database error stays a `500`, because it is a bug and not an outage.
- **Restart seam:** `reset_task_store()` disposes the engine and forgets the module store. The next `get_task_store()` builds a new store from the current `DATABASE_URL`. Lifespan shutdown calls it. Tests call it to stand in for a process restart against the same database (AC-002.1, AC-002.2), and after pointing `DATABASE_URL` elsewhere.
- **Validation is unchanged** (`models.py` untouched). Pydantic rejects invalid bodies before the handler runs, so a `422` never touches the database and stores no row (AC-002.4).
- **Test database: a throwaway local Postgres cluster.** CI's `test` job (a skeleton file) runs `devbox run test` with no database service. So the `postgresql@16` devbox package provides `initdb` and `pg_ctl`, and the session fixture starts a cluster in a temporary directory. `TEST_DATABASE_URL` overrides this with an existing server. This departs from the skeleton (a devbox package) and is recorded in `docs/project-notes.md`.
- Spec notes followed as written: connection from `DATABASE_URL`, no new public endpoint, `/ready` unchanged.

## Modules

| Module | Responsibility | New / changed |
|---|---|---|
| `src/taskboard55_api/tasks/store.py` | `tasks` table definition, engine from `DATABASE_URL`, schema bootstrap, `TaskStore` (Postgres), `TaskStorageUnavailable`, `get_task_store()`, `reset_task_store()` | changed (rewritten) |
| `src/taskboard55_api/tasks/__init__.py` | also re-exports `TaskStorageUnavailable`, `reset_task_store` | changed |
| `src/taskboard55_api/tasks/api.py` | documents `503` in OpenAPI (`responses=`) on both routes | changed |
| `src/taskboard55_api/main.py` | lifespan (startup schema attempt, shutdown `reset_task_store()`), `503` exception handler | changed |
| `docs/env-vars.md`, `docs/project-notes.md` | `DATABASE_URL`, `TEST_DATABASE_URL`; the devbox Postgres deviation | changed / new |

```python
# store.py
metadata = MetaData()
tasks = Table(
    "tasks", metadata,
    Column("id", BigInteger, Identity(always=True), primary_key=True),
    Column("title", Text, nullable=False),            # stored as sent
    Column("due_date", Date, nullable=True),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
)

class TaskStorageUnavailable(Exception): ...          # the database cannot be reached / timed out / not configured

class TaskStore:
    def __init__(self, engine: Engine | None) -> None: ...   # None: not configured, every call raises TaskStorageUnavailable
    def ensure_schema(self) -> None: ...                     # advisory lock + create_all(checkfirst); sets _schema_ready
    def create(self, title: str, due_date: date | None) -> Task: ...   # INSERT ... RETURNING id, title, due_date
    def list(self) -> list[Task]: ...                        # SELECT id, title, due_date ORDER BY id
    def close(self) -> None: ...                             # engine.dispose()

def database_url_from_env() -> str | None: ...               # DATABASE_URL, scheme normalised to postgresql+psycopg
def get_task_store() -> TaskStore: ...                       # module store, created lazily under a lock
def reset_task_store() -> None: ...                          # close + forget the module store
```

## Contract

Unchanged from spec 001 ([design](../001-create-and-list-tasks-in-memory/design.md#contract)): paths, fields `id`, `title`, `due_date`, the status codes `201`, `200` and `422` with FastAPI's native body, the title and due-date rules. Ids are integers, increasing, and never reused across restarts. The first id in an empty database is 1. The only addition, on both `GET /tasks` and `POST /tasks`:

- `503` with `Content-Type: application/json` and exactly `{"detail": "Task storage unavailable"}` when the database is unreachable, times out (connect or statement over 3 s), or `DATABASE_URL` is missing. It answers within 5 s (AC-002.5), nothing is stored, and the next request after the database returns succeeds without a restart (AC-002.6).
- A `POST /tasks` body that fails validation answers `422` even while the database is down, because validation runs first.

`GET /health` and `GET /ready` always answer `200` and never touch the database (AC-002.5). There are no new endpoints and no events.

Configuration:

| Variable | Default | Meaning |
|---|---|---|
| `DATABASE_URL` | unset (task endpoints answer `503`) | `postgresql://<host>:<port>/<db>` with credentials as provided by the system's `postgres` resource |
| `TEST_DATABASE_URL` | unset (tests start a local cluster) | tests only: an admin URL of an existing server that may create and drop databases |

## Data

Table `tasks` in the database of `DATABASE_URL`, schema `public`: `id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY`, `title TEXT NOT NULL`, `due_date DATE NULL`, `created_at TIMESTAMPTZ NOT NULL DEFAULT now()`. The service creates it on first use (AC-002.3). Creation order is ascending `id` (AC-002.1). The identity sequence survives restarts, so new ids exceed every existing id (AC-002.2). Concurrent inserts on several replicas get increasing ids. A list taken during a concurrent insert may briefly miss a lower id that is not committed yet, which the contract accepts.

## Testing notes (fixtures the acceptance tests use)

`tests/conftest.py` belongs to the acceptance tests and is rewritten in acceptance mode. The in-memory `fresh_task_store` override goes, because it would bypass Postgres. It touches only the public surface:

- `postgres_url` (session): the admin URL `postgresql://postgres@127.0.0.1:<port>/postgres`. It uses `TEST_DATABASE_URL` when set. Otherwise it runs `initdb -D <tmp> -U postgres -A trust --no-sync` and then `pg_ctl -D <tmp> -w -o "-p <free port> -c listen_addresses=127.0.0.1 -c unix_socket_directories='' -c fsync=off" start`, and stops the cluster with `pg_ctl ... -m immediate stop` at session end. Neither available: `pytest.fail` with the fix (`devbox shell`), never a skip.
- autouse `database_url`: a fresh database `test_<uuid hex>` per test, created through an autocommit psycopg connection. It sets `monkeypatch.setenv("DATABASE_URL", url)`, calls `reset_task_store()` before and after the test, and runs `DROP DATABASE ... WITH (FORCE)` on teardown. A fresh database has no `tasks` table (AC-002.3). Assert its creation with `SELECT to_regclass('public.tasks')`.
- `restart_service`: a callable that calls `reset_task_store()`, a process restart against the same database (AC-002.1, AC-002.2).
- `db_proxy`: `OutageProxy.for_url(database_url)` from `scripts/outage_proxy.py`, with `DATABASE_URL` set to `proxy.url` and `reset_task_store()`. `cut()` then asserts `503` and the body within 5 s, plus `/ready` `200` and no row stored (AC-002.5). `restore()` then asserts `200`/`201` with no reset (AC-002.6).
- `client`: `TestClient(app)` as before. The contract check's default `contract_send` works unchanged because the autouse fixture sets `DATABASE_URL`.
- `tests/test_tasks.py::test_restart_clears_tasks` tests the superseded AC-001.7 and is removed with the acceptance tests of this spec.
