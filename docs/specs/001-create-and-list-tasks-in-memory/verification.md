# Verification — 001 Create and list tasks in memory

**Result:** pass
**Commit:** abc1f51 · **Base:** 6727d8f · **Trace:** 7/7 criteria named by tests

| Criterion | Verdict | Tests | Implementation | Notes |
|---|---|---|---|---|
| AC-001.1 | met | `tests/test_tasks.py::test_create_task_without_due_date`, `tests/test_smoke_tasks.py::test_smoke_create_task` | `src/taskboard55_api/tasks/api.py:13`, `src/taskboard55_api/tasks/store.py:17`, `src/taskboard55_api/tasks/models.py:15` | no credentials sent; asserts 201, integer (non-bool) `id`, `title` "Buy milk", `due_date` null |
| AC-001.2 | met | `tests/test_tasks.py::test_create_task_with_due_date`, `::test_create_task_with_past_due_date` | `src/taskboard55_api/tasks/models.py:24`, `src/taskboard55_api/tasks/models.py:38` | asserts 201 and `due_date` "2027-04-30"; past date "2001-01-01" accepted the same way. `test_create_task_title_of_200_chars_accepted` is tagged AC-001.2 but checks the A4 length boundary (harmless) |
| AC-001.3 | met | `tests/test_tasks.py::test_list_is_empty_when_fresh` | `src/taskboard55_api/tasks/api.py:21`, `src/taskboard55_api/tasks/store.py:12` | asserts 200 and body `[]`; fresh store per test via autouse fixture `tests/conftest.py:12` |
| AC-001.4 | met | `tests/test_tasks.py::test_list_returns_tasks_in_creation_order`, `tests/test_smoke_tasks.py::test_smoke_list_in_creation_order`, `::test_smoke_list_answers_with_array` | `src/taskboard55_api/tasks/store.py:20`, `src/taskboard55_api/tasks/store.py:25` | asserts 200, titles exactly `["A","B","C"]` (so three objects, creation order), ids equal to create responses, each object has `id`, `title`, `due_date`; smoke variant checks own tasks only per design, read-only smoke checks the array for staging/prod |
| AC-001.5 | met | `tests/test_tasks.py::test_invalid_title_rejected[missing,int,null,list,empty,whitespace,too-long]` | `src/taskboard55_api/tasks/models.py:14`, `src/taskboard55_api/tasks/models.py:17` | asserts 422, `loc[-1] == "title"`, following `GET /tasks` is `[]` |
| AC-001.6 | met | `tests/test_tasks.py::test_invalid_due_date_rejected` (5 cases incl. the three named in the spec) | `src/taskboard55_api/tasks/models.py:8`, `src/taskboard55_api/tasks/models.py:24` | asserts 422, `loc[-1] == "due_date"`, no task created; before-validator blocks pydantic's lax date parsing |
| AC-001.7 | met | `tests/test_tasks.py::test_restart_clears_tasks` | `src/taskboard55_api/tasks/store.py:30`, `src/taskboard55_api/tasks/store.py:33` | restart modelled by `restart_service` (`tests/conftest.py:21`) installing a new empty store, as design.md decides; the store is a module-level in-memory instance with no disk, network or env access, so a real process restart starts empty |

## Non-goals

- No durable storage or cross-replica sharing: store is a process-local list (`store.py:9-30`). ✔
- No single-task read, update, complete or delete routes: only `POST /tasks` and `GET /tasks` (`api.py:13`, `api.py:21`). ✔
- No filtering, sorting or paging: `list()` returns all tasks in creation order. ✔
- No users, ownership or authentication: no dependency on credentials in either route. ✔
- `main.py` adds only the import and `app.include_router` (health, ready, metrics untouched); no template-owned layout changed. ✔

## Deviations from the plan

- `tests/test_tasks.py` and `tests/test_smoke_tasks.py` are in no task's `files`: written and reviewed in the acceptance-test phase before t1/t2 (commits ec5d900, 8e536a2); acceptable.
- `docs/specs/001-.../spec.md`, `plan.md`, `design.md` in the diff: spec artefacts, acceptable.
- All tasks (t1, t2) have `done: true`. No `ux.md` (service, no screens).
- design.md says the later durable store keeps "the same three methods"; `TaskStore` has two methods plus `get_task_store()`. Wording only; acceptable.

## Contract

Matches `design.md`: no auth, `201` with `{id, title, due_date}`, ids from 1 increasing by 1 (`store.py:14,19-20`, unit test `tests/test_task_store.py::test_ids_and_order`), FastAPI native 422 with no custom handler, unknown fields ignored (default `extra`, `tests/test_task_models.py::test_unknown_field_ignored`), title stored as sent (`tests/test_task_models.py::test_title_kept_as_sent`). ✔

## Mutation check (report only)

14 of 17 mutants of the changed code were caught by the acceptance tests (82 %; spec 152, report only).

Survived (a test that names the criterion would fail if it checked this):
- `src/taskboard55_api/tasks/store.py:33 return value → None`
- `src/taskboard55_api/tasks/store.py:14 1 → 2`
- `src/taskboard55_api/tasks/store.py:20 1 → 2`

## Docs

Checked README.md (docs:features, docs:usage) and docs/api.md at 28fae3f against spec.md and the code. Docs check ok, covers AC-001.1 to AC-001.7, none missing.

- Every statement matches the spec and code: routes, 201/200/422 outcomes, id from 1 growing by 1, null due_date, past dates accepted, creation order, in-memory only, no auth, unknown fields ignored, native 422 body with loc ending in the field.
- api.md "no id is used" on 422: true, validation runs before the store assigns an id (AC-001.5 test checks the following list only; acceptable).
- Deviations: none.
