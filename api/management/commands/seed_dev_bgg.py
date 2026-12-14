"""Seed the development database with a downscaled copy of real BGG data.

Unlike :mod:`api.management.commands.sync_bgg`, which can only record
history from the day it first runs, this command backfills a realistic
catalog *and* its history from two sources:

1. The public ``beefsack/bgg-ranking-historicals`` GitHub repository,
   which archives the official BGG ranks dump as one CSV per day. A
   sampled subset of those snapshots (weekly by default) provides real
   games with real rank/rating history.
2. The BGG XML API2 (via :mod:`api.uploads.bgg_xml`, needs
   ``BGG_API_KEY``) for the taxonomy, descriptions and full-size cover
   images of the selected games, plus a fresh snapshot for today.

Typical usage::

    python manage.py seed_dev_bgg                      # top 100, 1 year weekly
    python manage.py seed_dev_bgg --top 20 --weeks 104 # small and old
    python manage.py seed_dev_bgg --flush              # wipe tables first
    python manage.py seed_dev_bgg --skip-taxonomy      # no BGG_API_KEY needed
"""

import time
from datetime import date

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from api import models
from api.logger import configure_logger
from api.uploads import bgg_historicals, bgg_xml

logger = configure_logger()


class Command(BaseCommand):
    help = (
        "Seed the dev database with real BGG games, taxonomy and rank "
        "history (downscaled from public snapshots + the XML API)"
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--top",
            type=int,
            default=100,
            help="Number of best-ranked games to seed (default: %(default)s)",
        )
        parser.add_argument(
            "--weeks",
            type=int,
            default=52,
            help="How many weeks of history to backfill (default: %(default)s)",
        )
        parser.add_argument(
            "--stride",
            type=int,
            default=7,
            help="Days between sampled history snapshots (default: %(default)s)",
        )
        parser.add_argument(
            "--flush",
            action="store_true",
            help="Delete all games, taxonomy and graph data before seeding",
        )
        parser.add_argument(
            "--skip-taxonomy",
            action="store_true",
            help="Skip the BGG XML API pass (no BGG_API_KEY needed)",
        )
        parser.add_argument(
            "--no-graphs",
            action="store_true",
            help="Skip building graph snapshots at the end",
        )

    def handle(self, *args, **options):
        top = options["top"]
        weeks = options["weeks"]
        stride = options["stride"]

        if options["flush"]:
            self._flush()

        try:
            available = bgg_historicals.list_snapshot_dates()
        except bgg_historicals.HistoricalsError as e:
            raise CommandError(str(e)) from e
        snapshot_dates = bgg_historicals.pick_sample_dates(available, weeks, stride)
        self.stdout.write(
            f"Downloading {len(snapshot_dates)} snapshots "
            f"({snapshot_dates[0]} .. {snapshot_dates[-1]})"
        )
        snapshots = {
            snapshot_date: bgg_historicals.fetch_snapshot(snapshot_date)
            for snapshot_date in snapshot_dates
        }

        latest = snapshots[snapshot_dates[-1]]
        selected = {row.bgg_id: row for row in latest[:top]}
        self.stdout.write(f"Seeding {len(selected)} games")

        pk_by_bgg_id = self._upsert_games(selected)
        history_rows = self._build_history(selected, snapshots, pk_by_bgg_id)
        self.stdout.write(f"Writing {history_rows} rank history rows")

        if not options["skip_taxonomy"]:
            self._sync_taxonomy()
        else:
            self.stdout.write("Skipping taxonomy (--skip-taxonomy)")

        if not options["no_graphs"]:
            self._build_graphs()
        self.stdout.write(self.style.SUCCESS("Dev seed complete"))

    def _flush(self) -> None:
        self.stdout.write("Flushing existing data")
        models.Boardgame.objects.all().delete()
        models.Category.objects.all().delete()
        models.Designer.objects.all().delete()
        models.Family.objects.all().delete()
        models.Mechanic.objects.all().delete()
        models.BoardgameNetwork.objects.all().delete()
        models.CategoryNetwork.objects.all().delete()
        models.DesignerNetwork.objects.all().delete()
        models.FamilyNetwork.objects.all().delete()
        models.MechanicNetwork.objects.all().delete()
        models.HeterogeneousGraphData.objects.all().delete()
        models.ProjectedGraphData.objects.all().delete()

    def _upsert_games(
        self, selected: dict[int, bgg_historicals.RankRow]
    ) -> dict[int, int]:
        """Create the games from the most recent snapshot.

        Returns a mapping of BGG id to Boardgame primary key.
        """
        pk_by_bgg_id = {}
        for row in selected.values():
            boardgame, _created = models.Boardgame.objects.get_or_create(
                bgg_id=row.bgg_id
            )
            boardgame.name = row.name or boardgame.name
            boardgame.year_published = row.year_published
            boardgame.bgg_rank = row.rank
            boardgame.bgg_average_rating = row.average_rating
            boardgame.bgg_geek_rating = row.geek_rating
            boardgame.save()
            pk_by_bgg_id[row.bgg_id] = boardgame.pk
        return pk_by_bgg_id

    def _build_history(
        self,
        selected: dict[int, bgg_historicals.RankRow],
        snapshots: dict[date, list[bgg_historicals.RankRow]],
        pk_by_bgg_id: dict[int, int],
    ) -> int:
        """Backfill RankHistory rows for the selected games.

        Rows are collected in a dict keyed by (primary key, date) so a
        game never appears twice for the same day in one insert: the
        newest snapshot can legitimately be today's date, and Postgres
        rejects an ON CONFLICT update touching a row twice.
        """
        history: dict[tuple[int, date], models.RankHistory] = {}
        for snapshot_date, rows in snapshots.items():
            by_id = {row.bgg_id: row for row in rows}
            for bgg_id, selected_row in selected.items():
                row = by_id.get(bgg_id, selected_row)
                history[(pk_by_bgg_id[bgg_id], snapshot_date)] = models.RankHistory(
                    boardgame_id=pk_by_bgg_id[bgg_id],
                    date=snapshot_date,
                    bgg_rank=row.rank,
                    bgg_average_rating=row.average_rating,
                    bgg_geek_rating=row.geek_rating,
                    usersrated=row.usersrated,
                )
        # Also record a snapshot for today (if not already covered by the
        # newest archive snapshot) so today's date exists even before the
        # next sync_bgg run.
        today = date.today()
        for bgg_id, row in selected.items():
            history.setdefault(
                (pk_by_bgg_id[bgg_id], today),
                models.RankHistory(
                    boardgame_id=pk_by_bgg_id[bgg_id],
                    date=today,
                    bgg_rank=row.rank,
                    bgg_average_rating=row.average_rating,
                    bgg_geek_rating=row.geek_rating,
                    usersrated=row.usersrated,
                ),
            )
        models.RankHistory.objects.bulk_create(
            history.values(),
            batch_size=500,
            update_conflicts=True,
            unique_fields=["boardgame", "date"],
            update_fields=[
                "bgg_rank",
                "bgg_average_rating",
                "bgg_geek_rating",
                "usersrated",
            ],
        )
        return len(history)

    def _sync_taxonomy(self) -> None:
        """Enrich the seeded games via the XML API (taxonomy, images)."""
        if not settings.BGG_API_KEY:
            self.stdout.write(
                self.style.WARNING(
                    "BGG_API_KEY is not set; skipping taxonomy, descriptions "
                    "and images. Set it or re-run with --skip-taxonomy to "
                    "silence this warning."
                )
            )
            return
        ids = list(
            models.Boardgame.objects.order_by("bgg_id").values_list("bgg_id", flat=True)
        )
        self.stdout.write(f"Syncing {len(ids)} games via the BGG XML API")
        result = bgg_xml.SyncResult()
        for start in range(0, len(ids), bgg_xml.DEFAULT_BATCH_SIZE):
            batch = ids[start : start + bgg_xml.DEFAULT_BATCH_SIZE]
            result += bgg_xml.sync_batch(batch)
            if start + bgg_xml.DEFAULT_BATCH_SIZE < len(ids):
                time.sleep(bgg_xml.DEFAULT_DELAY_SECONDS)
        self.stdout.write(
            f"XML API sync: {result.updated} updated, {result.missing} missing"
        )

    def _build_graphs(self) -> None:
        try:
            call_command("build_graphs")
        except Exception as e:
            self.stdout.write(
                self.style.WARNING(f"Graph build failed (continuing): {e}")
            )
