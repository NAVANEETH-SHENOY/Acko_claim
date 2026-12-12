"""Shared fixtures: isolated database per test session.

We point config.DATABASE_URL at a temp file DB before importing the app,
so tests never touch the real claimdesk.db.
"""
import os
import tempfile

import pytest

_tmp = tempfile.mkdtemp(prefix="claimdesk_test_")
_test_db = os.path.join(_tmp, "test.db")

os.environ["CLAIMDESK_TEST_DB"] = _test_db

# config reads the env override at import time
import app.config as config  # noqa: E402

config.DATABASE_PATH = _test_db
config.DATABASE_URL = f"sqlite:///{_test_db}"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import create_app  # noqa: E402
from app.seed import reset_database  # noqa: E402


@pytest.fixture(scope="session")
def client():
    app = create_app()
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def reset(client):
    """Reset to seed data before each test that needs it."""
    resp = client.post("/api/admin/reset")
    assert resp.status_code == 200 and resp.json() == {"ok": True}
    return client
