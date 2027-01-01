"""Pytest bootstrap: configure Django so tests can import the app.

By default tests run against an in-memory SQLite database (the settings
point at the dockerized Postgres, which is not reachable from a plain host
test run). The app's migrations are database-agnostic and apply cleanly to
SQLite; CONN_MAX_AGE=None keeps the single in-memory connection alive across
requests.

Set SABOGA_TEST_DB=<name> to run against the dockerized Postgres instead
(e.g. from the saboga-manage container, with POSTGRES_PASSWORD set and a
scratch database name — never the seeded dev database).
"""

import os

import django
from django.conf import settings
from django.core.management import call_command
from django.test.utils import setup_test_environment

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "saboga_project.settings")

if os.environ.get("SABOGA_TEST_DB"):
    settings.DATABASES["default"] = {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ["SABOGA_TEST_DB"],
        "USER": "postgres",
        "PASSWORD": os.environ["POSTGRES_PASSWORD"],
        "HOST": "saboga-database",
        "PORT": "5432",
        "CONN_MAX_AGE": None,
    }
else:
    settings.DATABASES["default"] = {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
        "CONN_MAX_AGE": None,
    }

django.setup()
setup_test_environment()
call_command("migrate", run_syncdb=True, verbosity=0)
