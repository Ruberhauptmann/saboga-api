"""Periodic catalog sync through the BoardGameGeek XML API2.

The ranks zip dump is no longer downloadable automatically, so recurring
updates go through the official API, authenticated with
``settings.BGG_API_KEY``. Each ``thing?stats=1`` request refreshes both the
rank/rating data and the descriptive/taxonomy data of the returned games,
and writes a :class:`api.models.RankHistory` snapshot per day.

Two operations are supported:

* **Freshness sync**: batch ``thing`` requests for every known boardgame,
  updating all fields and writing history snapshots.
* **Discovery sweep**: BGG assigns item ids sequentially, so any boardgame
  added after the last known one has a higher id. Probing the id range just
  above the current maximum (filtered to ``type=boardgame``) picks up new
  games without relying on the ``hot`` list, which only covers 50 titles.

The manual zip upload (``api.uploads.bgg_zip``) remains the backstop for
full reconciliation, e.g. after a long sync outage.
"""

import html
import io
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import date

import requests
from django.conf import settings
from django.core.files.base import ContentFile
from django.db import transaction
from PIL import Image
from django.db.models import F, Max

from api import models
from api.logger import configure_logger

logger = configure_logger()

THING_URL = "https://boardgamegeek.com/xmlapi2/thing"
DEFAULT_BATCH_SIZE = 20
DEFAULT_DELAY_SECONDS = 5.0
MAX_TRIES = 10


class BggApiError(RuntimeError):
    """Raised when the XML API cannot be used at all."""


@dataclass
class GameData:
    bgg_id: int
    name: str | None
    description: str | None
    year_published: int | None
    minplayers: int | None
    maxplayers: int | None
    playingtime: int | None
    minplaytime: int | None
    maxplaytime: int | None
    rank: int | None
    average_rating: float | None
    geek_rating: float | None
    usersrated: int | None
    image_url: str | None = None
    thumbnail_url: str | None = None
    categories: list[tuple[int, str]] = field(default_factory=list)
    designers: list[tuple[int, str]] = field(default_factory=list)
    families: list[tuple[int, str]] = field(default_factory=list)
    mechanics: list[tuple[int, str]] = field(default_factory=list)


TAXONOMY_FIELDS: tuple[tuple[str, str, type[models.BaseModel]], ...] = (
    ("categories", "boardgamecategory", models.Category),
    ("designers", "boardgamedesigner", models.Designer),
    ("families", "boardgamefamily", models.Family),
    ("mechanics", "boardgamemechanic", models.Mechanic),
)


@dataclass
class SyncResult:
    updated: int = 0
    discovered: int = 0
    missing: int = 0

    def __add__(self, other: "SyncResult") -> "SyncResult":
        return SyncResult(
            updated=self.updated + other.updated,
            discovered=self.discovered + other.discovered,
            missing=self.missing + other.missing,
        )


@dataclass(frozen=True)
class SyncOptions:
    """Knobs for :func:`sync_all`, bundled into one options object."""

    batch_size: int = DEFAULT_BATCH_SIZE
    delay_seconds: float = DEFAULT_DELAY_SECONDS
    limit: int | None = None
    record_history: bool = True
    refresh_images: bool = False


def _sleep_backoff(number_of_tries: int, detail: str) -> None:
    waiting_seconds = 2**number_of_tries
    logger.warning("%s. Retrying after %s seconds", detail, waiting_seconds)
    time.sleep(waiting_seconds)


def fetch_thing(ids: list[int]) -> ET.Element:
    """Fetch ``thing?stats=1`` for a batch of ids, retrying transient errors."""
    if not settings.BGG_API_KEY:
        raise BggApiError("BGG_API_KEY is not set")
    ids_string = ",".join(map(str, ids))
    url = f"{THING_URL}?id={ids_string}&stats=1&type=boardgame"
    for number_of_tries in range(MAX_TRIES):
        try:
            response = requests.get(
                url,
                timeout=10,
                headers={"Authorization": f"Bearer {settings.BGG_API_KEY}"},
            )
            if response.status_code in (429, 500, 502, 503):
                _sleep_backoff(number_of_tries, f"HTTP {response.status_code}")
                continue
            if response.status_code == 401:
                raise BggApiError(
                    "BGG API rejected the key (401). Check BGG_API_KEY."
                )
            response.raise_for_status()
            return ET.fromstring(response.content)
        except (
            requests.exceptions.ChunkedEncodingError,
            requests.exceptions.ConnectionError,
            requests.exceptions.ReadTimeout,
            ET.ParseError,
        ) as e:
            _sleep_backoff(number_of_tries, repr(e))
    raise BggApiError(f"Giving up on {url} after {MAX_TRIES} tries")


