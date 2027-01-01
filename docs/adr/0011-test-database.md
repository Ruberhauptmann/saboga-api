# 0011 — Test database: in-memory SQLite by default, docker Postgres via `SABOGA_TEST_DB`

- **Status:** Accepted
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

- Host runs (`just test`, `just qa`) need neither docker nor Postgres.
- Docker-environment runs from the `saboga-manage` container (create the
  scratch DB first with `docker exec saboga-database su postgres -c "psql -c
  'CREATE DATABASE saboga_pytest'"`, drop it after):

  ```bash
  docker compose -f api-testing/docker-compose.yml --profile manage run --rm -w /app \
    -v "$PWD/api:/app/api" -v "$PWD/tests:/app/tests" \
    -e SABOGA_TEST_DB=saboga_pytest \
    saboga-manage uv run --with pytest python -m pytest tests/ --import-mode importlib -q
  ```

  A `just test-docker` recipe wrapping this is the documented follow-up.
- Per-test cleanup is manual (delete rows in an autouse fixture) until pytest-django
  is adopted; adopting it later supersedes this ADR rather than contradicting it.
