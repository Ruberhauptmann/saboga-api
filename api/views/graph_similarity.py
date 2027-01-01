from drf_spectacular.utils import extend_schema
from rest_framework.views import APIView
from rest_framework.response import Response

from .. import models, serializers
from ..graphs import embeddings, similarity
from .graph_common import (
    GRAPH_TYPES,
    PROJECTION_TYPES,
    _latest_heterogeneous,
    _latest_projection,
)


def _load_snapshot(graph_type: str) -> tuple | None:
    """Latest snapshot plus similarity inputs (vectors, prefix, weight key).

    Returns None when no snapshot is built yet. ``weight_key`` selects the
    edge attribute for projections: lift when the snapshot has it —
    co-occurrence relative to chance keeps ubiquitous entities from
    matching everything — otherwise raw weight.
    """
    if graph_type == "heterogeneous":
        snapshot = _latest_heterogeneous()
        if snapshot is None:
            return None
        vectors = (snapshot.embeddings or {}).get("vectors") or {}  # ty: ignore[unresolved-attribute]
        return snapshot, vectors, "game", "weight"

    snapshot = _latest_projection(graph_type)
    if snapshot is None:
        return None
    weight_key = "lift" if snapshot.edges and "lift" in snapshot.edges[0] else "weight"  # ty: ignore[not-subscriptable]
    prefix = graph_type if graph_type in GRAPH_TYPES else None
    return snapshot, {}, prefix, weight_key


def _resolve_center(request, prefix: str | None) -> str | None:
    """Center node id from the node_id/bgg_id query params, None when missing."""
    node_id = request.query_params.get("node_id", "")
    if node_id:
        return node_id
    raw_bgg_id = request.query_params.get("bgg_id", "")
    if raw_bgg_id.isdigit() and prefix:
        return f"{prefix}-{int(raw_bgg_id)}"
    return None


def _parse_limit(request) -> int:
    raw_limit = request.query_params.get("limit", "")
    try:
        limit = int(raw_limit) if raw_limit else similarity.DEFAULT_LIMIT
    except ValueError:
        limit = similarity.DEFAULT_LIMIT
    return min(max(limit, 1), similarity.MAX_LIMIT)


def _similar_heterogeneous(
    snapshot: models.HeterogeneousGraphData,
    center: str,
    limit: int,
    vectors: dict,
) -> tuple[list[dict], str]:
    """Embedding k-NN when vectors exist, else IDF-weighted Jaccard."""
    if center in vectors:
        # node2vec k-NN over games only (the space mixes games and
        # attributes); shared_neighbors is still reported (0 when the
        # games share no attribute directly but rank close anyway)
        games = {node["id"] for node in snapshot.nodes if node.get("type") == "game"}  # ty: ignore[not-iterable]
        results = embeddings.similar_nodes(vectors, center, limit=limit, restrict=games)
        adjacency = similarity.adjacency_for_snapshot(snapshot)
        center_neighbors = set(adjacency.get(center, {}))
        for result in results:
            result["shared_neighbors"] = len(
                center_neighbors & set(adjacency.get(result["node_id"], {}))
            )
        return results, "embedding"

    adjacency = similarity.adjacency_for_snapshot(snapshot)
    n_documents = sum(1 for node in snapshot.nodes if node.get("type") == "game")  # ty: ignore[not-iterable]
    results = similarity.similar_nodes(
        adjacency,
        center,
        similarity.SimilarityOptions(
            limit=limit, metric="jaccard", n_documents=n_documents
        ),
    )
    return results, "idf_jaccard"


def _similar_projection(
    snapshot: models.ProjectedGraphData, center: str, limit: int, weight_key: str
) -> tuple[list[dict], str]:
    """Cosine similarity over lift (or weight) vectors."""
    adjacency = similarity.adjacency_for_snapshot(snapshot, weight_key)
    results = similarity.similar_nodes(
        adjacency, center, similarity.SimilarityOptions(limit=limit, metric="cosine")
    )
    return results, "cosine"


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

        loaded = _load_snapshot(graph_type)
        if loaded is None:
            if graph_type == "heterogeneous":
                return Response(
                    {"detail": "No heterogeneous graph built yet."}, status=404
                )
            return Response(
                {"detail": f"No '{graph_type}' graph built yet. Run build_graphs."},
                status=404,
            )
        snapshot, vectors, prefix, weight_key = loaded

        center = _resolve_center(request, prefix)
        if center is None:
            return Response({"detail": "bgg_id query parameter is required."}, 400)
        limit = _parse_limit(request)

        nodes_by_id = {node["id"]: node for node in snapshot.nodes}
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

        if isinstance(snapshot, models.HeterogeneousGraphData):
            results, metric = _similar_heterogeneous(snapshot, center, limit, vectors)
        else:
            results, metric = _similar_projection(snapshot, center, limit, weight_key)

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
                        "edge_count": len(snapshot.edges),
                        "snapshot_created_at": snapshot.created_at,
                    },
                }
            ).data
        )
