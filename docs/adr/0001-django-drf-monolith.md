# 0001 — Django + Django REST Framework monolith as the API

- **Status:** Accepted
- **Date:** 2026-12-14

## Context

Saboga serves historical rating and rank data for ranked BoardGameGeek games.
It needs a JSON API with filtering, pagination, a documented schema, an admin
UI for the data, and management commands for ingestion jobs. The project
started as a Django app (project package `saboga_project`, single app `api`)
and has never needed more.

## Decision

Serve everything from a single Django (5.2.x) monolith with Django REST
Framework. One app (`api`) holds models, serializers, views, ingestion
(`api/uploads/`), and graph logic (`api/graphs/`). Django itself is a
transitive dependency (pulled in via `django-extensions`/DRF) rather than a
direct entry in `pyproject.toml`.

## Consequences

- Admin, ORM, migrations, and management-command infrastructure come for free.
- No service decomposition or background-job framework; long-running syncs run
  as `manage.py` commands (`sync_bgg`, `build_graphs`) scheduled externally.
- DRF ViewSets/APIView only; no Django templates beyond the admin.
- `api/` is the single app; new domain logic should stay inside it unless a
  second bounded context emerges.
