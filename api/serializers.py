from typing import ClassVar

from rest_framework import serializers

from . import models


class BoardgameCountMixin(serializers.Serializer):
    boardgame_count = serializers.IntegerField(read_only=True, required=False)


class CategoryListSerializer(BoardgameCountMixin, serializers.ModelSerializer):
    class Meta:
        model = models.Category
        fields: ClassVar[list[str]] = [
            "id",
            "name",
            "bgg_id",
            "type",
            "boardgame_count",
        ]


class DesignerListSerializer(BoardgameCountMixin, serializers.ModelSerializer):
    class Meta:
        model = models.Designer
        fields: ClassVar[list[str]] = [
            "id",
            "name",
            "bgg_id",
            "type",
            "boardgame_count",
        ]


class FamilyListSerializer(BoardgameCountMixin, serializers.ModelSerializer):
    class Meta:
        model = models.Family
        fields: ClassVar[list[str]] = [
            "id",
            "name",
            "bgg_id",
            "type",
            "boardgame_count",
        ]


class MechanicListSerializer(BoardgameCountMixin, serializers.ModelSerializer):
    class Meta:
        model = models.Mechanic
        fields: ClassVar[list[str]] = [
            "id",
            "name",
            "bgg_id",
            "type",
            "boardgame_count",
        ]


class BoardgameSimpleSerializer(serializers.ModelSerializer):
    class Meta:
        model = models.Boardgame
        fields: ClassVar[list[str]] = ["id", "name", "bgg_id", "bgg_rank"]


class BoardgameListSerializer(serializers.ModelSerializer):
    categories = CategoryListSerializer(many=True, read_only=True)
    designers = DesignerListSerializer(many=True, read_only=True)
    families = FamilyListSerializer(many=True, read_only=True)
    mechanics = MechanicListSerializer(many=True, read_only=True)

    class Meta:
        model = models.Boardgame
        fields: ClassVar[list[str]] = [
            "id",
            "bgg_id",
            "bgg_rank",
            "name",
            "bgg_geek_rating",
            "bgg_average_rating",
            "categories",
            "designers",
            "families",
            "mechanics",
            "thumbnail",
            "year_published",
        ]


class BoardgameDetailSerializer(BoardgameListSerializer):
    class Meta(BoardgameListSerializer.Meta):
        model = models.Boardgame
        fields: ClassVar[list[str]] = [
            *BoardgameListSerializer.Meta.fields,
            "description",
            "image",
            "year_published",
            "minplayers",
            "maxplayers",
            "playingtime",
            "minplaytime",
            "maxplaytime",
        ]


class NetworkSerializer(serializers.ModelSerializer):
    class Meta:
        model = models.BoardgameNetwork
        fields: ClassVar[list[str]] = ["id", "nodes", "edges"]


class BaseGraphSerializer(serializers.Serializer):
    """Generic schema for a graph dictionary returned from the service."""

    nodes = serializers.ListField(child=serializers.DictField())
    edges = serializers.ListField(child=serializers.DictField())


class AvailableGraphSerializer(serializers.Serializer):
    type = serializers.CharField()
    description = serializers.CharField()


class AvailableGraphsResponseSerializer(serializers.Serializer):
    available_graphs = AvailableGraphSerializer(many=True)


class BuildGraphResultSerializer(serializers.Serializer):
    status = serializers.CharField()
    graph_statistics = serializers.DictField()


class BuildAllGraphsResultSerializer(serializers.Serializer):
    status = serializers.CharField()
    graphs_built = serializers.DictField()


class AllGraphsSerializer(serializers.Serializer):
    heterogeneous = BaseGraphSerializer()
    projected = serializers.DictField(child=BaseGraphSerializer())


class CategoryDetailSerializer(CategoryListSerializer):
    boardgames = BoardgameSimpleSerializer(many=True, read_only=True)

    class Meta(CategoryListSerializer.Meta):
        model = models.Category
        fields: ClassVar[list[str]] = [
            *CategoryListSerializer.Meta.fields,
            "boardgames",
        ]


