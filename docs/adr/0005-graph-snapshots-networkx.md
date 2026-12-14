# 0005 — Prebuilt graph snapshots with networkx, stored as JSON

- **Status:** Accepted
- **Date:** 2026-12-14

## Context

The API exposes co-occurrence networks of boardgames (mechanics, categories,
designers, families), including community detection and path/ego queries.
Computing these per request against the relational data would be slow and
hard to page, and the 0.0.x changelog shows repeated fixes while graphs were
computed during scraping.

## Decision

Build graphs offline with networkx (`api/graphs/`:
`cooccurrence.py` builds projections, `analysis.py` runs metrics/community
detection, `build.py` persists) via `python manage.py build_graphs`, and store
snapshots as JSON rows in `ProjectedGraphData` (per relation, including
derived `designer_style` and `category_mechanic` projections) and the legacy
per-entity `*Network` / `HeterogeneousGraphData` tables. API views
(`api/views/graphs.py`) only read the latest snapshot for a `graph_type`,
resolve node ids back to entities, and serve communities, paths, and ego
networks with strict size limits.

## Consequences

- Graph endpoints are cheap and stable; staleness is bounded by how often
  `build_graphs` runs (after syncs, see ADR-0003).
- Adding a new relation means touching the co-occurrence builder, the
  `GRAPH_TYPES`/`PROJECTION_TYPES` tuple, and a snapshot — no schema change.
- Snapshots are immutable history; each build creates a new row.
