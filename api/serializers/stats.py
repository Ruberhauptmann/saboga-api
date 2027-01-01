from rest_framework import serializers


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