class DesignerDetailSerializer(DesignerListSerializer):
    boardgames = BoardgameSimpleSerializer(many=True, read_only=True)

    class Meta(DesignerListSerializer.Meta):
        model = models.Designer
        fields: ClassVar[list[str]] = [
            *DesignerListSerializer.Meta.fields,
            "boardgames",
        ]


class FamilyDetailSerializer(FamilyListSerializer):
    boardgames = BoardgameSimpleSerializer(many=True, read_only=True)

    class Meta(FamilyListSerializer.Meta):
        model = models.Family
        fields: ClassVar[list[str]] = [
            *FamilyListSerializer.Meta.fields,
            "boardgames",
        ]


class MechanicDetailSerializer(MechanicListSerializer):
    boardgames = BoardgameSimpleSerializer(many=True, read_only=True)

    class Meta(MechanicListSerializer.Meta):
        model = models.Mechanic
        fields: ClassVar[list[str]] = [
            *MechanicListSerializer.Meta.fields,
            "boardgames",
        ]


class SearchResultSerializer(serializers.Serializer):
    type = serializers.CharField()
    data = serializers.JSONField()


class TaxonomyStatSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    bgg_id = serializers.IntegerField()
    name = serializers.CharField()
    game_count = serializers.IntegerField()
    avg_rating = serializers.FloatField(allow_null=True)


class DecadeStatSerializer(serializers.Serializer):
    decade = serializers.IntegerField()
    game_count = serializers.IntegerField()
    avg_rating = serializers.FloatField(allow_null=True)


class TotalsSerializer(serializers.Serializer):
    boardgames = serializers.IntegerField()
    ranked_boardgames = serializers.IntegerField()
    rated_boardgames = serializers.IntegerField()
    categories = serializers.IntegerField()
    mechanics = serializers.IntegerField()
    designers = serializers.IntegerField()
    families = serializers.IntegerField()


class RankingsSerializer(serializers.Serializer):
    avg_ranked_rating = serializers.FloatField(allow_null=True)
    median_year = serializers.IntegerField(allow_null=True)


class StatsResponseSerializer(serializers.Serializer):
    totals = TotalsSerializer()
    rankings = RankingsSerializer()
    top_categories = TaxonomyStatSerializer(many=True)
    top_mechanics = TaxonomyStatSerializer(many=True)
    top_designers = TaxonomyStatSerializer(many=True)
    top_families = TaxonomyStatSerializer(many=True)
    games_by_decade = DecadeStatSerializer(many=True)


class GraphNodeSerializer(serializers.Serializer):
    id = serializers.CharField()
    label = serializers.CharField()
    bgg_id = serializers.IntegerField(required=False, allow_null=True)
    community = serializers.IntegerField(required=False, allow_null=True)
    degree = serializers.IntegerField(required=False)
    weighted_degree = serializers.IntegerField(required=False)
    is_bridge = serializers.BooleanField(required=False)
    game_count = serializers.IntegerField(required=False, allow_null=True)
    avg_rating = serializers.FloatField(required=False, allow_null=True)
    avg_rank = serializers.FloatField(required=False, allow_null=True)


class GraphEdgeSerializer(serializers.Serializer):
    source = serializers.CharField()
    target = serializers.CharField()
    weight = serializers.IntegerField()


class CommunitySerializer(serializers.Serializer):
    id = serializers.IntegerField()
    size = serializers.IntegerField()
    top_labels = serializers.ListField(child=serializers.CharField())


class HubSerializer(serializers.Serializer):
    node_id = serializers.CharField()
    label = serializers.CharField()
    community = serializers.IntegerField(allow_null=True)
    weighted_degree = serializers.IntegerField()
    degree = serializers.IntegerField()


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
    class Meta:
        model = models.HeterogeneousGraphData
        fields: ClassVar[list[str]] = [
            "created_at",
            "updated_at",
            "nodes",
            "edges",
            "meta",
        ]


class ImportSummarySerializer(serializers.Serializer):
    csv_file = serializers.CharField()
    total_rows = serializers.IntegerField()
    created = serializers.IntegerField()
    updated = serializers.IntegerField()
    skipped_unranked = serializers.IntegerField()
    skipped_malformed = serializers.IntegerField()
    duplicate_rows = serializers.IntegerField()
