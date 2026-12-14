"""Co-occurrence networks between taxonomy entities.

Two mechanics/categories/designers/families are connected when they appear
in the same game; the edge weight is the number of shared games. These
networks are the raw material for pattern analysis (genre clusters, hubs,
bridges).
"""

from collections import Counter
from itertools import combinations, product

import networkx as nx
from django.db import connection
from django.db import models as dj_models

from api import models

# relation name on Boardgame -> taxonomy model
RELATION_MODELS: dict[str, type[dj_models.Model]] = {
    "mechanic": models.Mechanic,
    "category": models.Category,
    "designer": models.Designer,
    "family": models.Family,
}

# relation name -> M2M field on Boardgame
RELATION_FIELDS: dict[str, str] = {
    "mechanic": "mechanics",
    "category": "categories",
    "designer": "designers",
    "family": "families",
}

DEFAULT_MIN_WEIGHT = 3

# Entities with fewer games than this are excluded from the projection.
# Co-design is rare, so the designer graph is dominated by isolated nodes
# unless low-output designers are filtered out.
DEFAULT_MIN_GAMES: dict[str, int] = {
    "mechanic": 1,
    "category": 1,
    "designer": 3,
    "family": 2,
}


def _entities_by_game(relation: str) -> dict[int, set[int]]:
    """Entity PKs per game for one relation, from the M2M through table."""
    game_field, entity_field = "boardgame_id", f"{relation}_id"
    through = getattr(models.Boardgame, RELATION_FIELDS[relation]).through
    by_game: dict[int, set[int]] = {}
    for game_id, entity_id in through.objects.values_list(game_field, entity_field):
        by_game.setdefault(game_id, set()).add(entity_id)
    return by_game


def shared_game_pairs(relation: str) -> Counter[tuple[int, int]]:
    """Count entity pairs that co-occur on the same boardgame.

    Uses the M2M through-table directly so this stays fast at catalog scale.
    """
    by_game = _entities_by_game(relation)
    pairs: Counter[tuple[int, int]] = Counter()
    for entity_ids in by_game.values():
        if len(entity_ids) < 2:
            continue
        for pair in combinations(sorted(entity_ids), 2):
            pairs[pair] += 1
    return pairs


def shared_game_pairs_cross(rel_a: str, rel_b: str) -> Counter[tuple[int, int]]:
    """Count (entity_a, entity_b) pairs that co-occur on the same boardgame.

    Used for bipartite projections such as category x mechanic.
    """
    games_a = _entities_by_game(rel_a)
    games_b = _entities_by_game(rel_b)
    pairs: Counter[tuple[int, int]] = Counter()
    for game_id, a_ids in games_a.items():
        b_ids = games_b.get(game_id)
        if not b_ids:
            continue
        for pair in product(sorted(a_ids), sorted(b_ids)):
            pairs[pair] += 1
    return pairs


def _m2m_columns(relation_field: str) -> tuple[str, str, str]:
    """(table, boardgame_fk_column, entity_fk_column) of a Boardgame M2M through."""
    through = getattr(models.Boardgame, relation_field).through
    table = through._meta.db_table  # noqa: SLF001 - Django introspection
    columns = {
        field.related_model.__name__: field.column
        for field in through._meta.fields  # noqa: SLF001
        if field.is_relation
    }
    return table, columns["Boardgame"], columns[
        next(name for name in columns if name != "Boardgame")
    ]


def designer_style_pairs(min_shared: int = 3) -> Counter[tuple[int, int]]:
    """Count shared mechanics/categories per designer pair.

    Two designers are similar when their games draw on the same mechanics
    and categories — direct co-design is far too sparse to say anything.
    The overlap is computed in the database (designer-game and game-entity
    through tables joined on boardgame, then DISTINCT pairs self-joined per
    shared entity), so this stays fast at catalog scale. Identifiers come
    from Django's introspected schema, never user input.
    """
    designer_table, game_col_d, designer_col = _m2m_columns("designers")
    designer_pair_sql = (
        f"SELECT DISTINCT d.{designer_col}, e.{{entity_col}} "
        f"FROM {designer_table} d JOIN {{entity_table}} e "
        f"ON d.{game_col_d} = e.{{game_col}}"
    )

    totals: Counter[tuple[int, int]] = Counter()
    for relation_field in ("mechanics", "categories"):
        entity_table, game_col_e, entity_col = _m2m_columns(relation_field)
        pair_sql = designer_pair_sql.format(
            entity_col=entity_col, entity_table=entity_table, game_col=game_col_e
        )
        sql = (
            f"SELECT x1.{designer_col}, x2.{designer_col}, COUNT(*) AS shared "
            f"FROM ({pair_sql}) x1 "
            f"JOIN ({pair_sql}) x2 "
            f"ON x1.{entity_col} = x2.{entity_col} "
            f"AND x1.{designer_col} < x2.{designer_col} "
            f"GROUP BY x1.{designer_col}, x2.{designer_col} "
            "HAVING COUNT(*) >= %s"
        )
        with connection.cursor() as cursor:
            cursor.execute(sql, [min_shared])
            for left, right, shared in cursor.fetchall():
                totals[(left, right)] += shared
    return totals


