# API

[OpenAPI document](openapi.json)

Neither endpoint needs authentication. Requests and responses are JSON (`application/json`).

## POST /tasks

Create a task.

Request body:

| Field | Type | Required | Rules |
|---|---|---|---|
| `title` | string | yes | 1 to 200 characters, at least one non-whitespace character. Stored as sent. |
| `due_date` | string or null | no | `YYYY-MM-DD`, a real calendar date. Past dates are accepted. |

Other fields are ignored.

Responses:

- `201`: `{"id": integer, "title": string, "due_date": "YYYY-MM-DD" | null}`. `id` grows with every created task, also across restarts, and is never reused. A task created after a restart gets an `id` greater than every earlier one. `due_date` is `null` when you send none. <!-- covers: AC-001.1, AC-001.2, AC-002.2 -->

Errors:

- `422` when the body is not a JSON object, `title` is missing, not a string, empty, whitespace-only or longer than 200 characters. No task is created and no id is used. <!-- covers: AC-001.5 -->
- `422` when `due_date` is not a real `YYYY-MM-DD` date, for example `2027-02-30`, `30.04.2027` or `2027-04-30T10:00:00`. No task is created. <!-- covers: AC-001.6 -->
- A rejected request (422) stores no row. <!-- covers: AC-002.4 -->
- `503` with `{"detail": "Task storage unavailable"}` when the database is unreachable or `DATABASE_URL` is not set, within 5 seconds. Nothing is stored. An invalid body still gets 422, not 503. The service recovers without a restart once the database is back. <!-- covers: AC-002.5, AC-002.6 -->

The 422 body is FastAPI's native format. The `loc` of each entry ends with the failing field (`title` or `due_date`):

```json
{"detail": [{"type": "string_too_short", "loc": ["body", "title"], "msg": "String should have at least 1 character", "input": ""}]}
```

Example:

```bash
curl -X POST http://localhost:8080/tasks \
  -H 'Content-Type: application/json' \
  -d '{"title": "Buy milk"}'
```

```json
{"id": 1, "title": "Buy milk", "due_date": null}
```

## GET /tasks

List every stored task, in creation order. There is no paging.

Responses:

- `200`: JSON array of `{"id": integer, "title": string, "due_date": "YYYY-MM-DD" | null}`. The ids match the create responses. A fresh service returns `[]`. <!-- covers: AC-001.3, AC-001.4 -->

- `503`: `{"detail": "Task storage unavailable"}` when the database is unreachable or `DATABASE_URL` is not set. The answer comes within 5 seconds. <!-- covers: AC-002.5 -->

Tasks are stored in Postgres. After a service restart the list holds the same tasks with the same ids, in creation order. <!-- covers: AC-002.1 -->

On an empty database the service creates its schema itself and answers `[]`. <!-- covers: AC-002.3 -->

Once the database is reachable again the endpoint answers 200 without a restart. <!-- covers: AC-002.6 -->

`GET /health` and `GET /ready` always answer 200 and never touch the database.

Example:

```bash
curl http://localhost:8080/tasks
```

```json
[{"id": 1, "title": "Buy milk", "due_date": null}]
```
