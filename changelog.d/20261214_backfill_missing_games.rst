Fixed
^^^^^

- ``backfill_history --create-games`` no longer crashes with a duplicate-key
  error on archived snapshots that contain duplicate ``bgg_id`` rows (e.g.
  2026-12-07): missing games are deduplicated by ``bgg_id`` before creation.
