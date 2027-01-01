from typing import ClassVar

from django.db import models


class BaseModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Category(BaseModel):
    name = models.CharField(max_length=255)
    bgg_id = models.IntegerField(unique=True, db_index=True)
    type = models.CharField(max_length=50, default="category")

    class Meta:
        db_table = "categories"

    def __str__(self) -> str:  # pragma: no cover - simple repr
        return self.name


class Designer(BaseModel):
    name = models.CharField(max_length=255)
    bgg_id = models.IntegerField(unique=True, db_index=True)
    type = models.CharField(max_length=50, default="designer")

    class Meta:
        db_table = "designers"

    def __str__(self) -> str:  # pragma: no cover
        return self.name


class Family(BaseModel):
    name = models.CharField(max_length=255)
    bgg_id = models.IntegerField(unique=True, db_index=True)
    type = models.CharField(max_length=50, default="family")

    class Meta:
        db_table = "families"

    def __str__(self) -> str:  # pragma: no cover
        return self.name


class Mechanic(BaseModel):
    name = models.CharField(max_length=255)
    bgg_id = models.IntegerField(unique=True, db_index=True)
    type = models.CharField(max_length=50, default="mechanic")

    class Meta:
        db_table = "mechanics"

    def __str__(self) -> str:  # pragma: no cover
        return self.name


class Boardgame(BaseModel):
    bgg_id = models.IntegerField(unique=True, db_index=True)
    bgg_rank = models.IntegerField(null=True, db_index=True)

    name = models.CharField(max_length=1024, default="")
    bgg_geek_rating = models.FloatField(null=True, blank=True)
    bgg_average_rating = models.FloatField(null=True, blank=True)

    description = models.TextField(blank=True, default="")
    image = models.ImageField(blank=True, null=True)
    thumbnail = models.ImageField(blank=True, null=True)

    year_published = models.IntegerField(null=True, blank=True)
    minplayers = models.IntegerField(null=True, blank=True)
    maxplayers = models.IntegerField(null=True, blank=True)
    playingtime = models.IntegerField(null=True, blank=True)
    minplaytime = models.IntegerField(null=True, blank=True)
    maxplaytime = models.IntegerField(null=True, blank=True)

    type = models.CharField(max_length=50, default="boardgame")

    categories = models.ManyToManyField(Category, related_name="boardgames", blank=True)
    families = models.ManyToManyField(Family, related_name="boardgames", blank=True)
    mechanics = models.ManyToManyField(Mechanic, related_name="boardgames", blank=True)
    designers = models.ManyToManyField(Designer, related_name="boardgames", blank=True)

    class Meta:
        db_table = "boardgames"

    def __str__(self) -> str:  # pragma: no cover
        return self.name


class RankHistory(BaseModel):
    """One rank/rating snapshot per boardgame and sync day.

    Rows are written by the XML API sync (api.uploads.bgg_xml) so the
    historical rating and rank data survives between syncs, unlike the
    current-state fields on Boardgame which are overwritten each time.
    """

    boardgame = models.ForeignKey(
        Boardgame, on_delete=models.CASCADE, related_name="rank_history"
    )
    boardgame_id: int  # FK column attribute, declared for the type checker
    date = models.DateField(db_index=True)
    bgg_rank = models.IntegerField(null=True, blank=True)
    bgg_average_rating = models.FloatField(null=True, blank=True)
    bgg_geek_rating = models.FloatField(null=True, blank=True)
    usersrated = models.IntegerField(null=True, blank=True)

    class Meta:
        db_table = "rank_history"
        constraints: ClassVar = [
            models.UniqueConstraint(
                fields=("boardgame", "date"), name="uniq_rankhistory_boardgame_date"
            )
        ]
        ordering: ClassVar = ["date"]

    def __str__(self) -> str:
        return f"{self.boardgame_id} @ {self.date}"


class BoardgameNetwork(BaseModel):
    nodes = models.JSONField()
    edges = models.JSONField()

    class Meta:
        db_table = "boardgame_network"

    def __str__(self):
        return f"BoardgameNetwork created at {self.created_at}"


class CategoryNetwork(BaseModel):
    nodes = models.JSONField()
    edges = models.JSONField()

    class Meta:
        db_table = "category_network"

    def __str__(self):
        return f"CategoryNetwork created at {self.created_at}"


class DesignerNetwork(BaseModel):
    nodes = models.JSONField()
    edges = models.JSONField()

    class Meta:
        db_table = "designer_network"

    def __str__(self):
        return f"DesignerNetwork created at {self.created_at}"


class FamilyNetwork(BaseModel):
    nodes = models.JSONField()
    edges = models.JSONField()

    class Meta:
        db_table = "family_network"

    def __str__(self):
        return f"FamilyNetwork created at {self.created_at}"


class MechanicNetwork(BaseModel):
    nodes = models.JSONField()
    edges = models.JSONField()

    class Meta:
        db_table = "mechanic_network"

    def __str__(self):
        return f"MechanicNetwork created at {self.created_at}"


class HeterogeneousGraphData(BaseModel):
    created_at = models.DateTimeField(db_index=True)
    updated_at = models.DateTimeField(null=True, blank=True)
    nodes = models.JSONField()
    edges = models.JSONField()
    meta = models.JSONField(default=dict)
    # node2vec vectors + 2D taste-map coords, nullable: snapshots built
    # before embeddings existed (or where computation failed) fall back
    # to IDF-weighted Jaccard similarity.
    embeddings = models.JSONField(null=True, blank=True)

    class Meta:
        db_table = "heterogeneous_graph"

    def __str__(self):
        return f"HeterogeneousGraphData created at {self.created_at}"


class ProjectedGraphData(BaseModel):
    graph_type = models.CharField(max_length=255, db_index=True)
    created_at = models.DateTimeField(db_index=True)
    updated_at = models.DateTimeField(null=True, blank=True)
    nodes = models.JSONField()
    edges = models.JSONField()
    meta = models.JSONField(default=dict)

    class Meta:
        db_table = "projected_graphs"

    def __str__(self):
        return f"{self.graph_type}"
