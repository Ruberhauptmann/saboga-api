"""Co-occurrence networks between taxonomy entities.

Two mechanics/categories/designers/families are connected when they appear
in the same game; the edge weight is the number of shared games. These
networks are the raw material for pattern analysis (genre clusters, hubs,
bridges).
"""

from collections import Counter
from itertools import combinations

import networkx as nx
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


def shared_game_pairs(relation: str) -> Counter[tuple[int, int]]:
    """Count entity pairs that co-occur on the same boardgame.

    Uses the M2M through-table directly so this stays fast at catalog scale.
    """
    game_field, entity_field = "boardgame_id", f"{relation}_id"
    through = getattr(models.Boardgame, RELATION_FIELDS[relation]).through
    rows = through.objects.values_list(game_field, entity_field).order_by(game_field)

    by_game: dict[int, list[int]] = {}
    for _game_id, entity_id in rows:
        by_game.setdefault(_game_id, []).append(entity_id)

    pairs: Counter[tuple[int, int]] = Counter()
    for entity_ids in by_game.values():
        if len(entity_ids) < 2:
            continue
        for pair in combinations(sorted(set(entity_ids)), 2):
            pairs[pair] += 1
    return pairs


def build_cooccurrence(relation: str, min_weight: int = DEFAULT_MIN_WEIGHT) -> nx.Graph:
    """Build a weighted co-occurrence graph for one taxonomy relation."""
    taxonomy_model = RELATION_MODELS[relation]
    stats = {
        row["bgg_id"]: row
        for row in taxonomy_model.objects.annotate(
            game_count=dj_models.Count("boardgames"),
            avg_rating=dj_models.Avg("boardgames__bgg_average_rating"),
            avg_rank=dj_models.Avg("boardgames__bgg_rank"),
        ).values("bgg_id", "name", "game_count", "avg_rating", "avg_rank")
    }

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
    pk_to_bgg = dict(taxonomy_model.objects.values_list("id", "bgg_id"))
    for (source_pk, target_pk), weight in shared_game_pairs(relation).items():
        if weight < min_weight:
            continue
        source = pk_to_bgg.get(source_pk)
        target = pk_to_bgg.get(target_pk)
        if source is None or target is None:
            continue
        graph.add_edge(
            f"{relation}-{source}",
            f"{relation}-{target}",
            weight=weight,
        )

    return graph
