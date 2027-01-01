from typing import ClassVar

from rest_framework import serializers

from .. import models
from .taxonomy import (
    CategoryListSerializer,
    DesignerListSerializer,
    FamilyListSerializer,
    MechanicListSerializer,
)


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


class RankSnapshotSerializer(serializers.ModelSerializer):
    class Meta:
        model = models.RankHistory
        fields: ClassVar[list[str]] = [
            "date",
            "bgg_rank",
            "bgg_average_rating",
            "bgg_geek_rating",
            "usersrated",
        ]


class BoardgameDetailSerializer(BoardgameListSerializer):
    rank_trend = serializers.SerializerMethodField()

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
            "rank_trend",
        ]

    def get_rank_trend(self, obj) -> list[dict]:
        """The last 30 rank/rating snapshots, oldest first (sparkline data)."""
        snapshots = obj.rank_history.order_by("-date").values(
            "date",
            "bgg_rank",
            "bgg_average_rating",
            "bgg_geek_rating",
            "usersrated",
        )[:30]
        return list(reversed(list(snapshots)))


class MoverSerializer(serializers.Serializer):
    bgg_id = serializers.IntegerField()
    name = serializers.CharField()
    thumbnail = serializers.ImageField(default=None)
    bgg_rank = serializers.IntegerField(allow_null=True)
    previous_rank = serializers.IntegerField(allow_null=True)
    rank_change = serializers.IntegerField()
    bgg_average_rating = serializers.FloatField(allow_null=True)
    previous_rating = serializers.FloatField(allow_null=True)
    rating_change = serializers.SerializerMethodField()

    def get_rating_change(self, obj) -> float | None:
        if obj.current_rating is None or obj.previous_rating is None:
            return None
        return round(obj.current_rating - obj.previous_rating, 3)


class MoversResponseSerializer(serializers.Serializer):
    window_days = serializers.IntegerField()
    latest_date = serializers.DateField(allow_null=True)
    baseline_date = serializers.DateField(allow_null=True)
    gainers = MoverSerializer(many=True)
    losers = MoverSerializer(many=True)


class ImportSummarySerializer(serializers.Serializer):
    csv_file = serializers.CharField()
    total_rows = serializers.IntegerField()
    created = serializers.IntegerField()
    updated = serializers.IntegerField()
    skipped_unranked = serializers.IntegerField()
    skipped_malformed = serializers.IntegerField()
    duplicate_rows = serializers.IntegerField()
