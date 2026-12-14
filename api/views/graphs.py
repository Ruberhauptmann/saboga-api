from drf_spectacular.utils import extend_schema
from rest_framework.views import APIView
from rest_framework.response import Response

from .. import models, serializers

GRAPH_TYPES = ("mechanic", "category", "designer", "family")


class GraphListView(APIView):
    """Available stored graphs with their latest snapshot metadata."""

    @extend_schema(responses=serializers.GraphSummarySerializer(many=True))
    def get(self, request):
        latest = [
            models.ProjectedGraphData.objects.filter(graph_type=graph_type)
            .order_by("-created_at")
            .first()
            for graph_type in GRAPH_TYPES
        ]
        present = [snapshot for snapshot in latest if snapshot is not None]
        serializer = serializers.GraphSummarySerializer(present, many=True)
        return Response(serializer.data)


class GraphDetailView(APIView):
    """Latest snapshot of one co-occurrence graph.

    Nodes carry their community id, degree and bridge flag; ``meta``
    contains the detected communities, hubs, modularity and density.
    """

    @extend_schema(
        parameters=[
            {
                "name": "with_edges",
                "in": "query",
                "schema": {"type": "string", "enum": ["true", "false"]},
                "description": "Set false to omit the edge list (smaller response)",
            }
        ],
        responses=serializers.GraphDetailSerializer,
    )
    def get(self, request, graph_type: str):
        if graph_type == "heterogeneous":
            snapshot = models.HeterogeneousGraphData.objects.order_by(
                "-created_at"
            ).first()
            if snapshot is None:
                return Response(
                    {"detail": "No heterogeneous graph built yet."}, status=404
                )
            return Response(serializers.HeterogeneousGraphSerializer(snapshot).data)

        if graph_type not in GRAPH_TYPES:
            return Response(
                {"detail": f"Unknown graph type '{graph_type}'."}, status=404
            )

        snapshot = (
            models.ProjectedGraphData.objects.filter(graph_type=graph_type)
            .order_by("-created_at")
            .first()
        )
        if snapshot is None:
            return Response(
                {"detail": f"No '{graph_type}' graph built yet. Run build_graphs."},
                status=404,
            )

        data = serializers.GraphDetailSerializer(snapshot).data
        if request.query_params.get("with_edges", "true").lower() == "false":
            data["edges"] = []
        return Response(data)
