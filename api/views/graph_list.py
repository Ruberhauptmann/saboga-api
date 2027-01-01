from drf_spectacular.utils import extend_schema
from rest_framework.views import APIView
from rest_framework.response import Response

from .. import serializers
from .graph_common import PROJECTION_TYPES, _latest_projection


class GraphListView(APIView):
    """Available stored graphs with their latest snapshot metadata."""

    @extend_schema(responses=serializers.GraphSummarySerializer(many=True))
    def get(self, request):
        latest = [_latest_projection(graph_type) for graph_type in PROJECTION_TYPES]
        present = [snapshot for snapshot in latest if snapshot is not None]
        serializer = serializers.GraphSummarySerializer(present, many=True)
        return Response(serializer.data)
