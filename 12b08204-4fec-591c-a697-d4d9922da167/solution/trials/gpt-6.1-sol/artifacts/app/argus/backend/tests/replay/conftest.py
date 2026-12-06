from __future__ import annotations
"Local conftest for the replay tests.\n\nThe parent ``conftest.py`` has a session-scope autouse fixture that boots a\nScyllaDB Docker container before any test in ``argus/backend/tests`` runs.\nThe replay-service tests are pure unit tests that don't touch the database,\nso override the heavyweight fixtures with no-ops here. This lets developers\niterate on the replay logic with ``pytest argus/backend/tests/replay`` and\nno Docker daemon.\n"
from fastapi import FastAPI, Request
from starlette.testclient import TestClient
from starlette.responses import Response
from argus.backend.util.config import Config
from argus.backend.tests._support import test_request, cookie_session
import pytest

@pytest.fixture(scope='session')
def argus_db():
    yield None

@pytest.fixture(scope='session')
def argus_app():
    yield None

@pytest.fixture(scope='session', autouse=True)
def app_context(argus_db, argus_app):
    yield
