"""Backfill rank/rating history for the real catalog from archived snapshots.

The BGG XML API only yields one snapshot per day going forward, so the
history of a production database is limited to the days it has been
syncing. The public ``beefsack/bgg-ranking-historicals`` GitHub
repository archives the official daily ranks dump since 2016-10-12; this
command replays those archived snapshots into :class:`api.models.RankHistory`.

Every archived snapshot contains all ranked games, so a full daily
backfill of a ~30k-game catalog produces tens of millions of rows. The
default stride of 7 days matches a weekly ``sync_bgg`` cadence and keeps
the row count manageable; use ``--stride 1`` if you want every archived
day. Re-running is safe: rows are upserted per snapshot, keyed by game
and day.

Typical usage::

    python manage.py backfill_history                        # weekly, full range
    python manage.py backfill_history --stride 1             # every archived day
    python manage.py backfill_history --start 2020-01-01     # from a given day
    python manage.py backfill_history --end 2024-12-31       # up to a given day
    python manage.py backfill_history --create-games         # add unknown games
    python manage.py backfill_history --workers 12           # parallel downloads
"""

from datetime import date

from django.core.management.base import BaseCommand, CommandError

from api import models
from api.logger import configure_logger
from api.uploads import bgg_historicals

logger = configure_logger()

BULK_BATCH_SIZE = 1000


class Command(BaseCommand):
    help = (
        "Backfill RankHistory rows for all known games from the public "
        "daily BGG ranking snapshots (beefsack/bgg-ranking-historicals)"
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--start",
            type=str,
            default="",
            help="First snapshot date to import, YYYY-MM-DD (default: oldest)",
        )
        parser.add_argument(
            "--end",
            type=str,
            default="",
            help="Last snapshot date to import, YYYY-MM-DD (default: newest)",
        )
        parser.add_argument(
            "--stride",
            type=int,
            default=7,
            help="Days between imported snapshots (default: %(default)s)",
        )
        parser.add_argument(
            "--create-games",
            action="store_true",
            help="Also create Boardgame rows for games missing from the "
            "database (name/year/rank/ratings only, no taxonomy)",
        )
        parser.add_argument(
            "--workers",
            type=int,
            default=6,
            help="Parallel snapshot downloads (default: %(default)s)",
        )

    def handle(self, *args, **options):
        start = self._parse_date(options["start"], "--start")
        end = self._parse_date(options["end"], "--end")
        stride = options["stride"]
        workers = options["workers"]
        if stride < 1:
            raise CommandError("--stride must be at least 1")
        if workers < 1:
            raise CommandError("--workers must be at least 1")

        try:
            available = bgg_historicals.list_snapshot_dates()
        except bgg_historicals.HistoricalsError as e:
            raise CommandError(str(e)) from e

        selected_dates = [day for day in available if (start is None or day >= start)]
        selected_dates = [day for day in selected_dates if (end is None or day <= end)]
        if not selected_dates:
            raise CommandError("No archived snapshots in the requested range")
        # Keep every `stride`-th day, counting back from the newest so the
        # most recent data is always included.
        if stride > 1:
            newest = selected_dates[-1]
            selected_dates = [
                day for day in selected_dates if (newest - day).days % stride == 0
            ]

        known = dict(models.Boardgame.objects.values_list("bgg_id", "pk"))
        self.stdout.write(
            f"Importing {len(selected_dates)} snapshots "
            f"({selected_dates[0]} .. {selected_dates[-1]}) for "
            f"{len(known)} known games"
        )

        total_rows = 0
        # Process in chunks of `workers` so downloads run in parallel
        # while memory stays bounded.
        for chunk_start in range(0, len(selected_dates), workers):
            chunk = selected_dates[chunk_start : chunk_start + workers]
            written, known = self._import_snapshots(
                chunk, known, create_games=options["create_games"]
            )
            total_rows += written
            done = min(chunk_start + workers, len(selected_dates))
            self.stdout.write(f"  {done}/{len(selected_dates)} snapshots imported")
        self.stdout.write(
            self.style.SUCCESS(f"Backfill complete: {total_rows} history rows written")
        )

    @staticmethod
    def _parse_date(value: str, flag: str) -> date | None:
        if not value:
            return None
        try:
            return date.fromisoformat(value)
        except ValueError as e:
            msg = f"{flag} must be YYYY-MM-DD, got {value!r}"
            raise CommandError(msg) from e

    def _import_snapshots(
        self,
        snapshot_dates: list[date],
        known: dict[int, int],
        *,
        create_games: bool,
    ) -> tuple[int, dict[int, int]]:
        """Download a chunk of snapshots in parallel and upsert their rows.

        Returns the number of history rows written and the (possibly
        extended) mapping of BGG id to primary key.
        """
        from concurrent.futures import ThreadPoolExecutor

        with ThreadPoolExecutor(max_workers=len(snapshot_dates)) as pool:
            try:
                snapshots = list(
                    pool.map(bgg_historicals.fetch_snapshot, snapshot_dates)
                )
            except bgg_historicals.HistoricalsError as e:
                raise CommandError(str(e)) from e

        written = 0
        for snapshot_date, rows in zip(snapshot_dates, snapshots, strict=True):
            if create_games:
                known = self._create_missing_games(rows, known)
            # Some archived snapshots contain duplicate bgg_id rows (e.g.
            # 2026-12-07); dedupe by (boardgame, date), keeping the last
            # occurrence, or Postgres rejects the upsert batch with
            # "ON CONFLICT DO UPDATE cannot affect row a second time".
            by_key: dict[tuple[int, date], models.RankHistory] = {}
            for row in rows:
                if row.bgg_id not in known:
                    continue
                by_key[(known[row.bgg_id], snapshot_date)] = models.RankHistory(
                    boardgame_id=known[row.bgg_id],
                    date=snapshot_date,
                    bgg_rank=row.rank,
                    bgg_average_rating=row.average_rating,
                    bgg_geek_rating=row.geek_rating,
                    usersrated=row.usersrated,
                )
            history = list(by_key.values())
            for offset in range(0, len(history), BULK_BATCH_SIZE):
                models.RankHistory.objects.bulk_create(
                    history[offset : offset + BULK_BATCH_SIZE],
                    batch_size=BULK_BATCH_SIZE,
                    update_conflicts=True,
                    unique_fields=["boardgame", "date"],
                    update_fields=[
                        "bgg_rank",
                        "bgg_average_rating",
                        "bgg_geek_rating",
                        "usersrated",
                    ],
                )
            written += len(history)
        return written, known

    def _create_missing_games(
        self, rows: list[bgg_historicals.RankRow], known: dict[int, int]
    ) -> dict[int, int]:
        # Dedupe by bgg_id, keeping the last occurrence: some archived
        # snapshots contain duplicate rows, and bulk-creating two Boardgame
        # rows with the same bgg_id violates the bgg_id unique constraint.
        missing = {row.bgg_id: row for row in rows if row.bgg_id not in known}
        if not missing:
            return known
        created = models.Boardgame.objects.bulk_create(
            models.Boardgame(
                bgg_id=row.bgg_id,
                name=row.name or "",
                year_published=row.year_published,
                bgg_rank=row.rank,
                bgg_average_rating=row.average_rating,
                bgg_geek_rating=row.geek_rating,
            )
            for row in missing.values()
        )
        known.update({game.bgg_id: game.pk for game in created})
        return known
