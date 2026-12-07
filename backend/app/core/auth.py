"""Optional single-password protection for self-hosted deployments.

When `APP_PASSWORD` is set, every API route except health and auth needs a session
cookie. The cookie is an HMAC-signed expiry timestamp: stateless, no new dependency,
and changing the password (or `SECRET_KEY`) signs everyone out. Without `APP_PASSWORD`
the API stays open, which is what you want on localhost.
"""

from __future__ import annotations

import hashlib
import hmac
import time
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status

from app.core.config import Settings, get_settings

COOKIE_NAME = "ai_book_summary_vault_session"
SESSION_SECONDS = 30 * 24 * 3600


def _key(settings: Settings) -> bytes:
    secret = settings.secret_key or f"ai-book-summary-vault:{settings.app_password}"
    return hashlib.sha256(secret.encode()).digest()


def _sign(payload: str, settings: Settings) -> str:
    return hmac.new(_key(settings), payload.encode(), hashlib.sha256).hexdigest()


def create_session_token(settings: Settings, now: float | None = None) -> str:
    expires = int((now or time.time()) + SESSION_SECONDS)
    return f"{expires}.{_sign(str(expires), settings)}"


def is_valid_token(token: str | None, settings: Settings, now: float | None = None) -> bool:
    if not token or "." not in token:
        return False
    expires, signature = token.split(".", 1)
    if not expires.isdigit() or not hmac.compare_digest(signature, _sign(expires, settings)):
        return False
    return int(expires) > (now or time.time())


def password_matches(candidate: str, settings: Settings) -> bool:
    expected = settings.app_password or ""
    return bool(expected) and hmac.compare_digest(candidate.encode(), expected.encode())


def is_authenticated(request: Request, settings: Settings) -> bool:
    return not settings.auth_required or is_valid_token(request.cookies.get(COOKIE_NAME), settings)


def require_session(request: Request, settings: Annotated[Settings, Depends(get_settings)]) -> None:
    if not is_authenticated(request, settings):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sign in to continue.")


class LoginRateLimiter:
    """At most `limit` failed attempts per client per `window` seconds (in memory, single process)."""

    def __init__(self, limit: int = 5, window: float = 60.0) -> None:
        self.limit, self.window = limit, window
        self._failures: dict[str, list[float]] = {}

    def _recent(self, client: str, now: float) -> list[float]:
        recent = [t for t in self._failures.get(client, []) if now - t < self.window]
        self._failures[client] = recent
        return recent

    def blocked(self, client: str, now: float | None = None) -> bool:
        return len(self._recent(client, now or time.time())) >= self.limit

    def record_failure(self, client: str, now: float | None = None) -> None:
        now = now or time.time()
        self._recent(client, now).append(now)

    def reset(self, client: str) -> None:
        self._failures.pop(client, None)


login_limiter = LoginRateLimiter()
