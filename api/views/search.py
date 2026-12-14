from django.db.models import Q
from drf_spectacular.utils import extend_schema
from rest_framework.views import APIView
from rest_framework.response import Response

from .. import models, serializers

SEARCH_MODELS = [
    ("boardgame", models.Boardgame, serializers.BoardgameListSerializer),
    ("category", models.Category, serializers.CategoryListSerializer),
    ("designer", models.Designer, serializers.DesignerListSerializer),
    ("family", models.Family, serializers.FamilyListSerializer),
    ("mechanic", models.Mechanic, serializers.MechanicListSerializer),
]


class SearchView(APIView):
    """Global search across boardgames and all taxonomies.

    Starts-with matches rank ahead of substring matches.
    """

    @extend_schema(
        parameters=[
            {
                "name": "query",
                "in": "query",
                "schema": {"type": "string"},
                "required": False,
            },
        ],
        responses=serializers.SearchResultSerializer(many=True),
    )
    def get(self, request):
        query = request.query_params.get("query", "").strip()
        if not query:
            return Response({})

        results = []
        for type_name, model, serializer in SEARCH_MODELS:
            matches = list(
                model.objects.filter(
                    Q(name__istartswith=query) | Q(name__icontains=query)
                ).order_by("bgg_rank" if type_name == "boardgame" else "name")[:10]
            )
            # starts-with matches first, then the rest alphabetically/by rank
            matches.sort(
                key=lambda obj: (not obj.name.lower().startswith(query.lower()),)
            )
            results.extend(
                {"type": type_name, "data": serializer(item).data} for item in matches
            )

        serializer = serializers.SearchResultSerializer(results, many=True)
        return Response(serializer.data)
