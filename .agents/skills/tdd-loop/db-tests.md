# DB-backed tests

Check the project's AGENTS.md "Testing philosophy" for the concrete setup and
commands. The pattern this harness composes into projects:

- The test bootstrap (`tests/conftest.py`) owns database config, so a plain
  `pytest` / `just test` run needs no setup: tests get a throwaway database
  (in-memory SQLite or a scratch test DB) — never a seeded dev database.
- A dedicated env var switches the suite to the real database inside the
  docker stack (run from the project's manage container); document both modes
  in the conftest docstring, and record the choice in an ADR if it had a
  rejected alternative.
- Tests that write rows clean up with an autouse fixture.
- If the app sets `FORCE_SCRIPT_NAME` (e.g. `/api`), request the bare path in
  tests — the prefix is prepended automatically.
