# 0011 — Test database: in-memory SQLite by default, docker Postgres via `SABOGA_TEST_DB`

- **Status:** Superseded by [0012](0012-django-test-framework.md) (runner mechanism); the `SABOGA_TEST_DB` convention carries over
- **Date:** 2027-01-01

## Context

`settings.py` points Django at the dockerized Postgres (`saboga-database`), which a
plain host `just test` cannot reach, so the suite initially had no database at all.
Endpoint tests need one. Adding pytest-django would give automatic test-database
creation and per-test rollback, but it is a new dependency (on the escalation
list), and the app's migrations are database-agnostic and apply to SQLite unchanged.

## Decision

`tests/conftest.py` configures the test database: in-memory SQLite by default
(`CONN_MAX_AGE=None` keeps the single connection alive across requests), or the
dockerized Postgres when `SABOGA_TEST_DB=<name>` is set (run from the
`saboga-manage` container with `POSTGRES_PASSWORD` set). Migrations are applied
once via `call_command("migrate")`. Tests against Postgres must use a scratch
database name, never the seeded `saboga` dev database.

## Consequences

- Host runs need neither docker nor Postgres.
- The concrete docker-environment command moved to ADR 0012 (Django's test
  runner creates/drops the test database itself, so no scratch DB is needed).
- Per-test cleanup is handled by `TestCase` transactions (ADR 0012).