def _apply_lift(graph: nx.Graph, total_games: int) -> None:
    """Attach lift to each edge: co-occurrence relative to chance.

    ``lift = P(a and b) / (P(a) * P(b))``; above 1 means the pair appears
    together more often than independence would predict. Raw weight alone
    just says which pairs are common, lift says which are distinctive.
    """
    if total_games <= 0:
        return
    for _source, _target, attrs in graph.edges(data=True):
        count_a = graph.nodes[_source].get("game_count") or 1
        count_b = graph.nodes[_target].get("game_count") or 1
        attrs["lift"] = round(attrs["weight"] * total_games / (count_a * count_b), 3)


def build_cooccurrence(
    relation: str,
    min_weight: int = DEFAULT_MIN_WEIGHT,
    *,
    min_games: int | None = None,
    max_nodes: int | None = None,
) -> tuple[nx.Graph, dict]:
    """Build a pruned weighted co-occurrence graph for one taxonomy relation.

    Pruning happens in this order: entities with fewer than ``min_games``
    games are dropped, then isolated nodes (they carry no graph data and
    made the designer graph unusable at catalog scale), and finally the
    node count is capped at ``max_nodes``, keeping the most connected
    entities. Returns the graph and a dict of pruning stats for ``meta``.
    """
    if min_games is None:
        min_games = DEFAULT_MIN_GAMES.get(relation, 1)

    stats = _entity_stats(relation)

    info: dict = {"min_games": min_games, "max_nodes": max_nodes}
    if min_games > 1:
        before = len(stats)
        stats = {
            bgg_id: row
            for bgg_id, row in stats.items()
            if row["game_count"] >= min_games
        }
        info["filtered_by_min_games"] = before - len(stats)

    graph = nx.Graph()
    for bgg_id, row in stats.items():
        graph.add_node(
            f"{relation}-{bgg_id}",
            label=row["name"],
            bgg_id=bgg_id,
            game_count=row["game_count"],
            avg_rating=round(row["avg_rating"], 3) if row["avg_rating"] else None,
            avg_rank=round(row["avg_rank"], 1) if row["avg_rank"] else None,
        )

    # the through table references taxonomy PKs; translate them to bgg_ids
    pk_to_bgg = dict(
        RELATION_MODELS[relation].objects.values_list("id", "bgg_id")
    )
    for (source_pk, target_pk), weight in shared_game_pairs(relation).items():
        if weight < min_weight:
            continue
        source = f"{relation}-{pk_to_bgg.get(source_pk)}"
        target = f"{relation}-{pk_to_bgg.get(target_pk)}"
        if source in graph and target in graph:
            graph.add_edge(source, target, weight=weight)

    isolates = list(nx.isolates(graph))
    graph.remove_nodes_from(isolates)
    info["isolates_removed"] = len(isolates)

    if max_nodes is not None and graph.number_of_nodes() > max_nodes:
        info["nodes_before_truncation"] = graph.number_of_nodes()
        ranked = sorted(
            graph.nodes,
            key=lambda node: (
                -graph.degree(node),
                -graph.nodes[node].get("game_count", 0),
            ),
        )
        graph.remove_nodes_from(ranked[max_nodes:])
        info["truncated"] = True

    _apply_lift(graph, models.Boardgame.objects.count())
    return graph, info


def _entity_stats(relation: str) -> dict[int, dict]:
    taxonomy_model = RELATION_MODELS[relation]
    return {
        row["bgg_id"]: row
        for row in taxonomy_model.objects.annotate(
            game_count=dj_models.Count("boardgames"),
            avg_rating=dj_models.Avg("boardgames__bgg_average_rating"),
            avg_rank=dj_models.Avg("boardgames__bgg_rank"),
        ).values("bgg_id", "name", "game_count", "avg_rating", "avg_rank")
    }


