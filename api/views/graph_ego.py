from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.views import APIView
from rest_framework.response import Response

from .. import models, serializers
from .graph_common import GRAPH_TYPES, _latest_projection, _neighbor_lists


def _ego_subgraph(
    snapshot: models.ProjectedGraphData, center: str, depth: int
) -> tuple[list[dict], list[dict]] | None:
    """Nodes and edges within ``depth`` hops of ``center``; None if absent."""
    adjacency = _neighbor_lists(snapshot)
    if center not in adjacency:
        return None

    frontier = {center}
    node_ids = {center}
    for _ in range(depth):
        frontier = {
            neighbor
            for node_id in frontier
            for neighbor in adjacency.get(node_id, [])
            if neighbor not in node_ids
        }
        node_ids |= frontier

    nodes = [node for node in snapshot.nodes if node["id"] in node_ids]
    edges = [
        edge
        for edge in snapshot.edges
        if edge["source"] in node_ids and edge["target"] in node_ids
    ]
    return nodes, edges


class GraphEgoView(APIView):
    """The neighborhood of one entity inside a projected graph.

    Full designer/family graphs are too large to render; this returns only
    the subgraph within ``depth`` hops of one node, which is what a detail
    page actually shows.
    """

    @extend_schema(
        parameters=[
            OpenApiParameter(
                name="bgg_id",
                type=int,
                location=OpenApiParameter.QUERY,
                required=True,
                description="BGG id of the entity at the center",
            ),
            OpenApiParameter(
                name="depth",
                type=int,
                location=OpenApiParameter.QUERY,
                enum=[1, 2],
                default=1,
                description="How many hops to include around the center",
            ),
        ],
        responses=serializers.EgoGraphSerializer,
    )
    def get(self, request, graph_type: str):
        if graph_type not in GRAPH_TYPES:
            return Response(
                {"detail": f"Unknown graph type '{graph_type}'."}, status=404
            )

        snapshot = _latest_projection(graph_type)
        if snapshot is None:
            return Response(
                {"detail": f"No '{graph_type}' graph built yet. Run build_graphs."},
                status=404,
            )

        raw_bgg_id = request.query_params.get("bgg_id", "")
        if not raw_bgg_id.isdigit():
            return Response({"detail": "bgg_id query parameter is required."}, 400)
        center = f"{graph_type}-{int(raw_bgg_id)}"

        try:
            depth = int(request.query_params.get("depth", "1"))
        except ValueError:
            depth = 1
        depth = min(max(depth, 1), 2)

        subgraph = _ego_subgraph(snapshot, center, depth)
        if subgraph is None:
            return Response(
                {
                    "detail": (
                        f"'{center}' has no edges in the current {graph_type} "
                        "graph. It may have been pruned (isolates are dropped)."
                    )
                },
                status=404,
            )
        nodes, edges = subgraph

        return Response(
            serializers.EgoGraphSerializer(
                {
                    "center": center,
                    "nodes": nodes,
                    "edges": edges,
                    "meta": {
                        "depth": depth,
                        "node_count": len(nodes),
                        "edge_count": len(edges),
                        "snapshot_created_at": snapshot.created_at,
                        **snapshot.meta,
                    },
                }
            ).data
        )
