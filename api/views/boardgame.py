from rest_framework import viewsets
from rest_framework.response import Response

from .. import models
from .. import serializers


class BoardgameViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = models.Boardgame.objects.all().order_by("-bgg_rank")
    lookup_field = "bgg_id"

    def get_serializer_class(self):
        if self.action == "retrieve":
            return serializers.BoardgameDetailSerializer
        return serializers.BoardgameListSerializer

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()

        serializer = self.get_serializer(instance)
        data = serializer.data

        return Response(data)
