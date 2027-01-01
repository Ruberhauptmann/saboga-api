from django.db.models import Count, Model, QuerySet
from rest_framework import viewsets
from rest_framework.request import Request

from .. import serializers
from .filters import apply_entity_filters, apply_ordering


class TaxonomyViewSet(viewsets.ReadOnlyModelViewSet):
    """Shared list/retrieve behaviour for Category, Designer, Family, Mechanic."""

    request: Request
    lookup_field = "bgg_id"
    model: type[Model]
    list_serializer_class: type = serializers.CategoryListSerializer
    detail_serializer_class: type = serializers.CategoryDetailSerializer

    def get_queryset(self) -> QuerySet[Model]:
        assert self.model is not None
        queryset = self.model.objects.all()
        if self.action == "retrieve":
            return (
                queryset.annotate(boardgame_count=Count("boardgames"))
                .prefetch_related("boardgames")
                .order_by("name")
            )
        queryset = apply_entity_filters(queryset, self.request.query_params)
        queryset = apply_ordering(queryset, self.request.query_params)
        return queryset.order_by("name")

    def get_serializer_class(self):
        if self.action == "retrieve":
            return self.detail_serializer_class
        return self.list_serializer_class
