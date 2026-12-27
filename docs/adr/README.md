# Architecture decision records

| ADR | Decision |
|---|---|
| [001](001-postgres-storage-sqlalchemy-core.md) | Services store data in Postgres through SQLAlchemy 2 Core on psycopg 3; the service bootstraps its own schema until a migration tool is needed |
