from .. import models
from .. import serializers
from .taxonomy import TaxonomyViewSet


class CategoryViewSet(TaxonomyViewSet):
    model = models.Category
    list_serializer_class = serializers.CategoryListSerializer
    detail_serializer_class = serializers.CategoryDetailSerializer