def build_cross_cooccurrence(
    rel_a: str,
    rel_b: str,
    min_weight: int = 1,
    *,
    min_games: int | None = None,
    max_nodes: int | None = None,
) -> tuple[nx.Graph, dict]:
    """Bipartite projection between two relations, e.g. category x mechanic.

    Node ids carry their relation prefix (``category-…`` / ``mechanic-…``);
    edge ``weight`` is the number of shared games and ``lift`` how surprising
    the pairing is. ``P(mechanic | category)`` is derivable client-side as
    ``weight / game_count(category node)``.
    """
    info: dict = {"min_weight": min_weight}
    graph = nx.Graph()
    for relation in (rel_a, rel_b):
        stats = _entity_stats(relation)
        if min_games is None:
            min_games = DEFAULT_MIN_GAMES.get(relation, 1)
        for bgg_id, row in stats.items():
            if row["game_count"] < min_games:
                info.setdefault("filtered_by_min_games", 0)
                info["filtered_by_min_games"] += 1
                continue
            graph.add_node(
                f"{relation}-{bgg_id}",
                label=row["name"],
                bgg_id=bgg_id,
                game_count=row["game_count"],
                avg_rating=round(row["avg_rating"], 3) if row["avg_rating"] else None,
                avg_rank=round(row["avg_rank"], 1) if row["avg_rank"] else None,
            )

    pk_to_bgg = {
        relation: dict(
            RELATION_MODELS[relation].objects.values_list("id", "bgg_id")
        )
        for relation in (rel_a, rel_b)
    }
    for (source_pk, target_pk), weight in shared_game_pairs_cross(rel_a, rel_b).items():
        if weight < min_weight:
            continue
        source = f"{rel_a}-{pk_to_bgg[rel_a].get(source_pk)}"
        target = f"{rel_b}-{pk_to_bgg[rel_b].get(target_pk)}"
        if source in graph and target in graph:
            graph.add_edge(source, target, weight=weight)

    isolates = list(nx.isolates(graph))
    graph.remove_nodes_from(isolates)
    info["isolates_removed"] = len(isolates)

    if max_nodes is not None and graph.number_of_nodes() > max_nodes:
        info["nodes_before_truncation"] = graph.number_of_nodes()
        ranked = sorted(
            graph.nodes,
            key=lambda node: (
                -graph.degree(node),
                -graph.nodes[node].get("game_count", 0),
            ),
        )
        graph.remove_nodes_from(ranked[max_nodes:])
        info["truncated"] = True

    _apply_lift(graph, models.Boardgame.objects.count())
    return graph, info


def build_designer_style_graph(
    *,
    min_games: int | None = None,
    max_nodes: int | None = None,
    min_shared: int = 3,
) -> tuple[nx.Graph, dict]:
    """Designer similarity graph based on shared mechanics/categories.

    Unlike the co-design projection, this measures *style*: two designers
    are connected when their games draw on the same mechanics and
    categories, regardless of whether they ever worked together.
    """
    if min_games is None:
        min_games = DEFAULT_MIN_GAMES.get("designer", 3)

    info: dict = {"min_games": min_games, "min_shared": min_shared}
    graph = nx.Graph()
    for bgg_id, row in _entity_stats("designer").items():
        if row["game_count"] < min_games:
            info.setdefault("filtered_by_min_games", 0)
            info["filtered_by_min_games"] += 1
            continue
        graph.add_node(
            f"designer-{bgg_id}",
            label=row["name"],
            bgg_id=bgg_id,
            game_count=row["game_count"],
            avg_rating=round(row["avg_rating"], 3) if row["avg_rating"] else None,
            avg_rank=round(row["avg_rank"], 1) if row["avg_rank"] else None,
        )

    pk_to_bgg = dict(models.Designer.objects.values_list("id", "bgg_id"))
    for (left_pk, right_pk), weight in designer_style_pairs(min_shared).items():
        source = f"designer-{pk_to_bgg.get(left_pk)}"
        target = f"designer-{pk_to_bgg.get(right_pk)}"
        if source in graph and target in graph:
            graph.add_edge(source, target, weight=weight)

    isolates = list(nx.isolates(graph))
    graph.remove_nodes_from(isolates)
    info["isolates_removed"] = len(isolates)

    if max_nodes is not None and graph.number_of_nodes() > max_nodes:
        info["nodes_before_truncation"] = graph.number_of_nodes()
        ranked = sorted(
            graph.nodes,
            key=lambda node: (
                -graph.degree(node),
                -graph.nodes[node].get("game_count", 0),
            ),
        )
        graph.remove_nodes_from(ranked[max_nodes:])
        info["truncated"] = True

    return graph, info
