from django.urls import path, include
from rest_framework.routers import DefaultRouter

from .views import (
    BoardgameViewSet,
    BggRanksImportView,
    CategoryViewSet,
    DesignerViewSet,
    FamilyViewSet,
    GraphDetailView,
    GraphListView,
    MechanicViewSet,
    SearchView,
    StatsView,
)

router = DefaultRouter()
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
    path("graphs/<str:graph_type>/", GraphDetailView.as_view(), name="graph-detail"),
]
