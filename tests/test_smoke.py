"""Smoke test proving the Django test harness works end to end."""

import json

from django.test import SimpleTestCase


class ApiRootSmokeTest(SimpleTestCase):
    def test_api_root_links_all_resources(self) -> None:
        # FORCE_SCRIPT_NAME="/api" is prepended by Django, so request the bare path.
        response = self.client.get("/")
        assert response.status_code == 200
        links = json.loads(response.content)
        # "similar" is absent: its URL needs a graph_type, so reverse() fails and
        # the root view skips it.
        assert {
            "boardgames",
            "categories",
            "designers",
            "families",
            "mechanics",
            "search",
            "stats",
            "graphs",
            "boardgames-import",
        } <= links.keys()
