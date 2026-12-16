"""Node2vec embeddings for the heterogeneous game-attribute graph.

Random walks over the bipartite game-mechanic/category graph produce one
vector per node, with games and attributes in the same space. Two games
end up close when their *neighbourhoods* match — walks transit through
the mechanics and categories they share and through further games — so
this captures second-order similarity the set-overlap Jaccard misses.

The module is Django-free (plain networkx/numpy in, plain lists out) so
build code can call it and the API layer can score against the stored
vectors without a database round trip.
"""

import random

import networkx as nx
import numpy as np
from gensim.models import Word2Vec

DIMENSIONS = 64
WALK_LENGTH = 30
NUM_WALKS = 20
WINDOW = 5
EPOCHS = 10
SEED = 42
# fixed seed everywhere: snapshots must stay reproducible
# node2vec walk bias; p = q = 1 keeps the walks plain and weight-driven
P = 1.0
Q = 1.0


def build_bipartite(edges: list[dict]) -> nx.Graph:
    """Bipartite networkx graph from stored snapshot edges."""
    graph = nx.Graph()
    for edge in edges:
        graph.add_edge(edge["source"], edge["target"], weight=edge.get("weight", 1))
    return graph


def _random_walks(
    graph: nx.Graph, *, walk_length: int, num_walks: int, seed: int
) -> list[list[str]]:
    """Node2vec-style weighted random walks, deterministic for a seed.

    With ``p = q = 1`` (the bias constants above) each step picks a
    neighbour with probability proportional to the edge weight; the p/q
    machinery (prefer returning to the previous node / exploring
    further away) is kept so the bias is a two-constant change later.
    """
    rng = random.Random(seed)
    neighbors = {
        node: (
            list(neighbors_dict),
            [graph[node][other].get("weight", 1) for other in neighbors_dict],
        )
        for node, neighbors_dict in graph.adjacency()
    }
    nodes = sorted(graph.nodes)
    walks: list[list[str]] = []
    for _ in range(num_walks):
        for start in nodes:
            walk = [start]
            while len(walk) < walk_length:
                current = walk[-1]
                options, weights = neighbors[current]
                if not options:
                    break
                if len(walk) == 1 or (P == 1 and Q == 1):
                    nxt = rng.choices(options, weights=weights, k=1)[0]
                else:
                    previous = walk[-2]
                    previous_neighbors = graph[previous]
                    biased = [
                        weight / P
                        if option == previous
                        else weight
                        if option in previous_neighbors
                        else weight / Q
                        for option, weight in zip(options, weights, strict=True)
                    ]
                    nxt = rng.choices(options, weights=biased, k=1)[0]
                walk.append(nxt)
            walks.append(walk)
    return walks


def embed(graph: nx.Graph, dimensions: int = DIMENSIONS) -> dict[str, list[float]]:
    """One node2vec vector per node, as plain lists for JSON storage.

    Random walks feed a skip-gram Word2Vec (gensim), exactly the node2vec
    recipe minus the wrapper package. Isolated nodes have no context to
    train on and get no vector; the similarity endpoint falls back to
    set-based scoring for them.
    """
    if graph.number_of_nodes() == 0:
        return {}
    walks = _random_walks(
        graph, walk_length=WALK_LENGTH, num_walks=NUM_WALKS, seed=SEED
    )
    model = Word2Vec(
        walks,
        vector_size=dimensions,
        window=WINDOW,
        min_count=1,
        sg=1,  # skip-gram, as in the reference node2vec implementation
        workers=1,
        seed=SEED,
        epochs=EPOCHS,
    )
    return {
        node: [round(float(value), 4) for value in model.wv[node]]
        for node in graph.nodes
        if node in model.wv
    }


def project_2d(vectors: dict[str, list[float]]) -> dict[str, list[float]]:
    """PCA projection of the embedding vectors to 2D taste-map coordinates.

    Plain numpy SVD on the mean-centred matrix; signs are normalised so
    each component's largest-magnitude loading is positive, keeping the
    output reproducible across rebuilds and platforms.
    """
    if not vectors:
        return {}
    node_ids = list(vectors)
    matrix = np.array([vectors[node] for node in node_ids], dtype=float)
    centred = matrix - matrix.mean(axis=0)
    _u, _s, components = np.linalg.svd(centred, full_matrices=False)
    components = components[:2]
    for row in components:  # deterministic sign: top loading positive
        row *= 1 if row[np.argmax(np.abs(row))] >= 0 else -1
    coords = centred @ components.T
    return {
        node: [round(float(x), 4), round(float(y), 4)]
        for node, (x, y) in zip(node_ids, coords, strict=True)
    }


def snapshot_embeddings(graph: nx.Graph) -> dict:
    """Full payload for the snapshot's ``embeddings`` field."""
    vectors = embed(graph)
    return {
        "method": "node2vec",
        "dimensions": DIMENSIONS,
        "vectors": vectors,
        "coords": project_2d(vectors),
    }


def similar_nodes(
    vectors: dict[str, list[float]],
    node_id: str,
    *,
    limit: int = 20,
    restrict: set[str] | None = None,
) -> list[dict]:
    """Nearest nodes to ``node_id`` by cosine similarity in embedding space.

    Returns ``{"node_id", "similarity"}`` dicts, best first, excluding
    ``node_id`` itself. ``restrict`` optionally limits candidates to a
    set of node ids (e.g. only games, when the space mixes games and
    attributes). Games with no vector are simply absent.
    """
    if node_id not in vectors:
        return []
    node_ids = list(vectors)
    index = {node: position for position, node in enumerate(node_ids)}
    matrix = np.array([vectors[node] for node in node_ids], dtype=float)
    norms = np.linalg.norm(matrix, axis=1)
    norms[norms == 0] = 1.0
    normalized = matrix / norms[:, np.newaxis]

    similarities = normalized @ normalized[index[node_id]]
    order = np.argsort(-similarities)
    results = []
    for position in order:
        candidate = node_ids[position]
        if candidate == node_id or (restrict is not None and candidate not in restrict):
            continue
        results.append(
            {
                "node_id": candidate,
                "similarity": round(float(similarities[position]), 4),
            }
        )
        if len(results) >= limit:
            break
    return results
