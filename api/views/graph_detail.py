from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.views import APIView
from rest_framework.response import Response

from .. import serializers
from .graph_common import PROJECTION_TYPES, _latest_heterogeneous, _latest_projection


class GraphDetailView(APIView):
    """Latest snapshot of one co-occurrence graph.

    Nodes carry their community id, degree and bridge flag; ``meta``
    contains the detected communities, hubs, modularity and density.
    """

    @extend_schema(
        parameters=[
            OpenApiParameter(
                name="with_edges",
                type=str,
                location=OpenApiParameter.QUERY,
                enum=["true", "false"],
                description="Set false to omit the edge list (smaller response)",
            )
        ],
        responses=serializers.GraphDetailSerializer,
    )
    def get(self, request, graph_type: str):
        if graph_type == "heterogeneous":
            snapshot = _latest_heterogeneous()
            if snapshot is None:
                return Response(
                    {"detail": "No heterogeneous graph built yet."}, status=404
                )
            return Response(serializers.HeterogeneousGraphSerializer(snapshot).data)

        if graph_type not in PROJECTION_TYPES:
            return Response(
                {"detail": f"Unknown graph type '{graph_type}'."}, status=404
            )

        snapshot = _latest_projection(graph_type)
        if snapshot is None:
            return Response(
                {"detail": f"No '{graph_type}' graph built yet. Run build_graphs."},
                status=404,
            )

        data = serializers.GraphDetailSerializer(snapshot).data
        if request.query_params.get("with_edges", "true").lower() == "false":
            data["edges"] = []
        return Response(data)
