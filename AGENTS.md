# AGENTS.md

Saboga: a Django + DRF API over BoardGameGeek data — historical rank/rating
data for ranked games, plus co-occurrence graphs. Architecture decisions live
in [docs/adr/](docs/adr/README.md); read the index before larger changes.

## Commands

All Python commands run through **uv** (Python 3.13); the task runner is **just**.

```sh
just qa          # lint + type-check + test
just lint        # ruff check --fix
just format      # ruff format
just type        # ty check
just test        # pytest (currently no tests/ dir exists)
just django-makemigrations   # create migrations in a throwaway Docker container
make dev         # full local stack via docker compose (Traefik + Postgres + API)
```

One-off manage commands in the stack: `cd api-testing && docker compose -f docker-compose.yml --profile manage run saboga-manage python manage.py <cmd>`.
Data jobs: `sync_bgg` (BGG XML API2 sync, daily) → `build_graphs` (graph snapshots).

## Layout

```text
api/                    the single Django app
  models.py             Boardgame, taxonomies, RankHistory, graph snapshots
  serializers.py        DRF serializers
  views/                ViewSets + APIViews (one file per resource)
  urls.py               router + non-router endpoints
  uploads/              BGG ingestion: bgg_xml.py (API2), bgg_zip.py (dump backstop)
  graphs/               networkx build/analysis of co-occurrence projections
  management/commands/  sync_bgg, build_graphs
saboga_project/         Django project (settings, root urls)
api-testing/            docker-compose stacks, Dockerfiles, Traefik/Prometheus/Grafana config
docs/adr/               architecture decision records
changelog.d/            scriv changelog fragments
```

## Conventions

- One app (`api`). New resources: model → serializer → view in `api/views/` → route in `api/urls.py`; register non-router endpoints in `SabogaAPIRootView.extra_links`.
- Annotate every endpoint with `@extend_schema` (drf-spectacular); pagination is Link-header based project-wide.
- No `print`/`breakpoint` (ruff `T20`): use the Loki logger from `api/logger.py`.
- Type-check imports under `if TYPE_CHECKING:` (ruff `TC`).
- Commits to `main` are blocked by pre-commit — work on a feature branch.
- Add a changelog fragment in `changelog.d/` for user-visible changes.
- Configuration reaches the app via env vars (`POSTGRES_PASSWORD`, `BGG_USERNAME`, `BGG_PASSWORD`, `BGG_API_KEY`), set in `api-testing/.env` locally.
- Releases: bump the version in `pyproject.toml` on a `release/*` branch, then publish a GitHub release (CI builds/pushes the GHCR image).

## Gotchas

- `DEBUG = True` and a hardcoded `SECRET_KEY` are in `saboga_project/settings.py` — do not rely on env-based settings.
- URLs carry an `/api` prefix (`FORCE_SCRIPT_NAME`); Traefik strips it on the way in.
- The root `Makefile` has legacy conda/MongoDB targets; use the `justfile` instead.
- The published image uses the root `Dockerfile`; the dev image is `api-testing/Dockerfile` (note its `python3.12` base vs. the 3.13 requirement in `pyproject.toml`).
- There are no automated tests yet; `just qa` will fail at the test step.
