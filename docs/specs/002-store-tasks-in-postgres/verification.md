# Verification — 002 Store tasks in Postgres

**Result:** pass
**Commit:** f4c12a0 · **Base:** aa6cdad · **Trace:** 6/6 criteria named by tests

| Criterion | Verdict | Tests | Implementation | Notes |
|---|---|---|---|---|
| AC-002.1 | met | `tests/test_tasks_postgres.py::test_restart_keeps_tasks` | `src/taskboard55_api/tasks/store.py:91-107`, `src/taskboard55_api/tasks/store.py:150` | "A" with `2027-04-30`, "B" with `null`; after `reset_task_store()` (restart seam, design) asserts `200` and the exact list with the same ids in order, and the rows are in the `tasks` table |
| AC-002.2 | met | `tests/test_tasks_postgres.py::test_new_task_after_restart_gets_greater_id` | `src/taskboard55_api/tasks/store.py:38` (identity column), `src/taskboard55_api/tasks/store.py:91-100` | asserts `201` and `id > max(listed ids)` after the restart |
| AC-002.3 | met | `tests/test_tasks_postgres.py::test_schema_is_created_on_empty_database` | `src/taskboard55_api/tasks/store.py:78-89`, `src/taskboard55_api/main.py:31-39` | asserts that the table is missing beforehand, `200` `[]`, and that the table exists afterwards (`to_regclass`) |
| AC-002.4 | met | `tests/test_tasks_postgres.py::test_valid_task_is_stored`, `::test_rejected_task_stores_no_row`; spec-001 guards in `tests/test_tasks.py` | `src/taskboard55_api/tasks/models.py` (unchanged), `src/taskboard55_api/tasks/store.py:91-100` | `201` with id/title/due_date plus the exact DB row; missing, empty, blank (`value_error`), 201 chars, feb-30, dotted and datetime all get `422` with `detail[].loc` naming the field and leave 0 rows |
| AC-002.5 | met | `tests/test_tasks_postgres.py::test_outage_answers_503` | `src/taskboard55_api/tasks/store.py:68-76`, `src/taskboard55_api/tasks/store.py:120-131` (3 s timeouts), `src/taskboard55_api/main.py:45-50` | GET and POST each get `503` with exactly `{"detail": "Task storage unavailable"}` in under 5 s, `/ready` `200`, rows only `["Before"]` |
| AC-002.6 | met | `tests/test_tasks_postgres.py::test_recovers_without_restart` | `src/taskboard55_api/tasks/store.py:122` (`pool_pre_ping=True`) | cut gives `503`; after restore with no reset, `GET` `200` and `POST` `201`, and the row is stored |

## Non-goals

The spec lists no non-goals. No new public endpoint was added, `/health` and `/ready` are unchanged (`src/taskboard55_api/main.py:63-72`), and there is no template layout change. ✔

## Deviations from the plan

- `tests/conftest.py`, `tests/test_tasks_postgres.py`, `tests/test_tasks.py` (removed the AC-001.7 test) are in no task's `files`. Acceptable: the plan says the acceptance tests are written before t2, and design.md calls for removing the AC-001.7 test.
- `docs/specs/001-.../spec.md`: AC-001.7 marked superseded by AC-002.1. Acceptable: the spec says "replaces AC-001.7".
- `docs/adr/001-postgres-storage-sqlalchemy-core.md`, `docs/adr/README.md`: in no task. Acceptable: design.md asks for this ADR.
- `contract/001-persistent-tasks-in-postgres-with-a-web.json`: the contract copy written by `/component:spec --from-plan`. Acceptable.
- `docs/backlog.md`: the generated index still shows 002 as `approved`. Acceptable: `cplat spec index` regenerates it.
- All tasks t1 to t3 have `done: true`.

## Contract

Matches design.md: paths, fields and `422` body unchanged. `503` is added on both routes, in the handler (`main.py:45-50`) and in OpenAPI (`tasks/api.py:16-35`). Schema and timeouts follow design "Data" and "Timeouts". ✔

## Unresolved test-review findings

| Test | Criterion | Finding |
|---|---|---|
| `test_outage_answers_503`, `test_recovers_without_restart` | AC-002.5 | fixture: `db_proxy` tolerates a missing `reset_task_store` (`tests/conftest.py:23-33`). Now moot: `reset_task_store` exists (`store.py:150`), so the proxy fixture really rebuilds the store against the proxy, and the assertions are unaffected. |

## Mutation check (report only)

10 of 20 mutants of the changed code were caught by the acceptance tests (50 %; spec 152, report only).

Survived (a test that names the criterion would fail if it checked this):
- `src/taskboard55_api/tasks/store.py:57 return value → None`
- `src/taskboard55_api/tasks/store.py:134 return value → None`
- `src/taskboard55_api/tasks/store.py:38 True → False`
- `src/taskboard55_api/tasks/store.py:39 False → True`
- `src/taskboard55_api/tasks/store.py:41 False → True`
- `src/taskboard55_api/tasks/store.py:38 True → False`
- `src/taskboard55_api/tasks/store.py:122 True → False`
- `src/taskboard55_api/tasks/store.py:123 5 → 6`
- `src/taskboard55_api/tasks/store.py:125 3 → 4`
- `src/taskboard55_api/tasks/store.py:127 3 → 4`
