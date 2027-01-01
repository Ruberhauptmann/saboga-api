"""Update rank/rating data via the BGG XML API (needs BGG_API_KEY).

Replaces the automatic zip-dump import, whose endpoint is blocked.
Typical usage:

    python manage.py sync_bgg                     # refresh all known games
    python manage.py sync_bgg --discover          # also sweep for new games
    python manage.py sync_bgg --bgg-ids 174430,13 # selected games only
    python manage.py sync_bgg --limit 500         # top 500 by rank
    python manage.py sync_bgg --no-history        # current state only

Schedule it daily (cron, systemd timer or equivalent); rank/rating
snapshots land in RankHistory, keyed by day, so re-running the same day
is safe.
"""

from api.logger import configure_logger
from api.uploads import bgg_xml
from django.core.management.base import BaseCommand

logger = configure_logger()


class Command(BaseCommand):
    help = (
        "Sync rank/rating data from the BGG XML API2 "
        "and record RankHistory snapshots"
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--bgg-ids",
            type=str,
            default="",
            help="Comma-separated BGG ids to sync instead of all games",
        )
        parser.add_argument(
            "--limit",
            type=int,
            default=None,
            help="Only sync the first N games (ordered by rank)",
        )
        parser.add_argument(
            "--batch-size",
            type=int,
            default=bgg_xml.DEFAULT_BATCH_SIZE,
            help="Ids per thing request (default: %(default)s)",
        )
        parser.add_argument(
            "--delay",
            type=float,
            default=bgg_xml.DEFAULT_DELAY_SECONDS,
            help="Seconds between requests (default: %(default)s)",
        )
        parser.add_argument(
            "--discover",
            action="store_true",
            help="Sweep ids above the highest known bgg_id for new games",
        )
        parser.add_argument(
            "--stride",
            type=int,
            default=1000,
            help="Number of ids to probe during --discover (default: %(default)s)",
        )
        parser.add_argument(
            "--no-history",
            action="store_true",
            help="Skip writing RankHistory snapshots",
        )
        parser.add_argument(
            "--refresh-images",
            action="store_true",
            help="Re-download images even for games that already have one",
        )

    def handle(self, *args, **options):
        record_history = not options["no_history"]

        if options["bgg_ids"]:
            ids = [
                int(part)
                for part in options["bgg_ids"].split(",")
                if part.strip().isdigit()
            ]
            result = bgg_xml.sync_batch(
                ids, record_history=record_history
            )
        else:
            if options["discover"]:
                discovered = bgg_xml.discover_new(
                    stride=options["stride"],
                    batch_size=options["batch_size"],
                    delay_seconds=options["delay"],
                )
                self.stdout.write(
                    f"discovery: {discovered.discovered} new games, "
                    f"{discovered.updated} updated"
                )
            result = bgg_xml.sync_all(
                bgg_xml.SyncOptions(
                    batch_size=options["batch_size"],
                    delay_seconds=options["delay"],
                    limit=options["limit"],
                    record_history=record_history,
                    refresh_images=options["refresh_images"],
                )
            )

        self.stdout.write(
            f"done: {result.updated} updated, {result.discovered} new, "
            f"{result.missing} ids with no boardgame response"
        )
