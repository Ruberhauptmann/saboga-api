from typing import ClassVar

from rest_framework import serializers

from . import models


class CategoryListSerializer(serializers.ModelSerializer):
    class Meta:
        model = models.Category
        fields: ClassVar[list[str]] = ["id", "name", "bgg_id", "type"]


class DesignerListSerializer(serializers.ModelSerializer):
    class Meta:
        model = models.Category
        fields: ClassVar[list[str]] = ["id", "name", "bgg_id", "type"]


class FamilyListSerializer(serializers.ModelSerializer):
    class Meta:
        model = models.Family
        fields: ClassVar[list[str]] = ["id", "name", "bgg_id", "type"]


class MechanicListSerializer(serializers.ModelSerializer):
    class Meta:
        model = models.Mechanic
        fields: ClassVar[list[str]] = ["id", "name", "bgg_id", "type"]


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
