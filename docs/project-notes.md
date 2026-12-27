# Project notes

## Deliberate deviations

- The devbox package `postgresql@16` exists for the test cluster, so tests need `devbox shell` or `TEST_DATABASE_URL`.
- The service bootstraps its own schema at startup (`ensure_schema`); Alembic comes with the first schema change.
