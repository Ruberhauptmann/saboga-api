# 0003 — Catalog ingestion via the BGG XML API2, zip dump as backstop

- **Status:** Accepted
- **Date:** 2026-12-14

## Context

All data comes from BoardGameGeek. The automatic boardgames-ranks zip dump is
no longer reliably downloadable, so recurring updates cannot depend on it.
BGG assigns item ids sequentially, so new games can be discovered by probing
ids above the current maximum without relying on the 50-item "hot" list.

## Decision

Ingestion has two paths:

1. **Primary — XML API2 sync** (`python manage.py sync_bgg`, backed by
   `api/uploads/bgg_xml.py`): batched `thing?stats=1` requests authenticated
   with `settings.BGG_API_KEY`, throttled (batch size 20, 5 s delay, retries).
   Supports freshness sync of all known games, `--discover` sweeps for new
   ids, and id/limit selections. Intended to be scheduled daily.
2. **Backstop — manual zip upload** (`api/uploads/bgg_zip.py`, exposed at
   `POST /boardgames/import/`): parses `boardgames_ranks*.csv` from a BGG
   dump zip with strict validation (column check, ≥ 100 usable rows, low
   malformed ratio) and imports in a single transaction, for full
   reconciliation after sync outages.

After catalog changes, `python manage.py build_graphs` refreshes graph
snapshots (ADR-0005). Taxonomy entities (categories, designers, families,
mechanics) are upserted from the same `thing` responses.

## Consequences

- Syncs are polite-by-default and idempotent per day (see ADR-0004).
- The import endpoint is unauthenticated but validates uploads strictly;
  keep that trade-off if it is ever exposed beyond the local network.
- Credentials arrive via env vars `BGG_USERNAME`, `BGG_PASSWORD`,
  `BGG_API_KEY` (set in `api-testing/.env`).
