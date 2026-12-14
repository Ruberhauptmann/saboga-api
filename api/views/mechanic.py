from .. import models
from .. import serializers
from .taxonomy import TaxonomyViewSet


class MechanicViewSet(TaxonomyViewSet):
    model = models.Mechanic
    list_serializer_class = serializers.MechanicListSerializer
    detail_serializer_class = serializers.MechanicDetailSerializer
