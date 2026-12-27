# ADR-001: Postgres storage sqlalchemy core

**Status:** Proposed (2026-12-27)

## Context

<!-- why a decision is needed: the forces and constraints -->

## Decision

Services store data in Postgres through SQLAlchemy 2 Core on psycopg 3; the service bootstraps its own schema until a migration tool is needed

## Consequences

<!-- what becomes easier or harder, what a later change must keep -->
