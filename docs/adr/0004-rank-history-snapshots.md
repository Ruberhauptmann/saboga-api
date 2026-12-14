# 0004 — Daily RankHistory snapshots for historical rank/rating data

- **Status:** Accepted
- **Date:** 2026-12-14

## Context

Every sync overwrites the current-state fields on `Boardgame` (rank, geek
rating, average rating). The product's core value — *historical* rating and
rank data — needs those values preserved over time, keyed by day.

## Decision

`RankHistory` stores one row per boardgame and sync day (unique constraint on
`(boardgame, date)`), written by the XML API sync. Re-running a sync on the
same day is safe. Current-state fields on `Boardgame` remain authoritative
for "now"; `RankHistory` is the time series.

## Consequences

- Trend/mover endpoints (`api/views/boardgame.py`) compute deltas across
  `RankHistory` rows with window parameters (default 7 days, max 365).
- History rows are never updated retroactively; corrections only affect
  current-state fields.
- The table grows one row per ranked game per day; plan retention if the
  catalog grows large.
