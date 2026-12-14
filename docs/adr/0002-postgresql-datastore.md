# 0002 — PostgreSQL as the sole datastore

- **Status:** Accepted
- **Date:** 2026-12-14

## Context

Earlier versions stored data in MongoDB (the legacy `make dump-dev-db` target
still references it). Version 0.0.54 (2025-10-15) switched the database.
Graph snapshots store node/edge lists as JSON documents, which a relational
database handles fine as JSON columns.

## Decision

Use PostgreSQL 17 (the `saboga-database` container) as the only datastore,
accessed through the Django ORM with psycopg 3. All tables use explicit
`db_table` names (`boardgames`, `categories`, `rank_history`, …). Graph data
lives in JSON columns (`nodes`, `edges`, `meta`) instead of a graph database.

## Consequences

- One database to back up, dump, and seed (`scripts/seed_dev_db.py`).
- JSON snapshots mean graph queries beyond the prebuilt analysis are not
  server-side; recomputation happens in Python via `build_graphs`.
- History data is relational (see ADR-0004), which is what the trends/movers
  endpoints need.
- MongoDB-era tooling in the root `Makefile` is dead and should not be used.