def _map_to[T](func, value: str | None):
    return None if not value or value == "Not Ranked" else func(value)


def _extract_int(item: ET.Element, key: str) -> int | None:
    element = item.find(key)
    value = element.get("value") if element is not None else None
    return int(value) if value is not None else None


def _extract_links(item: ET.Element, link_type: str) -> list[tuple[int, str]]:
    links = []
    for link in item.findall(f".//link[@type='{link_type}']"):
        name = link.get("value")
        raw_id = link.get("id")
        if name and raw_id and not name.startswith("Admin"):
            links.append((int(raw_id), name))
    return links


def parse_game(item: ET.Element) -> GameData:
    """Extract all relevant data from one ``<item>`` of a thing response."""
    statistics = item.find("statistics")
    ratings = statistics.find("ratings") if statistics is not None else None

    def rating_value(key: str) -> str | None:
        if ratings is None:
            return None
        element = ratings.find(key)
        return element.get("value") if element is not None else None

    rank_element = (
        ratings.find(".//rank[@name='boardgame']") if ratings is not None else None
    )
    rank = _map_to(int, rank_element.get("value")) if rank_element is not None else None

    name_element = item.find("name[@type='primary']") or item.find("name")
    name = (
        _map_to(str, name_element.get("value")) if name_element is not None else None
    )

    description_element = item.find("description")
    description = (
        html.unescape(description_element.text)
        if description_element is not None and description_element.text
        else None
    )

    image_element = item.find("image")
    thumbnail_element = item.find("thumbnail")

    return GameData(
        bgg_id=int(item.get("id", 0)),
        name=name,
        description=description,
        year_published=_extract_int(item, "yearpublished"),
        minplayers=_extract_int(item, "minplayers"),
        maxplayers=_extract_int(item, "maxplayers"),
        playingtime=_extract_int(item, "playingtime"),
        minplaytime=_extract_int(item, "minplaytime"),
        maxplaytime=_extract_int(item, "maxplaytime"),
        rank=rank,
        average_rating=_map_to(float, rating_value("average")),
        geek_rating=_map_to(float, rating_value("bayesaverage")),
        usersrated=_map_to(int, rating_value("usersrated")),
        image_url=image_element.text if image_element is not None else None,
        thumbnail_url=thumbnail_element.text if thumbnail_element is not None else None,
        categories=_extract_links(item, "boardgamecategory"),
        designers=_extract_links(item, "boardgamedesigner"),
        families=_extract_links(item, "boardgamefamily"),
        mechanics=_extract_links(item, "boardgamemechanic"),
    )


def _apply_taxonomy(boardgame: models.Boardgame, data: GameData) -> None:
    for field_name, _link_type, model in TAXONOMY_FIELDS:
        links = getattr(data, field_name)
        entities = [
            model.objects.get_or_create(bgg_id=bgg_id, defaults={"name": name})[0]
            for bgg_id, name in links
        ]
        getattr(boardgame, field_name).set(entities)


def _fetch_image(url: str) -> bytes | None:
    try:
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        content = response.content
        return content if content else None
    except requests.RequestException as e:
        logger.warning("Failed to download image %s: %s", url, e)
        return None


def _image_filename(bgg_id: int, url: str | None) -> str:
    suffix = ".jpg"
    if url and "." in url.rsplit("/", 1)[-1]:
        raw_suffix = url.rsplit(".", 1)[-1].lower()
        if raw_suffix in {"jpg", "jpeg", "png", "webp", "gif"}:
            suffix = f".{raw_suffix}"
    return f"{bgg_id}{suffix}"


def _make_thumbnail(content: bytes, size: int = 128) -> bytes | None:
    try:
        with Image.open(io.BytesIO(content)) as img:
            rgb = img.convert("RGB")
            rgb.thumbnail((size, size))
            buffer = io.BytesIO()
            rgb.save(buffer, format="JPEG")
            return buffer.getvalue()
    except OSError as e:
        logger.warning("Failed to build thumbnail: %s", e)
        return None


