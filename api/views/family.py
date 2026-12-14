from .. import models
from .. import serializers
from .taxonomy import TaxonomyViewSet


class FamilyViewSet(TaxonomyViewSet):
    model = models.Family
    list_serializer_class = serializers.FamilyListSerializer
    detail_serializer_class = serializers.FamilyDetailSerializer
