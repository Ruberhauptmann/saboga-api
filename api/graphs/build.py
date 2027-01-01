"""Build and persist graph snapshots from the current catalog data."""

from django.db import models as dj_models
from django.utils import timezone

from api import models
from api.graphs import analysis, cooccurrence, embeddings
from api.logger import configure_logger

logger = configure_logger()


def build_projection(
    relation: str,
    min_weight: int,
    *,
    min_games: int | None = None,
    max_nodes: int | None = None,
) -> models.ProjectedGraphData:
    """Build one co-occurrence network and store it as a new snapshot."""
    graph, pruning = cooccurrence.build_cooccurrence(
        relation, min_weight=min_weight, min_games=min_games, max_nodes=max_nodes
    )
    nodes, edges, meta = analysis.analyse(graph)
    meta["relation"] = relation
    meta.update(pruning)

    snapshot = models.ProjectedGraphData.objects.create(
        graph_type=relation,
        created_at=timezone.now(),
        nodes=nodes,
        edges=edges,
        meta=meta,
    )
    logger.info(
        "Built %s co-occurrence graph: %d nodes, %d edges, %d communities",
        relation,
        meta["node_count"],
        meta["edge_count"],
        len(meta["communities"]),
    )
    return snapshot


def build_cross_projection(
    min_weight: int = 1,
    *,
    min_games: int | None = None,
    max_nodes: int | None = None,
) -> models.ProjectedGraphData:
    """Build the bipartite category x mechanic projection as a snapshot.

    Edge weight is the number of shared games, lift how distinctive the
    pairing is; P(mechanic | category) is derivable from weight and the
    category node's game_count.
    """
    graph, pruning = cooccurrence.build_cross_cooccurrence(
        min_weight, min_games=min_games, max_nodes=max_nodes
    )
    nodes, edges, meta = analysis.analyse(graph)
    meta["relation"] = "category_mechanic"
    meta["relations"] = ["category", "mechanic"]
    meta.update(pruning)

    snapshot = models.ProjectedGraphData.objects.create(
        graph_type="category_mechanic",
        created_at=timezone.now(),
        nodes=nodes,
        edges=edges,
        meta=meta,
    )
    logger.info(
        "Built %s cross graph: %d nodes, %d edges",
        meta["relation"],
        meta["node_count"],
        meta["edge_count"],
    )
    return snapshot


def build_designer_style(
    *,
    min_games: int | None = None,
    max_nodes: int | None = None,
    min_shared: int = 3,
) -> models.ProjectedGraphData:
    """Build the designer-style similarity graph as a snapshot.

    Designers are connected by the mechanics/categories their games draw
    on, not by direct collaboration.
    """
    graph, pruning = cooccurrence.build_designer_style_graph(
        min_games=min_games, max_nodes=max_nodes, min_shared=min_shared
    )
    nodes, edges, meta = analysis.analyse(graph)
    meta["relation"] = "designer_style"
    meta.update(pruning)

    snapshot = models.ProjectedGraphData.objects.create(
        graph_type="designer_style",
        created_at=timezone.now(),
        nodes=nodes,
        edges=edges,
        meta=meta,
    )
    logger.info(
        "Built designer-style graph: %d nodes, %d edges",
        meta["node_count"],
        meta["edge_count"],
    )
    return snapshot


def _heterogeneous_nodes_edges() -> tuple[list[dict], list[dict]]:
    """Game and attribute nodes plus has_mechanic/has_category edges."""
    nodes: list[dict] = []
    edges: list[dict] = []
    seen: set[str] = set()

    games = (
        models.Boardgame.objects.filter(bgg_rank__isnull=False)
        .prefetch_related("mechanics", "categories")
        .order_by("bgg_rank")
    )
    for game in games:
        node_id = f"game-{game.bgg_id}"
        nodes.append(
            {
                "id": node_id,
                "type": "game",
                "label": game.name,
                "bgg_rank": game.bgg_rank,
                "bgg_average_rating": game.bgg_average_rating,
                "year_published": game.year_published,
            }
        )
        for relation, edge_type in (
            ("mechanics", "has_mechanic"),
            ("categories", "has_category"),
        ):
            for entity in getattr(game, relation).all():
                entity_id = f"{relation}-{entity.bgg_id}"
                if entity_id not in seen:
                    seen.add(entity_id)
                    nodes.append(
                        {"id": entity_id, "type": relation, "label": entity.name}
                    )
                edges.append(
                    {"source": node_id, "target": entity_id, "type": edge_type}
                )
    return nodes, edges


def build_heterogeneous(
    min_weight: int = cooccurrence.DEFAULT_MIN_WEIGHT,
) -> models.HeterogeneousGraphData:
    """Build the bipartite game-attribute graph and store it.

    Games connect to the mechanics and categories they use, restricted to
    entities that occur in at least ``min_weight`` games so the stored graph
    stays a manageable size.
    """
    nodes, edges = _heterogeneous_nodes_edges()

    entity_counts = _entity_game_counts()
    nodes = [
        node
        for node in nodes
        if node["type"] == "game" or entity_counts.get(node["id"], 0) >= min_weight
    ]
    allowed = {node["id"] for node in nodes}
    edges = [edge for edge in edges if edge["target"] in allowed]

    # Node2vec vectors + 2D taste-map coords. Expensive, so it runs at
    # build time only; on failure the snapshot ships without embeddings
    # and similarity falls back to IDF-weighted Jaccard.
    embedding_data: dict | None = None
    try:
        embedding_data = embeddings.snapshot_embeddings(
            embeddings.build_bipartite(edges)
        )
    except Exception:
        logger.exception("Node2vec embedding failed; snapshot falls back to Jaccard")

    snapshot = models.HeterogeneousGraphData.objects.create(
        created_at=timezone.now(),
        nodes=nodes,
        edges=edges,
        meta={
            "node_count": len(nodes),
            "edge_count": len(edges),
            "min_entity_games": min_weight,
        },
        embeddings=embedding_data,
    )
    logger.info(
        "Built heterogeneous graph: %d nodes, %d edges%s",
        len(nodes),
        len(edges),
        " (with embeddings)" if embedding_data else " (no embeddings)",
    )
    return snapshot


def _entity_game_counts() -> dict[str, int]:
    """Number of ranked games per mechanic/category node, keyed by node id."""
    counts: dict[str, int] = {}
    for relation in ("mechanics", "categories"):
        through = getattr(models.Boardgame, relation).through
        # the through model has two FKs: boardgame and the entity
        entity_field = next(
            field.column
            for field in through._meta.fields  # noqa: SLF001 - standard Django introspection
            if field.is_relation and field.related_model is not models.Boardgame
        )
        rows = (
            through.objects.exclude(boardgame__bgg_rank__isnull=True)
            .values_list(entity_field)
            .annotate(n=dj_models.Count("boardgame_id"))
        )
        for entity_id, n in rows:
            counts[f"{relation}-{entity_id}"] = n
    return counts


def build_all(
    min_weight: int,
    with_heterogeneous: bool = False,
    *,
    min_games: int | None = None,
    max_nodes: int | None = None,
) -> dict:
    built = {}
    for relation in cooccurrence.RELATION_MODELS:
        built[relation] = build_projection(
            relation, min_weight, min_games=min_games, max_nodes=max_nodes
        )
    if with_heterogeneous:
        build_heterogeneous(min_weight)
        built["heterogeneous"] = "built"
    return built
