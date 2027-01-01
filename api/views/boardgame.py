from datetime import date, timedelta

from django.db.models import (
    ExpressionWrapper,
    F,
    IntegerField,
    Max,
    OuterRef,
    QuerySet,
    Subquery,
)
from drf_spectacular.utils import OpenApiExample, OpenApiParameter, extend_schema
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from .. import models
from .. import serializers
from .filters import apply_boardgame_filters, apply_ordering

MAX_MOVERS = 25
MAX_TREND_POINTS = 30
DEFAULT_WINDOW_DAYS = 7
MAX_WINDOW_DAYS = 365


class BoardgameViewSet(viewsets.ReadOnlyModelViewSet):
    request: Request
    lookup_field = "bgg_id"

    def get_queryset(self) -> QuerySet:
        queryset = models.Boardgame.objects.all()
        queryset = apply_boardgame_filters(queryset, self.request.query_params)
        queryset = queryset.prefetch_related(
            "categories", "designers", "families", "mechanics"
        )
        queryset = apply_ordering(queryset, self.request.query_params)
        if not self.request.query_params.get("ordering"):
            queryset = queryset.order_by("bgg_rank")
        return queryset

    def get_serializer_class(self):
        if self.action == "retrieve":
            return serializers.BoardgameDetailSerializer
        return serializers.BoardgameListSerializer

    @action(detail=False, methods=["get"])
    def top(self, request):
        """Highest-ranked games, optionally narrowed by the same filters."""
        limit = min(int(request.query_params.get("limit", 10) or 10), 100)
        queryset = self.get_queryset()[:limit]
        serializer = serializers.BoardgameListSerializer(
            queryset, many=True, context={"request": request}
        )
        return Response(serializer.data)

    @extend_schema(
        description=(
            "One random boardgame from the filtered queryset. Accepts the same "
            "query parameters as the list endpoint (players, rating_gte, "
            "categories, ...); 404 when no game matches."
        ),
        responses=serializers.BoardgameListSerializer,
    )
    @action(detail=False, methods=["get"])
    def random(self, request):
        """A random game from the filtered set, e.g. for picking a game night."""
        game = self.get_queryset().order_by("?").first()
        if game is None:
            return Response(
                {"detail": "No boardgame matches the given filters."}, status=404
            )
        serializer = serializers.BoardgameListSerializer(
            game, context={"request": request}
        )
        return Response(serializer.data)

    @extend_schema(
        parameters=[
            OpenApiParameter(
                name="limit",
                type=int,
                location=OpenApiParameter.QUERY,
                description="Return only the most recent N snapshots",
            )
        ],
        responses=serializers.RankSnapshotSerializer(many=True),
    )
    @action(detail=True, methods=["get"])
    def history(self, request, bgg_id=None):
        """The rank/rating time series of one game, oldest first."""
        game = self.get_object()
        snapshots = game.rank_history.order_by("-date")
        raw_limit = request.query_params.get("limit")
        if raw_limit and raw_limit.isdigit():
            snapshots = snapshots[: int(raw_limit)]
        snapshots = list(reversed(snapshots))
        return Response(serializers.RankSnapshotSerializer(snapshots, many=True).data)

    @extend_schema(
        parameters=[
            OpenApiParameter(
                name="window",
                type=str,
                location=OpenApiParameter.QUERY,
                description=(
                    "How many days back to look for the baseline snapshot (default: 7)"
                ),
                examples=[
                    OpenApiExample("7", value="7"),
                    OpenApiExample("7d", value="7d"),
                    OpenApiExample("30d", value="30d"),
                ],
            )
        ],
        responses=serializers.MoversResponseSerializer,
    )
    @action(detail=False, methods=["get"])
    def movers(self, request):
        """Biggest rank gainers and losers between two snapshot dates.

        Compares each game's latest snapshot against the newest snapshot
        that is at least ``window`` days older. Games must have a rank on
        both dates to be considered.
        """
        window_days = _parse_window(request.query_params.get("window"))
        latest_date = models.RankHistory.objects.aggregate(Max("date"))["date__max"]
        response_data = {
            "window_days": window_days,
            "latest_date": latest_date,
            "baseline_date": None,
            "gainers": [],
            "losers": [],
        }
        if latest_date is None:
            return Response(response_data)

        baseline_date = models.RankHistory.objects.filter(
            date__lte=latest_date - timedelta(days=window_days)
        ).aggregate(Max("date"))["date__max"]
        response_data["baseline_date"] = baseline_date
        if baseline_date is None:
            return Response(response_data)

        games = _games_with_rank_changes(latest_date, baseline_date)
        context = {"request": request}
        response_data["gainers"] = serializers.MoverSerializer(
            games.order_by("-rank_change", "current_rank")[:MAX_MOVERS],
            many=True,
            context=context,
        ).data
        response_data["losers"] = serializers.MoverSerializer(
            games.order_by("rank_change", "current_rank")[:MAX_MOVERS],
            many=True,
            context=context,
        ).data
        return Response(response_data)


def _parse_window(raw: str | None) -> int:
    if raw:
        days = raw.removesuffix("d")
        if days.isdigit():
            return min(max(int(days), 1), MAX_WINDOW_DAYS)
    return DEFAULT_WINDOW_DAYS


def _games_with_rank_changes(latest_date: date, baseline_date: date) -> QuerySet:
    def snapshot(field: str, for_date: date) -> Subquery:
        return Subquery(
            models.RankHistory.objects.filter(
                boardgame=OuterRef("pk"),
                date__lte=for_date,
            )
            .order_by("-date")
            .values(field)[:1]
        )

    return (
        models.Boardgame.objects.annotate(
            current_rank=snapshot("bgg_rank", latest_date),
            previous_rank=snapshot("bgg_rank", baseline_date),
            current_rating=snapshot("bgg_average_rating", latest_date),
            previous_rating=snapshot("bgg_average_rating", baseline_date),
        )
        .filter(current_rank__isnull=False, previous_rank__isnull=False)
        .annotate(
            rank_change=ExpressionWrapper(
                F("previous_rank") - F("current_rank"),
                output_field=IntegerField(),
            )
        )
    )
