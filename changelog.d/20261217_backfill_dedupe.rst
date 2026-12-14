Fixed
^^^^^

- ``backfill_history`` no longer crashes with ``ON CONFLICT DO UPDATE cannot
  affect row a second time`` when an archived snapshot contains duplicate
  ``bgg_id`` rows (e.g. 2026-12-07): rows are deduplicated by game and day
  before the upsert.
