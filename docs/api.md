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

- `201`: `{"id": integer, "title": string, "due_date": "YYYY-MM-DD" | null}`. `id` starts at 1 in a fresh process and grows by 1 per created task. `due_date` is `null` when you send none. <!-- covers: AC-001.1, AC-001.2 -->

Errors:

- `422` when the body is not a JSON object, `title` is missing, not a string, empty, whitespace-only or longer than 200 characters. No task is created and no id is used. <!-- covers: AC-001.5 -->
- `422` when `due_date` is not a real `YYYY-MM-DD` date, for example `2027-02-30`, `30.04.2027` or `2027-04-30T10:00:00`. No task is created. <!-- covers: AC-001.6 -->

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

List every task in the process, in creation order. There is no paging.

Responses:

- `200`: JSON array of `{"id": integer, "title": string, "due_date": "YYYY-MM-DD" | null}`. The ids match the create responses. A fresh service returns `[]`. <!-- covers: AC-001.3, AC-001.4 -->

Tasks are kept in memory only. After a service restart the list is empty again. <!-- covers: AC-001.7 -->

Example:

```bash
curl http://localhost:8080/tasks
```

```json
[{"id": 1, "title": "Buy milk", "due_date": null}]
```
