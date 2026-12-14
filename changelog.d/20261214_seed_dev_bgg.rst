Added
^^^^^

- New ``seed_dev_bgg`` management command (and ``just seed-dev-data``) that
  seeds the development database with a downscaled copy of real BoardGameGeek
  data: real games, ranks and rating history backfilled from public daily
  ranking snapshots, plus taxonomy, descriptions and images via the XML API.
- New ``backfill_history`` management command that replays archived daily
  ranking snapshots into ``RankHistory`` for a production catalog, with
  configurable date range and stride.
- New ``api.uploads.bgg_historicals`` module shared by both commands.
