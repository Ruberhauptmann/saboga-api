"""Parsing and importing the BoardGameGeek ranks data dump.

The dump is a zip archive containing ``boardgames_ranks.csv`` with columns
``id, name, yearpublished, rank, average, bayesaverage`` (plus extras we
ignore). Games with rank 0 are unranked.
"""

import csv
import io
import zipfile
from dataclasses import dataclass
from typing import TYPE_CHECKING, cast

from django.db import transaction

if TYPE_CHECKING:
    from django.db.models import CharField

from api import models
from api.logger import configure_logger

logger = configure_logger()

NAME_MAX_LENGTH = cast(
    "CharField",
    models.Boardgame._meta.get_field("name"),  # noqa: SLF001
).max_length
BATCH_SIZE = 1000

# The endpoint is unauthenticated, so it must refuse anything that is not
# unmistakably a real BGG ranks dump: a genuine dump has tens of thousands
# of ranked rows, so a toy upload fails these thresholds.
DUMP_CSV_MARKER = "boardgames_ranks"
MIN_VALID_ROWS = 100
MAX_MALFORMED_RATIO = 0.1


class BggZipError(ValueError):
    """Raised when the uploaded file is not a usable BGG ranks dump."""


@dataclass
class RanksRow:
    bgg_id: int
    name: str
    rank: int | None
    year_published: int | None
    average_rating: float | None
    geek_rating: float | None


@dataclass
class ParseResult:
    rows: list[RanksRow]
    total_rows: int
    skipped_unranked: int
    skipped_malformed: int
    duplicate_rows: int
    csv_name: str


# accepted header spellings -> canonical column
COLUMN_ALIASES = {
    "id": "id",
    "name": "name",
    "yearpublished": "yearpublished",
    "year": "yearpublished",
    "rank": "rank",
    "average": "average",
    "bayesaverage": "bayesaverage",
    "bayes": "bayesaverage",
}


