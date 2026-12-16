"""Pattern analysis on weighted co-occurrence graphs.

- Leiden communities: clusters of entities that co-occur with each other
  much more than with the rest ("genre clusters"). Leiden improves on
  Louvain by guaranteeing well-connected communities; it is run per
  connected component with a fixed seed so snapshots stay reproducible.
- Overlapping communities: k-clique communities on the unweighted graph.
  Entities that straddle genres (worker placement, card drafting) appear
  in several of them; stored per node as ``overlap_communities`` and in
  ``meta.overlap_communities``.
- Hubs: the most central entities by weighted degree.
- Articulation points: entities whose removal disconnects a component —
  the "bridges" between otherwise separate clusters.
"""

from collections.abc import Iterator

import networkx as nx

COMMUNITY_LABEL_COUNT = 5
HUB_COUNT = 15

# k for k-clique (overlapping) communities: the minimum clique size an
# entity must be part of to count as a shared genre nucleus.
OVERLAP_K = 3
# k-clique detection enumerates maximal cliques, which explodes on dense
# graphs; skip it beyond this node count and note that in meta.
OVERLAP_MAX_NODES = 5000
RANDOM_SEED = 42


def _leiden_partition(graph: nx.Graph) -> list[set[str]]:
    """Leiden communities, computed per connected component.

    networkx' Leiden implementation is happiest on connected graphs, so
    components are partitioned separately and merged; singletons become
    their own community. Deterministic through a fixed seed.
    """
    if graph.number_of_nodes() == 0:
        return []
    partition: list[set[str]] = []
    for component in nx.connected_components(graph):
        if len(component) == 1:
            partition.append(set(component))
            continue
        subgraph = graph.subgraph(component)
        partition.extend(
            nx.community.leiden_communities(
                subgraph, weight="weight", seed=RANDOM_SEED
            )
        )
    return partition


def _communities(
    graph: nx.Graph,
) -> tuple[dict[str, int], list[dict], list[set[str]]]:
    if graph.number_of_nodes() == 0:
        return {}, [], []

    detected = list(_leiden_partition(graph))
    detected.sort(key=len, reverse=True)
    membership = {
        node_id: index
        for index, community in enumerate(detected)
        for node_id in community
    }

    summaries = []
    for index, community in enumerate(detected):
        members = sorted(
            community,
            key=lambda n: (
                -graph.nodes[n].get("game_count", 0),
                graph.nodes[n]["label"],
            ),
        )
        summaries.append(
            {
                "id": index,
                "size": len(community),
                "top_labels": [
                    graph.nodes[n]["label"] for n in members[:COMMUNITY_LABEL_COUNT]
                ],
            }
        )
    return membership, summaries, detected


def _overlaps(
    graph: nx.Graph,
) -> tuple[list[dict], dict[str, list[int]], str | None]:
    """Overlapping communities via k-clique detection on the unweighted graph.

    Returns (summaries, per-node membership, skipped reason). A node's
    membership maps to summary ids. Nodes may belong to several communities;
    the primary Leiden ``community`` on the node stays the hard partition.
    """
    if graph.number_of_nodes() == 0:
        return [], {}, None
    if graph.number_of_nodes() > OVERLAP_MAX_NODES:
        return [], {}, f"more than {OVERLAP_MAX_NODES} nodes"

    detected = [
        set(community)
        for community in nx.community.k_clique_communities(graph, k=OVERLAP_K)
    ]
    detected.sort(key=len, reverse=True)
    membership: dict[str, list[int]] = {}
    for index, community in enumerate(detected):
        for node_id in community:
            membership.setdefault(node_id, []).append(index)

    summaries = []
    for index, community in enumerate(detected):
        members = sorted(
            community,
            key=lambda n: (
                -graph.nodes[n].get("game_count", 0),
                graph.nodes[n]["label"],
            ),
        )
        summaries.append(
            {
                "id": index,
                "size": len(community),
                "top_labels": [
                    graph.nodes[n]["label"] for n in members[:COMMUNITY_LABEL_COUNT]
                ],
            }
        )
    return summaries, membership, None


def _hubs(graph: nx.Graph, membership: dict[str, int]) -> list[dict]:
    weighted_degree = {
        node: graph.degree(node, weight="weight") for node in graph.nodes
    }
    hubs = sorted(weighted_degree.items(), key=lambda kv: -kv[1])[:HUB_COUNT]
    return [
        {
            "node_id": node,
            "label": graph.nodes[node]["label"],
            "community": membership.get(node),
            "weighted_degree": degree,
            "degree": graph.degree(node),
        }
        for node, degree in hubs
    ]


def _articulation_points(graph: nx.Graph) -> Iterator[str]:
    yield from nx.articulation_points(graph)


def analyse(graph: nx.Graph) -> tuple[list[dict], list[dict], dict]:
    """Return (nodes, edges, meta) dicts ready for JSON storage."""
    membership, community_summaries, partition = _communities(graph)
    overlap_summaries, overlap_membership, overlaps_skipped = _overlaps(graph)

    bridges = set(_articulation_points(graph))

    nodes = []
    for node_id, attrs in graph.nodes(data=True):
        node = {
            "id": node_id,
            "community": membership.get(node_id),
            "degree": graph.degree(node_id),
            "weighted_degree": graph.degree(node_id, weight="weight"),
            "is_bridge": node_id in bridges,
            **attrs,
        }
        # only stored when the node straddles communities
        overlaps = overlap_membership.get(node_id)
        if overlaps:
            node["overlap_communities"] = overlaps
        nodes.append(node)

    edges = []
    for source, target, attrs in graph.edges(data=True):
        edge = {"source": source, "target": target, "weight": attrs["weight"]}
        if "lift" in attrs:
            edge["lift"] = attrs["lift"]
        edges.append(edge)
    edges.sort(key=lambda edge: -edge["weight"])

    meta: dict = {
        "node_count": len(nodes),
        "edge_count": len(edges),
        "min_edge_weight": min((edge["weight"] for edge in edges), default=0),
        "communities": community_summaries,
        "hubs": _hubs(graph, membership),
        "community_method": "leiden",
        "overlap_communities": overlap_summaries,
        "overlap_k": OVERLAP_K,
    }
    if overlaps_skipped:
        meta["overlap_communities_skipped"] = overlaps_skipped
    if graph.number_of_nodes() > 1 and graph.number_of_edges() > 0:
        meta["modularity"] = round(
            nx.community.modularity(graph, partition, weight="weight"),
            4,
        )
        meta["density"] = round(nx.density(graph), 4)
    return nodes, edges, meta
