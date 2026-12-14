from django.db.models import Avg, Count, Q
from drf_spectacular.utils import extend_schema
from rest_framework.views import APIView
from rest_framework.response import Response

from .. import models, serializers

MAX_LIMIT = 50


def _taxonomy_stats(queryset, limit: int) -> list[dict]:
    annotated = (
        queryset.annotate(
            game_count=Count("boardgames"),
            avg_rating=Avg("boardgames__bgg_average_rating"),
        )
        .filter(game_count__gt=0)
        .order_by("-game_count")[:limit]
    )
    return [
        {
            "id": item.id,
            "bgg_id": item.bgg_id,
            "name": item.name,
            "game_count": item.game_count,
            "avg_rating": round(item.avg_rating, 3) if item.avg_rating else None,
        }
        for item in annotated
    ]


def _games_by_decade() -> list[dict]:
    rows = (
        models.Boardgame.objects.filter(year_published__isnull=False)
        .values("year_published")
        .annotate(game_count=Count("id"), avg_rating=Avg("bgg_average_rating"))
        .order_by("year_published")
    )
    decades: dict[int, dict] = {}
    for row in rows:
        decade = (row["year_published"] // 10) * 10
        bucket = decades.setdefault(decade, {"count": 0, "rating_sum": 0.0, "rated": 0})
        bucket["count"] += row["game_count"]
        if row["avg_rating"] is not None:
            bucket["rating_sum"] += row["avg_rating"] * row["game_count"]
            bucket["rated"] += row["game_count"]
    return [
        {
            "decade": decade,
            "game_count": bucket["count"],
            "avg_rating": (
                round(bucket["rating_sum"] / bucket["rated"], 3)
                if bucket["rated"]
                else None
            ),
        }
        for decade, bucket in sorted(decades.items())
    ]


class StatsView(APIView):
    """Aggregates over the whole catalog: totals, top taxonomies, per-decade."""

    @extend_schema(parameters=[], responses=serializers.StatsResponseSerializer)
    def get(self, request):
        def _limit(name: str) -> int:
            try:
                return max(1, min(int(request.query_params.get(name, 10)), MAX_LIMIT))
            except ValueError:
                return 10

        ranked = models.Boardgame.objects.filter(bgg_rank__isnull=False)
        rated = models.Boardgame.objects.filter(bgg_average_rating__isnull=False)
        ranked_with_rating = ranked.filter(Q(bgg_average_rating__isnull=False))

        return Response(
            {
                "totals": {
                    "boardgames": models.Boardgame.objects.count(),
                    "ranked_boardgames": ranked.count(),
                    "rated_boardgames": rated.count(),
                    "categories": models.Category.objects.count(),
                    "mechanics": models.Mechanic.objects.count(),
                    "designers": models.Designer.objects.count(),
                    "families": models.Family.objects.count(),
                },
                "rankings": {
                    "avg_ranked_rating": (
                        round(
                            ranked_with_rating.aggregate(v=Avg("bgg_average_rating"))[
                                "v"
                            ],
                            3,
                        )
                        if ranked_with_rating.exists()
                        else None
                    ),
                    "median_year": _median_year(ranked),
                },
                "top_categories": _taxonomy_stats(
                    models.Category.objects, _limit("categories")
                ),
                "top_mechanics": _taxonomy_stats(
                    models.Mechanic.objects, _limit("mechanics")
                ),
                "top_designers": _taxonomy_stats(
                    models.Designer.objects, _limit("designers")
                ),
                "top_families": _taxonomy_stats(
                    models.Family.objects, _limit("families")
                ),
                "games_by_decade": _games_by_decade(),
            }
        )


def _median_year(queryset) -> int | None:
    count = queryset.filter(year_published__isnull=False).count()
    if count == 0:
        return None
    years = (
        queryset.filter(year_published__isnull=False)
        .order_by("year_published")
        .values_list("year_published", flat=True)
    )
    middle = count // 2
    if count % 2:
        return years[middle]
    return round((years[middle - 1] + years[middle]) / 2)
