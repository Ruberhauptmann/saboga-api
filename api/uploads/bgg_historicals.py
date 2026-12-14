"""Access to the public BoardGameGeek ranking history archive.

The ``beefsack/bgg-ranking-historicals`` GitHub repository archives the
official BGG ranks dump as one CSV per day since 2016-10-12 (columns:
ID, Name, Year, Rank, Average, Bayes average, Users rated, URL,
Thumbnail). This module lists, downloads and parses those snapshots so
commands can backfill :class:`api.models.RankHistory` rows with real
historical data.

Used by the ``seed_dev_bgg`` and ``backfill_history`` management
commands; the weekly/daily ``sync_bgg`` XML API sync remains the source
for everything after the last archived snapshot.
"""

import csv
import io
import re
import time
from dataclasses import dataclass
from datetime import date

import requests

HISTORICALS_API = (
    "https://api.github.com/repos/beefsack/bgg-ranking-historicals/git/trees/master"
)
HISTORICALS_RAW = (
    "https://raw.githubusercontent.com/beefsack/bgg-ranking-historicals/master"
)
CSV_NAME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}\.csv$")
REQUEST_TIMEOUT = 30
DOWNLOAD_DELAY_SECONDS = 0.3
MAX_TRIES = 3


class HistoricalsError(RuntimeError):
    """Raised when the ranking history archive cannot be used."""


@dataclass(frozen=True)
class RankRow:
    bgg_id: int
    name: str | None
    year_published: int | None
    rank: int | None
    average_rating: float | None
    geek_rating: float | None
    usersrated: int | None


def list_snapshot_dates() -> list[date]:
    """Return every snapshot date available in the archive, oldest first."""
    try:
        response = requests.get(HISTORICALS_API, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        names = [entry["path"] for entry in response.json().get("tree", [])]
    except requests.RequestException as e:
        msg = f"Could not list available snapshots from {HISTORICALS_API}: {e}"
        raise HistoricalsError(msg) from e
    except (KeyError, TypeError, ValueError) as e:
        msg = f"Unexpected archive listing from {HISTORICALS_API}: {e}"
        raise HistoricalsError(msg) from e

    available = sorted(
        date.fromisoformat(name.removesuffix(".csv"))
        for name in names
        if CSV_NAME_RE.match(name)
    )
    if not available:
        msg = "The historicals repository lists no snapshot CSVs"
        raise HistoricalsError(msg)
    return available


def pick_sample_dates(available: list[date], count: int, stride: int) -> list[date]:
    """Pick up to `count` snapshot dates, oldest first, `stride` days apart.

    Walks back from the most recent snapshot in `stride`-day steps,
    falling back to the closest earlier available day when a date has
    no snapshot.
    """
    wanted: list[date] = []
    cursor = available[-1]
    oldest = available[0]
    available_set = set(available)
    while len(wanted) < count and cursor >= oldest:
        wanted.append(cursor)
        cursor = date.fromordinal(cursor.toordinal() - stride)
        while cursor >= oldest and cursor not in available_set:
            cursor = date.fromordinal(cursor.toordinal() - 1)
    wanted.reverse()
    return wanted


def _to_int(value: str | None) -> int | None:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


def _to_float(value: str | None) -> float | None:
    try:
        return float(str(value).strip())
    except (TypeError, ValueError):
        return None


def parse_csv(content: bytes) -> list[RankRow]:
    """Parse one daily snapshot CSV into ranked rows, best rank first."""
    reader = csv.DictReader(io.StringIO(content.decode("utf-8")))
    rows = []
    for raw in reader:
        try:
            bgg_id = int(raw["ID"])
        except (KeyError, ValueError, TypeError):
            continue
        rank = _to_int(raw.get("Rank"))
        if not bgg_id or rank is None:
            continue
        rows.append(
            RankRow(
                bgg_id=bgg_id,
                name=(raw.get("Name") or "").strip() or None,
                year_published=_to_int(raw.get("Year")),
                rank=rank,
                average_rating=_to_float(raw.get("Average")),
                geek_rating=_to_float(raw.get("Bayes average")),
                usersrated=_to_int(raw.get("Users rated")),
            )
        )
    rows.sort(key=lambda item: item.rank)
    return rows


def fetch_snapshot(snapshot_date: date) -> list[RankRow]:
    """Download and parse one daily snapshot; empty list if it does not exist."""
    url = f"{HISTORICALS_RAW}/{snapshot_date.isoformat()}.csv"
    for attempt in range(MAX_TRIES):
        try:
            response = requests.get(url, timeout=REQUEST_TIMEOUT)
            if response.status_code == 404:
                return []
            response.raise_for_status()
            time.sleep(DOWNLOAD_DELAY_SECONDS)
            return parse_csv(response.content)
        except requests.RequestException as e:
            if attempt == MAX_TRIES - 1:
                msg = f"Could not download snapshot {url}: {e}"
                raise HistoricalsError(msg) from e
            time.sleep(2**attempt)
    return []  # pragma: no cover - loop always returns or raises
