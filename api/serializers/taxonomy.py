from typing import ClassVar

from rest_framework import serializers

from .. import models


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
