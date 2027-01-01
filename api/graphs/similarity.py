"""Node-to-node similarity over stored graph snapshots.

Two metrics, matched to the two kinds of stored graphs:

- Weighted projections (mechanic/category/designer/family co-occurrence,
  designer-style, category x mechanic): cosine similarity over the
  ``lift`` edge vectors when the snapshot has them, falling back to raw
  ``weight``. Lift — co-occurrence relative to chance — keeps ubiquitous
  entities ("Dice Rolling") from scoring as similar to everything; raw
  weight would rank every big hub against every other hub.
- The bipartite game-attribute graph (unweighted): IDF-weighted Jaccard
  over neighbor sets. Each shared attribute counts by
  ``log(games / attribute frequency)`` so a distinctive mechanic
  ("Legacy Campaign") weighs more than a generic one ("Dice Rolling").

Both run on the stored snapshot's node/edge lists, so no database access
and no rebuild: results are consistent with what the API serves.
Embedding-based similarity (node2vec on the heterogeneous graph) lives
in :mod:`api.graphs.embeddings` and is preferred when the snapshot
carries vectors.
"""

import math
from collections import OrderedDict
from dataclasses import dataclass

DEFAULT_LIMIT = 20
MAX_LIMIT = 50


@dataclass(frozen=True)
class SimilarityOptions:
    """Knobs for :func:`similar_nodes`: result limit, metric, IDF document count."""

    limit: int = DEFAULT_LIMIT
    metric: str = "cosine"
    n_documents: int | None = None


# Snapshots are immutable once created (a rebuild writes a new row), so
# the (model, pk, weight_key) tuple is a stable cache key. The cache is
# small on purpose: the heterogeneous adjacency alone can be tens of MB.
_ADJACENCY_CACHE_MAX = 4
_adjacency_cache: OrderedDict[tuple, dict[str, dict[str, float]]] = OrderedDict()


def adjacency_for_snapshot(
    snapshot, weight_key: str = "weight"
) -> dict[str, dict[str, float]]:
    """Adjacency of a snapshot's edges, cached per snapshot.

    ``weight_key`` selects the edge attribute ("weight" or "lift");
    missing attributes fall back to "weight" and then 1.
    """
    key = (type(snapshot).__name__, snapshot.pk, weight_key)
    cached = _adjacency_cache.get(key)
    if cached is not None:
        _adjacency_cache.move_to_end(key)
        return cached
    adjacency = _adjacency(snapshot.edges, weight_key)
    _adjacency_cache[key] = adjacency
    if len(_adjacency_cache) > _ADJACENCY_CACHE_MAX:
        _adjacency_cache.popitem(last=False)
    return adjacency


def _adjacency(
    edges: list[dict],
    weight_key: str = "weight",
) -> dict[str, dict[str, float]]:
    """Neighbor -> weight maps per node, from stored edge dicts."""
    adjacency: dict[str, dict[str, float]] = {}
    for edge in edges:
        source, target = edge["source"], edge["target"]
        weight = edge.get(weight_key, edge.get("weight", 1))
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
        if (
            candidate_norm := sum(w * w for w in adjacency.get(candidate, {}).values())
            ** 0.5
        )
    }


def _jaccard_scores(
    adjacency: dict[str, dict[str, float]], node_id: str
) -> dict[str, float]:
    """Jaccard similarity between one node and every node sharing a neighbor."""
    neighbors = set(adjacency[node_id])
    profiles: dict[str, set[str]] = {}
    scores: dict[str, float] = {}
    for neighbor in neighbors:
        for candidate in adjacency.get(neighbor, {}):
            if candidate == node_id:
                continue
            if candidate not in profiles:
                profiles[candidate] = set(adjacency.get(candidate, {}))
            candidate_neighbors = profiles[candidate]
            union = len(neighbors | candidate_neighbors)
            if union:
                scores[candidate] = len(neighbors & candidate_neighbors) / union
    return scores


def _idf_jaccard_scores(
    adjacency: dict[str, dict[str, float]], node_id: str, n_documents: int
) -> dict[str, float]:
    """Weighted Jaccard where shared attributes count by their IDF.

    ``idf(entity) = log(n_documents / df(entity))`` with ``df`` the
    entity's degree in the bipartite graph (its game count). Attributes
    every game has score 0 and drop out; rare attributes dominate.
    """
    if n_documents <= 0:
        return {}
    center_entities = adjacency[node_id]

    def idf(entity: str) -> float:
        return math.log(n_documents / len(adjacency.get(entity, ())))

    center_total = sum(idf(entity) for entity in center_entities)
    scores: dict[str, float] = {}
    for entity in center_entities:
        weight = idf(entity)
        if weight <= 0:
            continue
        for candidate in adjacency.get(entity, {}):
            if candidate == node_id:
                continue
            scores[candidate] = scores.get(candidate, 0.0) + weight

    candidate_totals: dict[str, float] = {}
    for candidate, intersection in scores.items():
        candidate_total = candidate_totals.get(candidate)
        if candidate_total is None:
            candidate_total = sum(idf(entity) for entity in adjacency[candidate])
            candidate_totals[candidate] = candidate_total
        union = center_total + candidate_total - intersection
        if union > 0:
            scores[candidate] = intersection / union
    return scores


def similar_nodes(
    adjacency: dict[str, dict[str, float]],
    node_id: str,
    options: SimilarityOptions,
) -> list[dict]:
    """Ranked most-similar nodes to ``node_id`` from a prebuilt adjacency.

    Pass ``adjacency_for_snapshot(...)`` (or :func:`_adjacency` on raw
    edges). ``options.metric`` is ``"cosine"`` on weighted projections or
    ``"jaccard"`` on the bipartite graph; with ``options.n_documents`` set
    the Jaccard is IDF-weighted. Returns ``{"node_id", "similarity",
    "shared_neighbors"}`` dicts, best first, excluding ``node_id``.
    """
    if node_id not in adjacency:
        return []
    if options.metric == "jaccard":
        scores = (
            _idf_jaccard_scores(adjacency, node_id, options.n_documents)
            if options.n_documents
            else _jaccard_scores(adjacency, node_id)
        )
    else:
        scores = _cosine_scores(adjacency, node_id)
    source_neighbors = set(adjacency[node_id])
    ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))[: options.limit]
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
