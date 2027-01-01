# Architecture Decision Records

ADRs capture the significant architectural decisions of Saboga in the form they were made.
Each record is immutable: superseded records stay in place and point to their replacement.

## Format

Lightweight MADR-style: Title, Status, Date, Context, Decision, Consequences.

## Index

| ADR | Decision | Status |
| --- | --- | --- |
| [0001](0001-django-drf-monolith.md) | Django + Django REST Framework monolith as the API | Accepted |
| [0002](0002-postgresql-datastore.md) | PostgreSQL as the sole datastore | Accepted |
| [0003](0003-bgg-ingestion-xml-api.md) | Catalog ingestion via the BGG XML API2, zip dump as backstop | Accepted |
| [0004](0004-rank-history-snapshots.md) | Daily RankHistory snapshots for historical rank/rating data | Accepted |
| [0005](0005-graph-snapshots-networkx.md) | Prebuilt graph snapshots with networkx, stored as JSON | Accepted |
| [0006](0006-openapi-first-drf.md) | OpenAPI schema with drf-spectacular, Link-header pagination | Accepted |
| [0007](0007-docker-compose-local-stack.md) | Local dev stack: Docker Compose, Traefik, mkcert TLS, `/api` prefix | Accepted |
| [0008](0008-observability-stack.md) | Prometheus, Grafana, Loki via django-prometheus | Accepted |
| [0009](0009-cicd-ghcr-releases.md) | CI/CD: lint + type checks, GHCR image on GitHub releases | Accepted |
| [0010](0010-tooling-uv-ruff-precommit.md) | Tooling: uv, ruff, ty, pre-commit, scriv changelogs | Accepted |
| [0011](0011-test-database.md) | Test database: in-memory SQLite by default, docker Postgres via `SABOGA_TEST_DB` | Superseded by 0012 |
| [0012](0012-django-test-framework.md) | Run the suite with Django's own test framework (`manage.py test`) | Accepted |

## Known gaps (not yet ADRs)

- Settings are not environment-driven: `DEBUG = True` and a hardcoded `SECRET_KEY` live in `saboga_project/settings.py`.
- The root `Makefile` still contains legacy conda/MongoDB targets predating ADR-0002; prefer `just` and the `justfile`.
