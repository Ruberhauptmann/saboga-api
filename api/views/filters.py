"""Shared queryset filtering helpers for the read-side API."""

from django.db.models import Count, QuerySet

ORDERING_FIELDS = {
    "bgg_rank",
    "name",
    "year_published",
    "bgg_geek_rating",
    "bgg_average_rating",
    "playingtime",
    "boardgame_count",
}


def _split_ids(value: str) -> list[int]:
    ids = []
    for part in value.split(","):
        part = part.strip()
        if not part:
            continue
        try:
            ids.append(int(part))
        except ValueError:
            continue
    return ids


def apply_boardgame_filters(queryset: QuerySet, params) -> QuerySet:
    """Filter a Boardgame queryset by the query parameters of the request."""
    for relation in ("categories", "mechanics", "designers", "families"):
        ids = _split_ids(params.get(relation, ""))
        for bgg_id in ids:
            queryset = queryset.filter(**{f"{relation}__bgg_id": bgg_id})

    name = params.get("name")
    if name:
        queryset = queryset.filter(name__icontains=name)

    year = params.get("year_published")
    if year and year.lstrip("-").isdigit():
        queryset = queryset.filter(year_published=int(year))
    for param, lookup in (("year_gte", "gte"), ("year_lte", "lte")):
        value = params.get(param)
        if value and value.lstrip("-").isdigit():
            queryset = queryset.filter(**{f"year_published__{lookup}": int(value)})

    for param, lookup in (("rank_gte", "gte"), ("rank_lte", "lte")):
        value = params.get(param)
        if value and value.isdigit():
            queryset = queryset.filter(**{f"bgg_rank__{lookup}": int(value)})

    for param, lookup in (("rating_gte", "gte"), ("rating_lte", "lte")):
        value = params.get(param)
        if value:
            try:
                queryset = queryset.filter(
                    **{f"bgg_average_rating__{lookup}": float(value)}
                )
            except ValueError:
                continue

    players = params.get("players")
    if players and players.isdigit():
        players = int(players)
        queryset = queryset.filter(minplayers__lte=players, maxplayers__gte=players)

    playtime = params.get("playtime_lte")
    if playtime and playtime.isdigit():
        queryset = queryset.filter(playingtime__lte=int(playtime))

    return queryset.distinct()


def apply_entity_filters(queryset: QuerySet, params) -> QuerySet:
    """Filter/annotate a Category/Designer/Family/Mechanic queryset."""
    queryset = queryset.annotate(boardgame_count=Count("boardgames"))

    name = params.get("name")
    if name:
        queryset = queryset.filter(name__icontains=name)

    if params.get("has_boardgames", "").lower() in {"1", "true", "yes"}:
        queryset = queryset.filter(boardgame_count__gt=0)

    return queryset


def apply_ordering(queryset: QuerySet, params) -> QuerySet:
    """Apply a whitelisted `ordering` query parameter (supports `-` prefix)."""
    ordering = params.get("ordering", "")
    if not ordering:
        return queryset
    field = ordering.removeprefix("-")
    if field not in ORDERING_FIELDS:
        return queryset
    return queryset.order_by(ordering)
