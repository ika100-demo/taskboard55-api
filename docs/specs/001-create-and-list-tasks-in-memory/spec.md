---
spec_id: 001-create-and-list-tasks-in-memory
title: Create and list tasks in memory
status: done
priority: P1
shape: service-python
docs: needed
---

# 001 — Create and list tasks in memory

## Problem

The Task API answers only health and metrics today: a client has no way to record a task or see the tasks recorded so far. This first feature gives clients the core of the task board, creating a task with a title and an optional due date and listing all tasks, so that a client can be built against the API now. Tasks live in the service's memory only; durable storage is a later step.

## Stories

As an API client, I want to create a task with a title and, optionally, a due date, so that I can record what needs doing and by when.

As an API client, I want to list all tasks, so that I can show the board's current content.

## Acceptance criteria

- **AC-001.1** Given a running service, when a client without any credentials sends `POST /tasks` with the JSON body `{"title": "Buy milk"}`, then the response is `201` with a JSON body holding `id` (an integer), `title` `"Buy milk"` and `due_date` `null`. (smoke)
- **AC-001.2** Given a running service, when a client sends `POST /tasks` with `{"title": "File taxes", "due_date": "2027-04-30"}`, then the response is `201` and its body holds `due_date` `"2027-04-30"`; a due date in the past is accepted the same way.
- **AC-001.3** Given a freshly started service with no tasks, when a client sends `GET /tasks`, then the response is `200` with the JSON body `[]`.
- **AC-001.4** Given tasks "A", "B" and "C" created in that order, when a client without any credentials sends `GET /tasks`, then the response is `200` with a JSON array of three objects, each with `id`, `title` and `due_date`, in creation order, and each `id` equal to the one its create response returned. (smoke)
- **AC-001.5** Given a running service, when a client sends `POST /tasks` whose `title` is missing, not a string, empty, only whitespace or longer than 200 characters, then the response is `422` and a following `GET /tasks` lists no new task.
- **AC-001.6** Given a running service, when a client sends `POST /tasks` with a `due_date` that is not a calendar date in `YYYY-MM-DD` form (such as `"2027-02-30"`, `"30.04.2027"` or `"2027-04-30T10:00:00"`), then the response is `422` and no task is created.
- ~~**AC-001.7**~~ superseded by AC-002.1 on 2026-12-27: Given tasks created in a running service, when the service is restarted, then `GET /tasks` returns `[]`.

## Non-goals

- Durable storage or sharing tasks between several replicas of the service.
- Reading, updating, completing or deleting a single task.
- Filtering, sorting other than by creation, and paging of the list.
- Users, ownership or authentication of tasks: in this in-memory first version anyone who reaches the API may create and list all tasks (decided 2026-12-27).

## Assumptions

- **A1** Paths are `POST /tasks` and `GET /tasks` with JSON bodies and fields `id`, `title`, `due_date` (other option: a versioned prefix such as `/v1/tasks`; affects AC-001.1, AC-001.2, AC-001.3, AC-001.4).
- **A2** `id` is an integer assigned by the service, starting at 1 and increasing by one per created task (other option: a UUID string; affects AC-001.1, AC-001.4).
- **A3** The due date is a calendar date without time, ISO `YYYY-MM-DD`, and past dates are accepted (other option: a date-time with time zone, or rejecting past dates; affects AC-001.2, AC-001.6).
- **A4** A title has 1 to 200 characters and must contain a non-whitespace character; it is stored as sent (other option: trimmed, or another limit; affects AC-001.1, AC-001.5).
- **A5** Invalid input answers `422` in the framework's standard validation error body, naming the failing field (other option: `400` with a custom error body; affects AC-001.5, AC-001.6).
- **A6** The list returns all tasks in creation order without paging or a size limit (other option: newest first, or a page size; affects AC-001.4).
- **A7** Unknown fields in the create body are ignored (other option: reject with `422`; affects AC-001.1).

## Open questions

- ~~Who may create and list tasks, given the API is reachable without login (the repos are public and the API is exposed to the browser)? (suggested: anyone who reaches the API, no authentication for this in-memory first version; affects AC-001.1, AC-001.4 or a new criterion)~~ Answered 2026-12-27: anyone who reaches the API, no authentication; folded into AC-001.1, AC-001.4 and the non-goals.

<!-- Priority levels (spec 196) for the product-manager's PRIORITY line: P0 an outage, data loss, a security problem, or something that blocks all other work; P1 a normal bug or feature; the fallback when nothing signals urgency; P2 cosmetic, a convenience, or something with an easy workaround. A reason is "P<n>: <phrase>", one of: P0: outage, data loss, security problem, blocks all other work; P1: normal bug or feature; P2: cosmetic, convenience, easy workaround. -->

## Changelog

- 2026-12-27 created
- 2026-12-27 priority P1 proposed: P1: normal bug or feature
- 2026-12-27 amended: open question on access answered (anyone, no authentication), folded into AC-001.1, AC-001.4 and the non-goals
- 2026-12-27 approved
- 2026-12-27 building
- 2026-12-27 done
- 2026-12-27 AC-001.7 superseded by AC-002.1
