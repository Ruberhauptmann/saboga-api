# DB-backed tests in this repo

`tests/conftest.py` boots Django with a working database before any test runs:

- Default: in-memory SQLite, no docker needed. Run with `just test` / `just qa`.
- Against the dockerized Postgres: set `SABOGA_TEST_DB=<scratch-db-name>` (never
  the seeded `saboga` dev database), e.g. from the `saboga-manage` container:

  ```bash
  docker compose -f api-testing/docker-compose.yml --profile manage run --rm -w /app \
    -v "$PWD/api:/app/api" -v "$PWD/tests:/app/tests" \
    -e SABOGA_TEST_DB=saboga_pytest \
    saboga-manage uv run --with pytest python -m pytest tests/ --import-mode importlib -q
  ```

Migrations are applied once at bootstrap. Tests that write rows clean up with an
autouse fixture (see `tests/test_random_boardgame.py`). `FORCE_SCRIPT_NAME="/api"`
is prepended automatically, so request the bare path (e.g. `/boardgames/random/`).

See ADR 0011 (`docs/adr/0011-test-database.md`) for why this setup exists.
