# 0012 — Run the test suite with Django's own test framework

- **Status:** Accepted
- **Date:** 2027-01-01

## Context

The suite started under pytest, with `tests/conftest.py` hand-rolling the test
database (in-memory SQLite, a manual `migrate`, `CONN_MAX_AGE=None`) plus an env
var for the dockerized Postgres. Django's own runner already does all of that:
DiscoverRunner creates and migrates `test_<NAME>` and drops it afterwards, and
`TestCase` rolls back per test.

## Decision

No pytest. `just test` runs
`coverage run --source=api manage.py test tests --settings=saboga_project.settings_test`.
The test settings module only selects the database: in-memory SQLite by default,
or the dockerized Postgres when `SABOGA_TEST_DB=<name>` is set (the runner then
creates/drops `test_<name>` — never point it at the seeded `saboga` dev DB).
Tests are `django.test.TestCase` / `SimpleTestCase`. This supersedes the
conftest mechanism of ADR 0011; its `SABOGA_TEST_DB` convention carries over.

## Consequences

- Host runs need no docker; docker-environment runs are a single
  manage-container command (no scratch database to create/drop by hand):

  ```bash
  docker compose -f api-testing/docker-compose.yml --profile manage run --rm -w /app \
    -v "$PWD/api:/app/api" -v "$PWD/tests:/app/tests" -v "$PWD/saboga_project:/app/saboga_project" \
    -e SABOGA_TEST_DB=saboga \
    saboga-manage python manage.py test tests --settings=saboga_project.settings_test
  ```

- pytest/pytest-cov leave the dev group; coverage comes from the `coverage`
  package and still emits `coverage.xml` for the CI coverage gate.
- No manual cleanup fixtures: `TestCase` transactions roll back per test.
