"""Node-to-node similarity over stored graph snapshots.

Two metrics, matched to the two kinds of stored graphs:

- Weighted projections (mechanic/category/designer/family co-occurrence,
  designer-style, category x mechanic): cosine similarity over the edge
  weight vectors. Two entities are similar when they co-occur with the
  same partners at similar strengths — this generalizes "shared
  neighbors" to a full profile.
- The bipartite game-attribute graph (unweighted): Jaccard similarity
  over neighbor sets. Two games are similar when their mechanics and
  categories overlap, which is exactly a "if you like this game"
  recommendation.

Both run on the stored snapshot's node/edge lists, so no database access
and no rebuild: results are consistent with what the API serves.
"""

DEFAULT_LIMIT = 20
MAX_LIMIT = 50


def _adjacency(
    edges: list[dict],
) -> dict[str, dict[str, float]]:
    """Neighbor -> weight maps per node, from stored edge dicts."""
    adjacency: dict[str, dict[str, float]] = {}
    for edge in edges:
        source, target = edge["source"], edge["target"]
        weight = edge.get("weight", 1)
        adjacency.setdefault(source, {})[target] = weight
        adjacency.setdefault(target, {})[source] = weight
    return adjacency


def _cosine_scores(
    adjacency: dict[str, dict[str, float]], node_id: str
) -> dict[str, float]:
    """Cosine similarity between one node and every node sharing a neighbor."""
    vector = adjacency[node_id]
    norm = sum(weight * weight for weight in vector.values()) ** 0.5
    scores: dict[str, float] = {}
    for neighbor, weight in vector.items():
        for candidate, candidate_weight in adjacency.get(neighbor, {}).items():
            if candidate == node_id:
                continue
            scores[candidate] = scores.get(candidate, 0.0) + weight * candidate_weight
    return {
        candidate: score / (norm * candidate_norm)
        for candidate, score in scores.items()
        if (candidate_norm := sum(
            w * w for w in adjacency.get(candidate, {}).values()
        ) ** 0.5)
    }


def _jaccard_scores(
    adjacency: dict[str, dict[str, float]], node_id: str
) -> dict[str, float]:
    """Jaccard similarity between one node and every node sharing a neighbor."""
    neighbors = set(adjacency[node_id])
    scores: dict[str, float] = {}
    for neighbor in neighbors:
        for candidate in adjacency.get(neighbor, {}):
            if candidate == node_id:
                continue
            candidate_neighbors = set(adjacency.get(candidate, {}))
            union = len(neighbors | candidate_neighbors)
            if union:
                scores[candidate] = len(neighbors & candidate_neighbors) / union
    return scores


def similar_nodes(
    edges: list[dict],
    node_id: str,
    *,
    limit: int = DEFAULT_LIMIT,
    metric: str = "cosine",
) -> list[dict]:
    """Ranked most-similar nodes to ``node_id`` from stored edges.

    Returns a list of ``{"node_id": ..., "similarity": ...}`` dicts,
    best first, excluding ``node_id`` itself. Nodes with no similarity
    (no shared neighbors) are absent.
    """
    adjacency = _adjacency(edges)
    if node_id not in adjacency:
        return []
    scorer = _jaccard_scores if metric == "jaccard" else _cosine_scores
    scores = scorer(adjacency, node_id)
    source_neighbors = set(adjacency[node_id])
    ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]
    return [
        {
            "node_id": candidate,
            "similarity": round(score, 4),
            "shared_neighbors": len(
                source_neighbors & set(adjacency.get(candidate, {}))
            ),
        }
        for candidate, score in ranked
    ]
