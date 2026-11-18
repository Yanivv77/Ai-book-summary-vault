"""App password (APP_PASSWORD). No database needed: the app's lifespan is not started and
the protected route is rejected before it reaches the database."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core import auth
from app.core.config import Settings, get_settings
from app.main import create_app


def _client(password: str | None) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(app_password=password, secret_key=None)
    return TestClient(app)


@pytest.fixture(autouse=True)
def _fresh_limiter(monkeypatch):
    monkeypatch.setattr(auth, "login_limiter", auth.LoginRateLimiter())
    import app.api.auth as auth_api

    monkeypatch.setattr(auth_api, "login_limiter", auth.login_limiter)


def test_open_without_password():
    client = _client(None)
    assert client.get("/api/auth/session").json() == {"auth_required": False, "authenticated": True}


def test_protected_routes_need_a_session():
    client = _client("hunter2")
    assert client.get("/api/books").status_code == 401
    assert client.get("/api/stats").status_code == 401
    assert client.get("/api/health").status_code == 200  # stays open for uptime checks
    assert client.get("/api/auth/session").json() == {"auth_required": True, "authenticated": False}


def test_login_logout_flow():
    client = _client("hunter2")
    wrong = client.post("/api/auth/login", json={"password": "nope"})
    assert wrong.status_code == 401
    assert auth.COOKIE_NAME not in client.cookies

    ok = client.post("/api/auth/login", json={"password": "hunter2"})
    assert ok.status_code == 200
    cookie = ok.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert client.get("/api/auth/session").json()["authenticated"] is True

    client.post("/api/auth/logout")
    assert client.get("/api/auth/session").json()["authenticated"] is False


def test_login_is_rate_limited():
    client = _client("hunter2")
    for _ in range(5):
        assert client.post("/api/auth/login", json={"password": "x"}).status_code == 401
    assert client.post("/api/auth/login", json={"password": "hunter2"}).status_code == 429


def test_tokens_expire_and_are_bound_to_the_password():
    settings = Settings(app_password="a")
    token = auth.create_session_token(settings, now=1000)
    assert auth.is_valid_token(token, settings, now=1001)
    assert not auth.is_valid_token(token, settings, now=1000 + auth.SESSION_SECONDS + 1)
    assert not auth.is_valid_token(token, Settings(app_password="b"), now=1001)
    assert not auth.is_valid_token("123.forged", settings, now=1)
