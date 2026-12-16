from django.urls import NoReverseMatch, path, include
from rest_framework import routers
from rest_framework.reverse import reverse

from typing import ClassVar

from .views import (
    BoardgameViewSet,
    BggRanksImportView,
    CategoryViewSet,
    DesignerViewSet,
    FamilyViewSet,
    GraphCommunityView,
    GraphDetailView,
    GraphEgoView,
    GraphListView,
    GraphPathView,
    GraphSimilarityView,
    MechanicViewSet,
    SearchView,
    StatsView,
)


class SabogaAPIRootView(routers.APIRootView):
    """API root that also links the endpoints living outside the router."""

    extra_links: ClassVar[dict[str, str]] = {
        "search": "global-search",
        "stats": "global-stats",
        "graphs": "graph-list",
        "similar": "graph-similar",
        "boardgames-import": "bgg-ranks-import",
    }

    def get(self, request, *args, **kwargs):
        response = super().get(request, *args, **kwargs)
        namespace = request.resolver_match.namespace
        for key, url_name in self.extra_links.items():
            if namespace:
                url_name = namespace + ":" + url_name
            try:
                response.data[key] = reverse(
                    url_name,
                    args=args,
                    kwargs=kwargs,
                    request=request,
                    format=kwargs.get("format"),
                )
            except NoReverseMatch:
                continue
        return response


class SabogaRouter(routers.DefaultRouter):
    APIRootView = SabogaAPIRootView


router = SabogaRouter()
router.register("boardgames", BoardgameViewSet, basename="boardgame")
router.register("categories", CategoryViewSet, basename="category")
router.register("designers", DesignerViewSet, basename="designer")
router.register("families", FamilyViewSet, basename="family")
router.register("mechanics", MechanicViewSet, basename="mechanic")

urlpatterns = [
    path("boardgames/import/", BggRanksImportView.as_view(), name="bgg-ranks-import"),
    path("", include(router.urls)),
    path("search/", SearchView.as_view(), name="global-search"),
    path("stats/", StatsView.as_view(), name="global-stats"),
    path("graphs/", GraphListView.as_view(), name="graph-list"),
    path(
        "graphs/<str:graph_type>/communities/<int:community_id>/",
        GraphCommunityView.as_view(),
        name="graph-community",
    ),
    path("graphs/<str:graph_type>/path/", GraphPathView.as_view(), name="graph-path"),
    path(
        "graphs/<str:graph_type>/similar/",
        GraphSimilarityView.as_view(),
        name="graph-similar",
    ),
    path("graphs/<str:graph_type>/ego/", GraphEgoView.as_view(), name="graph-ego"),
    path("graphs/<str:graph_type>/", GraphDetailView.as_view(), name="graph-detail"),
]
