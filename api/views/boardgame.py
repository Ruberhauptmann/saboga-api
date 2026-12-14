from django.db.models import QuerySet
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .. import models
from .. import serializers
from .filters import apply_boardgame_filters, apply_ordering


class BoardgameViewSet(viewsets.ReadOnlyModelViewSet):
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
