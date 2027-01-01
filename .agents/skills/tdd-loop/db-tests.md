# DB-backed tests

Convention: Django projects use **Django's own test framework** — no pytest.
`manage.py test` (DiscoverRunner) with `django.test.TestCase` /
`SimpleTestCase` and a test-specific settings module:

- The test settings module only *selects* the database: in-memory SQLite by
  default, so a plain `manage.py test` / `just test` needs no setup and no
  docker.
- A dedicated env var (e.g. `SABOGA_TEST_DB=<name>`) targets the dockerized
  database; Django's test runner then creates and drops `test_<name>`
  automatically. Never point tests at a seeded dev database. Record the choice
  in an ADR if it had a rejected alternative.
- `TestCase` wraps each test in a transaction with rollback — no manual
  cleanup fixtures. `SimpleTestCase` that touches the DB needs
  `databases = {"default"}`.
- If the app sets `FORCE_SCRIPT_NAME` (e.g. `/api`), request the bare path in
  tests — the prefix is prepended automatically.

See the project's AGENTS.md "Testing philosophy" for the concrete commands.
