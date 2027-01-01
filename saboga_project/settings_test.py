"""Settings for the test run (`manage.py test --settings=saboga_project.settings_test`).

Only the database is selected here: in-memory SQLite by default, so a plain
`just test` needs no docker. Set SABOGA_TEST_DB=<name> (e.g. from the
saboga-manage container) to run against the dockerized Postgres instead —
Django's test runner then creates and drops `test_<name>` automatically. Never
point this at a seeded dev database. See ADR 0011/0012.
"""

import os

from .settings import *  # noqa: F403

if os.environ.get("SABOGA_TEST_DB"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ["SABOGA_TEST_DB"],
            "USER": "postgres",
            "PASSWORD": os.environ["POSTGRES_PASSWORD"],
            "HOST": "saboga-database",
            "PORT": "5432",
        }
    }
else:
    DATABASES = {
        "default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}
    }
