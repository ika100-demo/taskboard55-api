---
spec_id: 002-store-tasks-in-postgres
title: Store tasks in Postgres
status: done
priority: P1
shape: service-python
parent: ika100-demo/taskboard55-gitops:001-persistent-tasks-in-postgres-with-a-web
---

# 002 — Store tasks in Postgres

## Problem

The Task API keeps tasks in its memory. Every restart or new deployment loses them, and two replicas would each show a different board. The only way to use the board is to call the API directly, because the freshly created website has no features yet. People who want to note a task and find it again later have no usable board today. This spec keeps tasks in a Postgres database and gives the website a task board where people can see and create tasks.

## System context

Slice of the system plan `001-persistent-tasks-in-postgres-with-a-web` in `ika100-demo/taskboard55-gitops` for `taskboard55-api` (service-python). The system criteria and the contract below are binding: every criterion of this spec implements one of them and names it: `(system AC-<NNN>.<n>)`.

### System criteria

- **AC-001.1** Given tasks "A" and "B" created through `POST /tasks` of the Task API, when every instance of the Task API is restarted (or a new version is deployed), then `GET /tasks` returns both tasks with the same `id`, `title` and `due_date` as before, in creation order, and a task created afterwards gets an `id` greater than every existing `id`.
- **AC-001.2** Given the system with its database, when a client uses `POST /tasks` and `GET /tasks`, then the request and response contract of the Task API's spec 001 is kept unchanged: paths, the fields `id`, `title`, `due_date`, the status codes `201`, `200` and `422`, the title rule (1 to 200 characters, at least one non-whitespace character) and the `YYYY-MM-DD` due date rule. (guard)
- **AC-001.3** Given the Task API is running and its database is unreachable, when a client sends `GET /tasks` or `POST /tasks`, then the response is `503` with a JSON body holding `detail` `"Task storage unavailable"`, no task is created, and once the database is reachable again the same requests succeed without restarting the Task API.
- **AC-001.8** Given a task created through the website, when the website and the Task API are restarted, then the website's start page still shows that task.

### Contract

Provider `taskboard55-api`, consumer `taskboard55-web` (server side only). The website reaches the API at `TASK_API_URL` (`http://taskboard55-api` in every environment). No authentication, no CORS. All bodies are JSON (`Content-Type: application/json`).

Task object: `{"id": <integer, assigned by the API, increasing>, "title": <string>, "due_date": <"YYYY-MM-DD" string or null>}`.

| Call | Request | Success | Other answers |
|---|---|---|---|
| `GET /tasks` | none | `200`, JSON array of task objects in creation order (ascending `id`), `[]` when there are none | `503` `{"detail": "Task storage unavailable"}` when the database is unreachable |
| `POST /tasks` | `{"title": <string>, "due_date": <"YYYY-MM-DD" or null, optional>}`; unknown fields are ignored | `201`, the created task object | `422` validation error (see Errors); `503` `{"detail": "Task storage unavailable"}`, nothing stored |

Unchanged from the Task API's spec 001; the only addition is the `503` answer. `GET /health` and `GET /ready` keep their behaviour. No events.

### Rules

```yaml
rules:
  - id: title-required
    endpoint: POST /tasks
    field: title
    kind: required
    value: true
    code: missing
    provider: taskboard55-api
    consumers: [taskboard55-web]
  - id: title-min
    endpoint: POST /tasks
    field: title
    kind: min_length
    value: 1
    code: string_too_short
    provider: taskboard55-api
    consumers: [taskboard55-web]
  - id: title-max
    endpoint: POST /tasks
    field: title
    kind: max_length
    value: 200
    code: string_too_long
    provider: taskboard55-api
    consumers: [taskboard55-web]
```

Prose rules: a title must contain at least one non-whitespace character (the API answers `422` with `type` `value_error`; the website checks `title.trim() !== ""` before sending) and is stored as sent, not trimmed. `due_date` is a calendar date in `YYYY-MM-DD` form or `null`; the website sends the value of its date input (always that form) or `null` when the input is empty, and the API answers `422` otherwise. Past dates are accepted.

### Errors

`service-python` provider:

```yaml
errors:
  status: 422
  body: {list: detail, field: loc, rule: type, message: msg}
  unlisted: {message: "The task could not be saved. Try again later."}
  shown: {taskboard55-web: fixed}
```

The website never shows the API's `msg` text: on `422` from `POST /tasks` it shows its own fixed message "Enter a title of 1 to 200 characters." next to the title field and keeps the input. `503` from either call, any status the contract does not list (including other `4xx` and `5xx`), a body that is not the expected JSON, a connection error or a timeout is treated as unavailable: for `GET /tasks` the page shows "Tasks could not be loaded. Try again later." in place of the list, for `POST /tasks` it shows "The task could not be saved. Try again later." and keeps the input. The website's start page itself still answers `200` in these cases.

