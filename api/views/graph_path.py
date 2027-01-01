from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.views import APIView
from rest_framework.response import Response

from .. import serializers
from .graph_common import (
    GRAPH_TYPES,
    PROJECTION_TYPES,
    _latest_projection,
    _neighbor_lists,
)


def _bfs_path(
    adjacency: dict[str, list[str]], source: str, target: str
) -> list[str] | None:
    """Shortest node-id path from ``source`` to ``target``, None if unreachable."""
    parents: dict[str, str | None] = {source: None}
    queue = [source]
    while queue:
        current = queue.pop(0)
        if current == target:
            break
        for neighbor in adjacency[current]:
            if neighbor not in parents:
                parents[neighbor] = current
                queue.append(neighbor)

    if target not in parents:
        return None

    path_ids = []
    node = target
    while node is not None:
        path_ids.append(node)
        node = parents[node]
    path_ids.reverse()
    return path_ids


def _parse_endpoints(request, graph_type: str) -> tuple[str, str] | Response:
    """(source, target) node ids from the query params, or a 400 Response."""
    raw_from = request.query_params.get("from_bgg_id", "")
    raw_to = request.query_params.get("to_bgg_id", "")
    if not raw_from.isdigit() or not raw_to.isdigit():
        return Response(
            {"detail": "from_bgg_id and to_bgg_id query parameters are required."},
            400,
        )
    if graph_type not in GRAPH_TYPES:
        return Response(
            {
                "detail": (
                    f"Path lookup needs single-relation node ids; '{graph_type}' "
                    "nodes span several relations."
                )
            },
            400,
        )
    return f"{graph_type}-{int(raw_from)}", f"{graph_type}-{int(raw_to)}"


class GraphPathView(APIView):
    """Shortest path between two entities in a projected graph.

    For designers this is the collaboration distance ("six degrees of
    separation"); it works for every projection. Computed on the fly with
    BFS over the stored edges of the latest snapshot.
    """

    @extend_schema(
        parameters=[
            OpenApiParameter(
                name="from_bgg_id",
                type=int,
                location=OpenApiParameter.QUERY,
                required=True,
                description="BGG id of the start entity",
            ),
            OpenApiParameter(
                name="to_bgg_id",
                type=int,
                location=OpenApiParameter.QUERY,
                required=True,
                description="BGG id of the goal entity",
            ),
        ],
        responses=serializers.GraphPathSerializer,
    )
    def get(self, request, graph_type: str):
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

        endpoints = _parse_endpoints(request, graph_type)
        if isinstance(endpoints, Response):
            return endpoints
        source, target = endpoints

        adjacency = _neighbor_lists(snapshot)

        if source not in adjacency or target not in adjacency:
            return Response(
                {
                    "detail": (
                        "One of the entities is not in the current graph "
                        "(it may have been pruned)."
                    )
                },
                status=404,
            )

        path_ids = _bfs_path(adjacency, source, target)
        if path_ids is None:
            return Response(
                {
                    "detail": (
                        f"'{source}' and '{target}' are not connected in the "
                        "current graph."
                    )
                },
                status=404,
            )

        by_id = {n["id"]: n for n in snapshot.nodes}

        return Response(
            serializers.GraphPathSerializer(
                {
                    "graph_type": graph_type,
                    "source": source,
                    "target": target,
                    "distance": len(path_ids) - 1,
                    "path": [by_id[node_id] for node_id in path_ids],
                }
            ).data
        )
