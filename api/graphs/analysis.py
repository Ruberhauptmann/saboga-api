"""Pattern analysis on weighted co-occurrence graphs.

- Louvain communities: clusters of entities that co-occur with each other
  much more than with the rest ("genre clusters").
- Hubs: the most central entities by weighted degree.
- Articulation points: entities whose removal disconnects a component —
  the "bridges" between otherwise separate clusters.
"""

from collections.abc import Iterator

import networkx as nx

COMMUNITY_LABEL_COUNT = 5
HUB_COUNT = 15


def _communities(
    graph: nx.Graph,
) -> tuple[dict[str, int], list[dict], list[set[str]]]:
    if graph.number_of_nodes() == 0:
        return {}, [], []

    detected: list[set[str]] = sorted(
        nx.community.louvain_communities(graph, weight="weight", seed=42),
        key=len,
        reverse=True,
    )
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

    bridges = set(_articulation_points(graph))

    nodes = []
    for node_id, attrs in graph.nodes(data=True):
        nodes.append(
            {
                "id": node_id,
                "community": membership.get(node_id),
                "degree": graph.degree(node_id),
                "weighted_degree": graph.degree(node_id, weight="weight"),
                "is_bridge": node_id in bridges,
                **attrs,
            }
        )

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
    }
    if graph.number_of_nodes() > 1 and graph.number_of_edges() > 0:
        meta["modularity"] = round(
            nx.community.modularity(graph, partition, weight="weight"),
            4,
        )
        meta["density"] = round(nx.density(graph), 4)
    return nodes, edges, meta