### Timeouts

- Website to `GET /tasks`: 5 seconds overall; on timeout or connection error the page renders with "Tasks could not be loaded. Try again later." No retry within the request.
- Website to `POST /tasks`: 5 seconds overall; on timeout or connection error "The task could not be saved. Try again later." No automatic retry (a retry could create a duplicate task); the person submits again.
- Task API to Postgres: connect timeout 3 seconds and statement timeout 3 seconds, so the API answers `503` within the website's 5 seconds when the database is down or slow; each request tries a fresh connection from the pool, so the API recovers without a restart once the database is back.

### Contract rules

Copy: `contract/001-persistent-tasks-in-postgres-with-a-web.json`, from plan `001-persistent-tasks-in-postgres-with-a-web` at `ika100-demo/taskboard55-gitops@321bdf2`. The repo's contract check reads it.

| Rule | Endpoint | Field | Kind | Value | Status | Code | Role |
|---|---|---|---|---|---|---|---|
| title-max | POST /tasks | title | max_length | 200 | 422 | string_too_long | provider |
| title-min | POST /tasks | title | min_length | 1 | 422 | string_too_short | provider |
| title-required | POST /tasks | title | required | True | 422 | missing | provider |

Errors: status 422; body `detail[]` of objects with `loc`, `type`, `msg`; the message shown: the provider's message at the field; responses the contract does not list: show "The task could not be saved. Try again later.".

### Provided by the system

The gitops part of this plan wires these for this repo; rely on them, do not ask for them again:

- resource `postgres`: env `DATABASE_URL`, `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER`, `PGPASSWORD`

### Notes for this repo

Connection from DATABASE_URL (PG* variables are also set by the system); no new public endpoint, /ready unchanged (spec A6).

## Stories

<!-- As a <persona>, I want <goal>, so that <benefit>. -->

## Acceptance criteria

- **AC-002.1** Given tasks "A" (due_date "2027-04-30") and "B" (no due date) created through POST /tasks, when the service is restarted against the same database (DATABASE_URL), then GET /tasks returns 200 with both tasks with the same id, title and due_date as before, in creation order (system AC-001.1, AC-001.8) (replaces AC-001.7)
- **AC-002.2** Given tasks exist in the database and the service was restarted, when a client sends POST /tasks with {"title": "C"}, then the response is 201 and its id is greater than every id GET /tasks listed before (system AC-001.1)
- **AC-002.3** Given the service runs against an empty database whose tasks table does not exist yet, when it starts and a client sends GET /tasks, then the service creates its schema itself and the response is 200 with [] (system AC-001.1)
- **AC-002.4** Given the service stores tasks in the database, when a client sends POST /tasks with a valid, a missing, a blank, a 201-character title or a due_date that is not a YYYY-MM-DD calendar date, then the responses are 201 with id, title and due_date, or 422 in the standard detail body, exactly as the criteria AC-001.1 to AC-001.6 of spec 001 state, and a rejected request stores no row (system AC-001.2)
- **AC-002.5** Given the service is running and its database is unreachable, when a client sends GET /tasks or POST /tasks with a valid body, then the response is 503 with the JSON body {"detail": "Task storage unavailable"} within 5 seconds, no task is stored, and GET /ready still answers 200 (system AC-001.3)
- **AC-002.6** Given the database was unreachable and becomes reachable again, when a client sends GET /tasks and POST /tasks without the service having been restarted, then they answer 200 and 201 as usual (system AC-001.3)

## Non-goals

## Assumptions

<!-- Spec 149: decisions taken by default, approved with the spec. One bullet each: - **A1** <the decision> (other option: <…>; affects AC-…). A revised one is struck through (~~…~~), never deleted. -->

## Open questions

<!-- Only what may not be decided by default (spec 149): security or access, money, destroying or migrating data, or a request too ambiguous to build. Approval is refused while any is open. Strike answered ones (~~…~~) and fold the answer into the criteria. -->

<!-- Priority levels (spec 196) for the product-manager's PRIORITY line: P0 an outage, data loss, a security problem, or something that blocks all other work; P1 a normal bug or feature; the fallback when nothing signals urgency; P2 cosmetic, a convenience, or something with an easy workaround. A reason is "P<n>: <phrase>", one of: P0: outage, data loss, security problem, blocks all other work; P1: normal bug or feature; P2: cosmetic, convenience, easy workaround. -->

## Changelog

- 2026-12-27 created from the system plan, with its criteria (spec 147)
- 2026-12-27 approved
- 2026-12-27 building
- 2026-12-27 done
