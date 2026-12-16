from django.db.models import F, Q
from drf_spectacular.utils import extend_schema
from rest_framework.views import APIView
from rest_framework.response import Response

from .. import models, serializers
from ..graphs import embeddings, similarity

# Co-occurrence projections plus the derived ones (designer-style
# similarity, category x mechanic bipartite).
GRAPH_TYPES = ("mechanic", "category", "designer", "family")
PROJECTION_TYPES = (*GRAPH_TYPES, "designer_style", "category_mechanic")

# node id prefix ("mechanic-42") -> Boardgame M2M field
NODE_PREFIX_FIELDS = {
    "mechanic": "mechanics",
    "category": "categories",
    "designer": "designers",
    "family": "families",
}

MAX_COMMUNITY_GAMES = 25
MAX_COMMUNITY_ENTITIES = 50


class GraphListView(APIView):
    """Available stored graphs with their latest snapshot metadata."""

    @extend_schema(responses=serializers.GraphSummarySerializer(many=True))
    def get(self, request):
        latest = [
            models.ProjectedGraphData.objects.filter(graph_type=graph_type)
            .order_by("-created_at")
            .first()
            for graph_type in PROJECTION_TYPES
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

        if graph_type not in PROJECTION_TYPES:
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


class GraphEgoView(APIView):
    """The neighborhood of one entity inside a projected graph.

    Full designer/family graphs are too large to render; this returns only
    the subgraph within ``depth`` hops of one node, which is what a detail
    page actually shows.
    """

    @extend_schema(
        parameters=[
            {
                "name": "bgg_id",
                "in": "query",
                "required": True,
                "schema": {"type": "integer"},
                "description": "BGG id of the entity at the center",
            },
            {
                "name": "depth",
                "in": "query",
                "schema": {"type": "integer", "enum": [1, 2], "default": 1},
                "description": "How many hops to include around the center",
            },
        ],
        responses=serializers.EgoGraphSerializer,
    )
    def get(self, request, graph_type: str):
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

        raw_bgg_id = request.query_params.get("bgg_id", "")
        if not raw_bgg_id.isdigit():
            return Response({"detail": "bgg_id query parameter is required."}, 400)
        center = f"{graph_type}-{int(raw_bgg_id)}"

        try:
            depth = int(request.query_params.get("depth", "1"))
        except ValueError:
            depth = 1
        depth = min(max(depth, 1), 2)

        adjacency: dict[str, list[str]] = {}
        for edge in snapshot.edges:
            adjacency.setdefault(edge["source"], []).append(edge["target"])
            adjacency.setdefault(edge["target"], []).append(edge["source"])

        if center not in adjacency:
            return Response(
                {
                    "detail": (
                        f"'{center}' has no edges in the current {graph_type} "
                        "graph. It may have been pruned (isolates are dropped)."
                    )
                },
                status=404,
            )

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


def _latest_projection(graph_type: str) -> models.ProjectedGraphData | None:
    return (
        models.ProjectedGraphData.objects.filter(graph_type=graph_type)
        .order_by("-created_at")
        .first()
    )


class GraphCommunityView(APIView):
    """One community of a projected graph, with its entities and games.

    The community id is the one stored on nodes and in ``meta.communities``
    of the latest snapshot. Games are resolved live from the catalog: the
    best-ranked games that use at least one entity of the community.
    """

    @extend_schema(responses=serializers.CommunityDetailSerializer)
    def get(self, request, graph_type: str, community_id: int):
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

        summary = next(
            (
                community
                for community in snapshot.meta.get("communities", [])
                if community["id"] == community_id
            ),
            None,
        )
        members = [
            node
            for node in snapshot.nodes
            if node.get("community") == community_id
        ]
        if summary is None or not members:
            return Response(
                {"detail": f"Community {community_id} not found in '{graph_type}'."},
                status=404,
            )

        members.sort(
            key=lambda node: (
                -node.get("weighted_degree", 0),
                -node.get("game_count", 0),
            )
        )
        entities = members[:MAX_COMMUNITY_ENTITIES]

        games = []
        entity_ids_by_field: dict[str, list[int]] = {}
        for node in members:
            prefix = node["id"].split("-", 1)[0]
            field = NODE_PREFIX_FIELDS.get(prefix)
            if field:
                entity_ids_by_field.setdefault(field, []).append(node["bgg_id"])
        if entity_ids_by_field:
            query = models.Boardgame.objects.filter(
                Q(
                    *(
                        Q(**{f"{field}__bgg_id__in": ids})
                        for field, ids in entity_ids_by_field.items()
                    ),
                    _connector=Q.OR,
                )
            )
            games = list(
                query.distinct().order_by(F("bgg_rank").asc(nulls_last=True))[
                    :MAX_COMMUNITY_GAMES
                ]
            )

        return Response(
            serializers.CommunityDetailSerializer(
                {
                    "community": summary,
                    "entities": entities,
                    "games": [
                        {
                            "bgg_id": game.bgg_id,
                            "name": game.name,
                            "bgg_rank": game.bgg_rank,
                            "bgg_average_rating": game.bgg_average_rating,
                            "year_published": game.year_published,
                        }
                        for game in games
                    ],
                }
            ).data
        )


class GraphPathView(APIView):
    """Shortest path between two entities in a projected graph.

    For designers this is the collaboration distance ("six degrees of
    separation"); it works for every projection. Computed on the fly with
    BFS over the stored edges of the latest snapshot.
    """

    @extend_schema(
        parameters=[
            {
                "name": "from_bgg_id",
                "in": "query",
                "required": True,
                "schema": {"type": "integer"},
                "description": "BGG id of the start entity",
            },
            {
                "name": "to_bgg_id",
                "in": "query",
                "required": True,
                "schema": {"type": "integer"},
                "description": "BGG id of the goal entity",
            },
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

        raw_from = request.query_params.get("from_bgg_id", "")
        raw_to = request.query_params.get("to_bgg_id", "")
        if not raw_from.isdigit() or not raw_to.isdigit():
            return Response(
                {"detail": "from_bgg_id and to_bgg_id query parameters are required."},
                400,
            )
        source = f"{graph_type}-{int(raw_from)}" if graph_type in GRAPH_TYPES else None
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
        target = f"{graph_type}-{int(raw_to)}"

        adjacency: dict[str, list[str]] = {}
        for edge in snapshot.edges:
            adjacency.setdefault(edge["source"], []).append(edge["target"])
            adjacency.setdefault(edge["target"], []).append(edge["source"])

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

        # BFS with path reconstruction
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
            return Response(
                {
                    "detail": (
                        f"'{source}' and '{target}' are not connected in the "
                        "current graph."
                    )
                },
                status=404,
            )

        path_ids = []
        node = target
        while node is not None:
            path_ids.append(node)
            node = parents[node]
        path_ids.reverse()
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


class GraphSimilarityView(APIView):
    """The most similar entities to one node, inside a stored graph.

    On weighted projections similarity is cosine over lift vectors
    (entities that co-occur with the same partners at similar rates,
    relative to chance); on the heterogeneous game-attribute graph it is
    node2vec cosine similarity when the snapshot carries embeddings,
    falling back to IDF-weighted Jaccard over the mechanic/category sets
    of two games — a "if you like this game" lookup.
    """

    @extend_schema(
        parameters=[  # ty: ignore[invalid-argument-type]
            {
                "name": "bgg_id",
                "in": "query",
                "required": True,
                "schema": {"type": "integer"},
                "description": (
                    "BGG id of the entity to find matches for. On single-relation "
                    "graphs this is the node's own BGG id; on the heterogeneous "
                    "graph it is the game's."
                ),
            },
            {
                "name": "node_id",
                "in": "query",
                "schema": {"type": "string"},
                "description": (
                    "Direct node id (e.g. 'category-42') for multi-relation graphs "
                    "such as category_mechanic; overrides bgg_id."
                ),
            },
            {
                "name": "limit",
                "in": "query",
                "schema": {"type": "integer", "default": 20, "maximum": 50},
                "description": "How many matches to return",
            },
        ],
        responses=serializers.GraphSimilaritySerializer,
    )
    def get(self, request, graph_type: str):
        if graph_type not in PROJECTION_TYPES and graph_type != "heterogeneous":
            return Response(
                {"detail": f"Unknown graph type '{graph_type}'."}, status=404
            )

        if graph_type == "heterogeneous":
            snapshot = models.HeterogeneousGraphData.objects.order_by(  # ty: ignore[unresolved-attribute]
                "-created_at"
            ).first()
            if snapshot is None:
                return Response(
                    {"detail": "No heterogeneous graph built yet."}, status=404
                )
            vectors = (snapshot.embeddings or {}).get("vectors") or {}
            prefix = "game"
        else:
            snapshot = _latest_projection(graph_type)
            if snapshot is None:
                return Response(
                    {"detail": f"No '{graph_type}' graph built yet. Run build_graphs."},
                    status=404,
                )
            # lift when the snapshot has it: co-occurrence relative to
            # chance keeps ubiquitous entities from matching everything
            weight_key = (
                "lift" if snapshot.edges and "lift" in snapshot.edges[0] else "weight"  # ty: ignore[not-subscriptable]
            )
            prefix = graph_type if graph_type in GRAPH_TYPES else None

        raw_bgg_id = request.query_params.get("bgg_id", "")
        node_id = request.query_params.get("node_id", "")
        if node_id:
            center = node_id
        elif raw_bgg_id.isdigit() and prefix:
            center = f"{prefix}-{int(raw_bgg_id)}"
        else:
            return Response(
                {"detail": "bgg_id query parameter is required."}, 400
            )

        raw_limit = request.query_params.get("limit", "")
        try:
            limit = int(raw_limit) if raw_limit else similarity.DEFAULT_LIMIT
        except ValueError:
            limit = similarity.DEFAULT_LIMIT
        limit = min(max(limit, 1), similarity.MAX_LIMIT)

        nodes_by_id = {node["id"]: node for node in snapshot.nodes}  # ty: ignore[not-iterable]
        if center not in nodes_by_id:
            return Response(
                {
                    "detail": (
                        f"'{center}' is not in the current {graph_type} graph "
                        "(it may have been pruned)."
                    )
                },
                status=404,
            )

        if graph_type == "heterogeneous" and center in vectors:  # ty: ignore[possibly-undefined]
            # node2vec k-NN over games only (the space mixes games and
            # attributes); shared_neighbors is still reported (0 when the
            # games share no attribute directly but rank close anyway)
            games = {
                node["id"]
                for node in snapshot.nodes  # ty: ignore[not-iterable]
                if node.get("type") == "game"
            }
            results = embeddings.similar_nodes(
                vectors, center, limit=limit, restrict=games  # ty: ignore[possibly-undefined]
            )
            adjacency = similarity.adjacency_for_snapshot(snapshot)
            center_neighbors = set(adjacency.get(center, {}))
            for result in results:
                result["shared_neighbors"] = len(
                    center_neighbors & set(adjacency.get(result["node_id"], {}))
                )
            metric = "embedding"
        else:
            if graph_type == "heterogeneous":
                adjacency = similarity.adjacency_for_snapshot(snapshot)
                n_documents = sum(
                    1 for node in snapshot.nodes if node.get("type") == "game"  # ty: ignore[not-iterable]
                )
                metric = "idf_jaccard"
            else:
                adjacency = similarity.adjacency_for_snapshot(
                    snapshot, weight_key  # ty: ignore[possibly-undefined]
                )
                n_documents = None
                metric = "cosine"
            results = similarity.similar_nodes(
                adjacency,
                center,
                limit=limit,
                metric="jaccard" if graph_type == "heterogeneous" else "cosine",
                n_documents=n_documents,
            )
        return Response(
            serializers.GraphSimilaritySerializer(
                {
                    "graph_type": graph_type,
                    "source": nodes_by_id[center],
                    "results": [
                        {**nodes_by_id[result["node_id"]], **result}
                        for result in results
                    ],
                    "meta": {
                        "metric": metric,
                        "limit": limit,
                        "node_count": len(nodes_by_id),
                        "edge_count": len(snapshot.edges),  # ty: ignore[invalid-argument-type]
                        "snapshot_created_at": snapshot.created_at,
                    },
                }
            ).data
        )
