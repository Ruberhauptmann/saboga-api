from django.db.models import F, Q
from drf_spectacular.utils import extend_schema
from rest_framework.views import APIView
from rest_framework.response import Response

from .. import models, serializers
from .graph_common import (
    MAX_COMMUNITY_ENTITIES,
    MAX_COMMUNITY_GAMES,
    NODE_PREFIX_FIELDS,
    PROJECTION_TYPES,
    _latest_projection,
)


def _community_games(members: list[dict]) -> list[dict]:
    """Best-ranked games using at least one community entity, as plain dicts."""
    entity_ids_by_field: dict[str, list[int]] = {}
    for node in members:
        prefix = node["id"].split("-", 1)[0]
        field = NODE_PREFIX_FIELDS.get(prefix)
        if field:
            entity_ids_by_field.setdefault(field, []).append(node["bgg_id"])
    if not entity_ids_by_field:
        return []

    query = models.Boardgame.objects.filter(
        Q(
            *(
                Q(**{f"{field}__bgg_id__in": ids})
                for field, ids in entity_ids_by_field.items()
            ),
            _connector=Q.OR,
        )
    )
    games = query.distinct().order_by(F("bgg_rank").asc(nulls_last=True))[
        :MAX_COMMUNITY_GAMES
    ]
    return [
        {
            "bgg_id": game.bgg_id,
            "name": game.name,
            "bgg_rank": game.bgg_rank,
            "bgg_average_rating": game.bgg_average_rating,
            "year_published": game.year_published,
        }
        for game in games
    ]


class GraphCommunityView(APIView):
    """One community of a projected graph, with its entities and games.

    The community id is the one stored on nodes and in ``meta.communities``
    of the latest snapshot. Games are resolved live from the catalog: the
    best-ranked games that use at least one entity of the community.
    """

    @extend_schema(responses=serializers.CommunityDetailSerializer)
    def get(self, request, graph_type: str, community_id: int):
        if graph_type not in PROJECTION_TYPES:
            return Response(
                {"detail": f"Unknown graph type '{graph_type}'."}, status=404
            )
        snapshot = _latest_projection(graph_type)
        if snapshot is None:
            return Response(
                {"detail": f"No '{graph_type}' graph built yet. Run build_graphs."},
                status=404,
            )

        summary = next(
            (
                community
                for community in snapshot.meta.get("communities", [])
                if community["id"] == community_id
            ),
            None,
        )
        members = [
            node for node in snapshot.nodes if node.get("community") == community_id
        ]
        if summary is None or not members:
            return Response(
                {"detail": f"Community {community_id} not found in '{graph_type}'."},
                status=404,
            )

        members.sort(
            key=lambda node: (
                -node.get("weighted_degree", 0),
                -node.get("game_count", 0),
            )
        )
        entities = members[:MAX_COMMUNITY_ENTITIES]

        return Response(
            serializers.CommunityDetailSerializer(
                {
                    "community": summary,
                    "entities": entities,
                    "games": _community_games(members),
                }
            ).data
        )