def _open_ranks_csv(data: bytes) -> tuple[zipfile.ZipFile, str]:
    """Open the upload and locate the ranks CSV member, or raise BggZipError."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise BggZipError("Upload is not a valid zip archive.") from exc

    csv_members = [name for name in archive.namelist() if name.lower().endswith(".csv")]
    csv_name = next(
        (name for name in csv_members if DUMP_CSV_MARKER in name.lower()), None
    )
    if csv_name is None:
        raise BggZipError(
            "Zip archive does not contain a BGG ranks dump "
            f"(expected a CSV named like '{DUMP_CSV_MARKER}*.csv', "
            f"found {csv_members or 'no CSVs'})."
        )
    return archive, csv_name


def _read_rank_rows(
    archive: zipfile.ZipFile, csv_name: str, include_unranked: bool
) -> ParseResult:
    """Parse the CSV rows, validating the header; last row per bgg_id wins."""
    rows: list[RanksRow] = []
    total = skipped_unranked = skipped_malformed = duplicate_rows = 0
    with archive.open(csv_name) as raw:
        reader = csv.DictReader(
            io.TextIOWrapper(raw, encoding="utf-8-sig", errors="replace")
        )
        if reader.fieldnames is None:
            raise BggZipError(f"{csv_name} has no header row.")
        columns = {
            stripped: COLUMN_ALIASES[stripped]
            for header in reader.fieldnames
            if (stripped := header.strip().lower()) in COLUMN_ALIASES
        }
        required = {"id", "name"}
        if not required.issubset(columns):
            raise BggZipError(
                f"{csv_name} is missing required columns "
                f"{sorted(required - set(columns))}; found {sorted(columns)}."
            )

        # dedupe by bgg_id: last row wins, like the previous pandas importer
        by_id: dict[int, RanksRow] = {}
        for record in reader:
            total += 1
            parsed = _parse_row(record, columns)
            if parsed is None:
                skipped_malformed += 1
                continue
            if parsed.rank is None and not include_unranked:
                skipped_unranked += 1
                continue
            if parsed.bgg_id in by_id:
                duplicate_rows += 1
            by_id[parsed.bgg_id] = parsed
        rows = list(by_id.values())

    return ParseResult(
        rows, total, skipped_unranked, skipped_malformed, duplicate_rows, csv_name
    )


def parse_bgg_ranks_zip(data: bytes, include_unranked: bool = False) -> ParseResult:
    """Extract and parse the ranks CSV from the uploaded zip archive."""
    archive, csv_name = _open_ranks_csv(data)
    result = _read_rank_rows(archive, csv_name, include_unranked)

    if len(result.rows) < MIN_VALID_ROWS:
        raise BggZipError(
            f"Only {len(result.rows)} usable rows in {csv_name} — a real BGG ranks "
            f"dump contains tens of thousands. Upload refused."
        )
    if result.total_rows and (
        result.skipped_malformed / result.total_rows > MAX_MALFORMED_RATIO
    ):
        raise BggZipError(
            f"{result.skipped_malformed} of {result.total_rows} rows in {csv_name} "
            f"are malformed — this does not look like a BGG ranks dump. "
            "Upload refused."
        )

    logger.info(
        "Parsed %s rows from %s (%d unranked, %d malformed, %d duplicate skipped)",
        len(result.rows),
        csv_name,
        result.skipped_unranked,
        result.skipped_malformed,
        result.duplicate_rows,
    )
    return result


def _parse_row(record: dict[str, str], columns: dict[str, str]) -> RanksRow | None:
    def get(canonical: str) -> str | None:
        header = next((h for h, c in columns.items() if c == canonical), None)
        if header is None:
            return None
        value = record.get(header)
        if value is None or not value.strip():
            return None
        return value.strip()

    raw_id = get("id")
    raw_name = get("name")
    if raw_id is None or raw_name is None:
        return None
    try:
        bgg_id = int(raw_id)
    except ValueError:
        return None
    if bgg_id <= 0:
        return None

    def to_int(raw: str | None) -> int | None:
        if raw is None:
            return None
        try:
            return int(float(raw))
        except ValueError:
            return None

    def to_float(raw: str | None) -> float | None:
        if raw is None:
            return None
        try:
            return float(raw)
        except ValueError:
            return None

    rank = to_int(get("rank"))
    return RanksRow(
        bgg_id=bgg_id,
        name=raw_name[:NAME_MAX_LENGTH],
        rank=rank if rank not in (0, None) else None,
        year_published=to_int(get("yearpublished")),
        average_rating=to_float(get("average")),
        geek_rating=to_float(get("bayesaverage")),
    )


@transaction.atomic
def import_ranks(result: ParseResult) -> dict:
    """Upsert parsed rows into Boardgame, batched to stay memory-friendly."""
    by_bgg_id = {
        game.bgg_id: game
        for game in models.Boardgame.objects.filter(
            bgg_id__in=[row.bgg_id for row in result.rows]
        )
    }

    to_create: list[models.Boardgame] = []
    to_update: list[models.Boardgame] = []
    for row in result.rows:
        game = by_bgg_id.get(row.bgg_id)
        if game is None:
            to_create.append(
                models.Boardgame(
                    bgg_id=row.bgg_id,
                    name=row.name,
                    bgg_rank=row.rank,
                    bgg_geek_rating=row.geek_rating,
                    bgg_average_rating=row.average_rating,
                    year_published=row.year_published,
                )
            )
            continue
        game.name = row.name
        game.bgg_rank = row.rank
        game.bgg_geek_rating = row.geek_rating
        game.bgg_average_rating = row.average_rating
        game.year_published = row.year_published
        to_update.append(game)

    models.Boardgame.objects.bulk_create(to_create, batch_size=BATCH_SIZE)
    models.Boardgame.objects.bulk_update(
        to_update,
        ["name", "bgg_rank", "bgg_geek_rating", "bgg_average_rating", "year_published"],
        batch_size=BATCH_SIZE,
    )

    summary = {
        "csv_file": result.csv_name,
        "total_rows": result.total_rows,
        "created": len(to_create),
        "updated": len(to_update),
        "skipped_unranked": result.skipped_unranked,
        "skipped_malformed": result.skipped_malformed,
        "duplicate_rows": result.duplicate_rows,
    }
    logger.info("Imported BGG ranks: %s", summary)
    return summary
