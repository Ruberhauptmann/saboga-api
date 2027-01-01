"""Pytest bootstrap: configure Django so tests can import the app.

No database is needed for the smoke test; Django only connects lazily.
"""

import os

import django
from django.test.utils import setup_test_environment

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "saboga_project.settings")

django.setup()
setup_test_environment()
