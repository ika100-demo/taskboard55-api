# taskboard55-api

Task API

<!-- docs:features -->
## Features

- Create a task with a title and an optional due date, without credentials. The service answers 201 with the new task's integer `id`, its `title` and its `due_date` (`null` when you send none). <!-- covers: AC-001.1 -->
- Set a due date as a real calendar date in `YYYY-MM-DD` form. The service echoes it back and accepts dates in the past. <!-- covers: AC-001.2 -->
- List all tasks. A fresh service answers 200 with `[]`. <!-- covers: AC-001.3 -->
- The list is a JSON array of `{id, title, due_date}` in creation order. Each `id` matches the one in the create response. <!-- covers: AC-001.4 -->
- A title that is missing, not a string, empty, only whitespace or longer than 200 characters gets 422, and no task is created. <!-- covers: AC-001.5 -->
- A `due_date` that is not a real `YYYY-MM-DD` date (for example `2027-02-30`, `30.04.2027` or `2027-04-30T10:00:00`) gets 422, and no task is created. <!-- covers: AC-001.6 -->
- Tasks are stored in Postgres. After a service restart `GET /tasks` returns the same tasks with the same `id`, `title` and `due_date`, in creation order. <!-- covers: AC-002.1 -->
- A task created after a restart gets an `id` greater than every earlier `id`. Ids only grow and are never reused. <!-- covers: AC-002.2 -->
- The service creates its schema itself. Against an empty database `GET /tasks` answers 200 with `[]`. <!-- covers: AC-002.3 -->
- Validation of `POST /tasks` is the same as before: 201 for a valid task, 422 for an invalid one, and a rejected request stores nothing. <!-- covers: AC-002.4 -->
- When the database is unreachable, or `DATABASE_URL` is not set, `GET /tasks` and `POST /tasks` answer 503 with `{"detail": "Task storage unavailable"}` within 5 seconds and store nothing. An invalid body still gets 422. `/health` and `/ready` keep answering 200 and never touch the database. <!-- covers: AC-002.5 -->
- When the database is reachable again, the same requests succeed without a restart. <!-- covers: AC-002.6 -->

See [docs/api.md](docs/api.md) for the full reference.
<!-- /docs:features -->

<!-- docs:usage -->
## Usage

Create a task:

```bash
curl -X POST http://localhost:8080/tasks \
  -H 'Content-Type: application/json' \
  -d '{"title": "Buy milk", "due_date": "2027-04-30"}'
```

Answer (201):

```json
{"id": 1, "title": "Buy milk", "due_date": "2027-04-30"}
```
<!-- covers: AC-001.1, AC-001.2 -->

List tasks:

```bash
curl http://localhost:8080/tasks
```

Answer (200):

```json
[{"id": 1, "title": "Buy milk", "due_date": "2027-04-30"}]
```
<!-- covers: AC-001.3, AC-001.4 -->

Configuration: set `DATABASE_URL` (for example `postgresql://host:5432/db`) in the environment. Without it the task endpoints answer 503.

When the database is unreachable, both calls answer 503:

```json
{"detail": "Task storage unavailable"}
```
<!-- covers: AC-002.5 -->
<!-- /docs:usage -->

Owned by @ika100-demo.

## Quick start

```bash
devbox shell                  # enter the dev environment
devbox run quality            # ruff + mypy
devbox run test               # pytest with coverage
devbox run -- uv run uvicorn taskboard55_api.main:app --reload --port 8080
```

Then `curl http://localhost:8080/ping`.

## Conventions

- Config from environment variables only
- `/health` (liveness) and `/ready` (readiness) on every HTTP service
- Structured JSON logging
- `devbox run <script>` is the only sanctioned entry point for tooling

See `CLAUDE.md` for the full agent workflow and `devbox.json` for the canonical recipes.

## Deploy

| Target | Command |
|---|---|
| Staging / prod | Open a PR in the platform gitops repo or `/instance:promote taskboard55-api --to <env>` |

Image: `ghcr.io/ika100-demo/taskboard55-api` — built and tagged automatically by CI.
