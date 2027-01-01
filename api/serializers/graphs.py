from typing import ClassVar

from rest_framework import serializers

from .. import models


class GraphNodeSerializer(serializers.Serializer):
    id = serializers.CharField()
    label = serializers.CharField()
    bgg_id = serializers.IntegerField(required=False, allow_null=True)
    community = serializers.IntegerField(required=False, allow_null=True)
    degree = serializers.IntegerField(required=False)
    weighted_degree = serializers.IntegerField(required=False)
    is_bridge = serializers.BooleanField(required=False)
    overlap_communities = serializers.ListField(
        child=serializers.IntegerField(), required=False
    )
    game_count = serializers.IntegerField(required=False, allow_null=True)
    avg_rating = serializers.FloatField(required=False, allow_null=True)
    avg_rank = serializers.FloatField(required=False, allow_null=True)
    # heterogeneous graph game nodes
    bgg_rank = serializers.IntegerField(required=False, allow_null=True)
    bgg_average_rating = serializers.FloatField(required=False, allow_null=True)
    year_published = serializers.IntegerField(required=False, allow_null=True)


class GraphEdgeSerializer(serializers.Serializer):
    source = serializers.CharField()
    target = serializers.CharField()
    weight = serializers.IntegerField()
    lift = serializers.FloatField(required=False, allow_null=True)


class EgoGraphSerializer(serializers.Serializer):
    center = serializers.CharField()
    nodes = GraphNodeSerializer(many=True)
    edges = GraphEdgeSerializer(many=True)
    meta = serializers.JSONField()


class CommunitySerializer(serializers.Serializer):
    id = serializers.IntegerField()
    size = serializers.IntegerField()
    top_labels = serializers.ListField(child=serializers.CharField())


class GameStatSerializer(serializers.Serializer):
    bgg_id = serializers.IntegerField()
    name = serializers.CharField()
    bgg_rank = serializers.IntegerField(allow_null=True)
    bgg_average_rating = serializers.FloatField(allow_null=True)
    year_published = serializers.IntegerField(allow_null=True)


class CommunityDetailSerializer(serializers.Serializer):
    community = CommunitySerializer()
    entities = GraphNodeSerializer(many=True)
    games = GameStatSerializer(many=True)


class GraphPathSerializer(serializers.Serializer):
    graph_type = serializers.CharField()
    source = serializers.CharField()
    target = serializers.CharField()
    distance = serializers.IntegerField()
    path = GraphNodeSerializer(many=True)


class SimilarNodeSerializer(GraphNodeSerializer):
    similarity = serializers.FloatField()
    shared_neighbors = serializers.IntegerField()


class GraphSimilaritySerializer(serializers.Serializer):
    graph_type = serializers.CharField()
    source = GraphNodeSerializer()
    results = SimilarNodeSerializer(many=True)
    meta = serializers.JSONField()


class GraphSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = models.ProjectedGraphData
        fields: ClassVar[list[str]] = [
            "graph_type",
            "created_at",
            "updated_at",
            "meta",
        ]


class GraphDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = models.ProjectedGraphData
        fields: ClassVar[list[str]] = [
            "graph_type",
            "created_at",
            "updated_at",
            "nodes",
            "edges",
            "meta",
        ]


class HeterogeneousGraphSerializer(serializers.ModelSerializer):
    # Only the 2D taste-map coordinates ship here; the full 64-dim
    # vectors stay on the snapshot for the similarity endpoint.
    embeddings = serializers.SerializerMethodField()

    class Meta:
        model = models.HeterogeneousGraphData
        fields: ClassVar[list[str]] = [
            "created_at",
            "updated_at",
            "nodes",
            "edges",
            "meta",
            "embeddings",
        ]

    def get_embeddings(self, obj) -> dict | None:
        data = obj.embeddings
        if not data:
            return None
        return {
            "method": data.get("method"),
            "dimensions": data.get("dimensions"),
            "coords": data.get("coords"),
        }
