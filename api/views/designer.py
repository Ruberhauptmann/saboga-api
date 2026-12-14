from .. import models
from .. import serializers
from .taxonomy import TaxonomyViewSet


class DesignerViewSet(TaxonomyViewSet):
    model = models.Designer
    list_serializer_class = serializers.DesignerListSerializer
    detail_serializer_class = serializers.DesignerDetailSerializer
