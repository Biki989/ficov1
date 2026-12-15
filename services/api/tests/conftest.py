"""Shared pytest fixtures. Each test run uses a fresh temporary SQLite DB."""
import os
import tempfile

import pytest

_tmp = tempfile.mkdtemp(prefix="fico-test-")
os.environ["FICO_DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["FICO_ENVIRONMENT"] = "test"
os.environ["FICO_AUTO_CREATE_TABLES"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from app.db import create_all, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.db import SessionLocal  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _fresh_db():
    create_all()
    yield


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def db():
    s = SessionLocal()
    try:
        yield s
    finally:
        s.close()


@pytest.fixture
def auth(client):
    """Login helper returning token-getter for demo users created per test."""
    created: dict[str, str] = {}

    def _login(email: str, password: str) -> str:
        if email in created:
            return created[email]
        resp = client.post("/api/v1/auth/login",
                           json={"email": email, "password": password})
        assert resp.status_code == 200, resp.text
        token = resp.json()["access_token"]
        created[email] = token
        return token

    return _login


def auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}