def _sync_image(
    boardgame: models.Boardgame, data: GameData, *, refresh: bool
) -> None:
    """Download the game image and generate its thumbnail if missing."""
    url = data.image_url or data.thumbnail_url
    if not url or (boardgame.image and not refresh):
        return

    content = _fetch_image(url)
    if content is None:
        return

    filename = _image_filename(data.bgg_id, url)
    boardgame.image.save(filename, ContentFile(content), save=False)
    if thumbnail_content := _make_thumbnail(content):
        boardgame.thumbnail.save(
            f"{data.bgg_id}-thumbnail.jpg", ContentFile(thumbnail_content), save=False
        )
    boardgame.save(update_fields=["image", "thumbnail", "updated_at"])


def sync_batch(
    ids: list[int],
    *,
    snapshot_date: date | None = None,
    record_history: bool = True,
    refresh_images: bool = False,
) -> SyncResult:
    """Update all data for one batch of ids and write rank/rating snapshots."""
    root = fetch_thing(ids)
    result = SyncResult(missing=len(ids))
    if snapshot_date is None:
        snapshot_date = date.today()
    synced: list[tuple[models.Boardgame, GameData]] = []

    with transaction.atomic():
        for item in root.findall("item"):
            data = parse_game(item)
            result.missing -= 1
            boardgame, created = models.Boardgame.objects.get_or_create(
                bgg_id=data.bgg_id
            )
            if created:
                result.discovered += 1
                logger.info("Discovered new boardgame %s (%s)", data.bgg_id, data.name)
            if data.name:
                boardgame.name = data.name
            boardgame.description = data.description or ""
            boardgame.year_published = data.year_published
            boardgame.minplayers = data.minplayers
            boardgame.maxplayers = data.maxplayers
            boardgame.playingtime = data.playingtime
            boardgame.minplaytime = data.minplaytime
            boardgame.maxplaytime = data.maxplaytime
            boardgame.bgg_rank = data.rank
            boardgame.bgg_average_rating = data.average_rating
            boardgame.bgg_geek_rating = data.geek_rating
            _apply_taxonomy(boardgame, data)
            boardgame.save()
            result.updated += 1
            synced.append((boardgame, data))

            if record_history and any(
                (data.rank, data.average_rating, data.geek_rating, data.usersrated)
            ):
                models.RankHistory.objects.update_or_create(
                    boardgame=boardgame,
                    date=snapshot_date,
                    defaults={
                        "bgg_rank": data.rank,
                        "bgg_average_rating": data.average_rating,
                        "bgg_geek_rating": data.geek_rating,
                        "usersrated": data.usersrated,
                    },
                )

    # Image downloads run after the transaction commits so network I/O
    # never holds a DB transaction open.
    for boardgame, data in synced:
        _sync_image(boardgame, data, refresh=refresh_images)
    return result


def sync_all(options: SyncOptions) -> SyncResult:
    """Refresh every known boardgame, best-ranked first."""
    queryset = models.Boardgame.objects.order_by(
        F("bgg_rank").asc(nulls_last=True), "bgg_id"
    ).values_list("bgg_id", flat=True)
    if options.limit:
        queryset = queryset[: options.limit]

    ids = list(queryset)
    logger.info("Syncing %s boardgames in batches of %s", len(ids), options.batch_size)
    total = SyncResult()
    for start in range(0, len(ids), options.batch_size):
        batch = ids[start : start + options.batch_size]
        total += sync_batch(
            batch,
            record_history=options.record_history,
            refresh_images=options.refresh_images,
        )
        if start + options.batch_size < len(ids):
            time.sleep(options.delay_seconds)
    return total


def discover_new(
    *,
    stride: int = 1000,
    batch_size: int = DEFAULT_BATCH_SIZE,
    delay_seconds: float = DEFAULT_DELAY_SECONDS,
) -> SyncResult:
    """Sweep the id range above the highest known bgg_id for new games.

    BGG ids are assigned sequentially across item types, so the sweep also
    touches ids of non-boardgame items; those are simply not returned by the
    type-filtered thing request.
    """
    max_id = (
        models.Boardgame.objects.aggregate(Max("bgg_id"))["bgg_id__max"] or 0
    )
    ids = list(range(max_id + 1, max_id + stride + 1))
    logger.info("Discovery sweep: ids %s..%s", ids[0], ids[-1])
    total = SyncResult()
    for start in range(0, len(ids), batch_size):
        batch = ids[start : start + batch_size]
        total += sync_batch(batch, record_history=False)
        if start + batch_size < len(ids):
            time.sleep(delay_seconds)
    return total
