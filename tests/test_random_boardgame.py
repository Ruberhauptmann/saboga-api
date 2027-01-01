"""Tests for GET /boardgames/random/ — one random game from the filtered set."""

import json

import pytest
from rest_framework.test import APIClient

from api import models


@pytest.fixture(autouse=True)
def clean_db():
    models.Boardgame.objects.all().delete()
    yield
    models.Boardgame.objects.all().delete()


def _make_game(bgg_id: int, name: str, **kwargs) -> models.Boardgame:
    return models.Boardgame.objects.create(bgg_id=bgg_id, name=name, **kwargs)


def test_random_returns_one_of_the_games() -> None:
    ids = {1, 2, 3}
    for bgg_id in ids:
        _make_game(bgg_id, f"Game {bgg_id}", bgg_rank=bgg_id)

    response = APIClient().get("/boardgames/random/")

    assert response.status_code == 200
    body = json.loads(response.content)
    assert body["bgg_id"] in ids
    assert body["name"] == f"Game {body['bgg_id']}"
    assert body["bgg_rank"] == body["bgg_id"]


def test_random_respects_players_filter() -> None:
    # Only this game supports 6 players.
    _make_game(10, "Big Game", minplayers=4, maxplayers=6)
    _make_game(11, "Small Game", minplayers=2, maxplayers=4)

    response = APIClient().get("/boardgames/random/?players=6")

    assert response.status_code == 200
    assert json.loads(response.content)["bgg_id"] == 10


def test_random_respects_rating_filter() -> None:
    _make_game(20, "Rated", bgg_average_rating=8.0)
    _make_game(21, "Unrated", bgg_average_rating=5.0)

    response = APIClient().get("/boardgames/random/?rating_gte=7")

    assert response.status_code == 200
    assert json.loads(response.content)["bgg_id"] == 20


def test_random_404_when_no_game_matches() -> None:
    _make_game(30, "Small Game", minplayers=2, maxplayers=4)

    response = APIClient().get("/boardgames/random/?players=99")

    assert response.status_code == 404
    assert "detail" in json.loads(response.content)


def test_random_404_when_catalog_empty() -> None:
    response = APIClient().get("/boardgames/random/")

    assert response.status_code == 404
