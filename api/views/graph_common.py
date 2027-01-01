"""Shared constants and helpers for the graph endpoint views."""

from .. import models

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


def _latest_projection(graph_type: str) -> models.ProjectedGraphData | None:
    return (
        models.ProjectedGraphData.objects.filter(graph_type=graph_type)
        .order_by("-created_at")
        .first()
    )


def _latest_heterogeneous() -> models.HeterogeneousGraphData | None:
    return models.HeterogeneousGraphData.objects.order_by("-created_at").first()


def _adjacency(snapshot: models.ProjectedGraphData) -> dict[str, list[str]]:
    """Undirected neighbor lists from a snapshot's stored edges."""
    adjacency: dict[str, list[str]] = {}
    for edge in snapshot.edges:  # ty: ignore[not-iterable]
        adjacency.setdefault(edge["source"], []).append(edge["target"])
        adjacency.setdefault(edge["target"], []).append(edge["source"])
    return adjacency
