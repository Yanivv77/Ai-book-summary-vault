from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from app.core.auth import (
    COOKIE_NAME,
    SESSION_SECONDS,
    create_session_token,
    is_authenticated,
    login_limiter,
    password_matches,
)
from app.core.config import Settings, get_settings
from app.schemas import LoginRequest, SessionStatus

router = APIRouter(prefix="/auth", tags=["auth"])
SettingsDep = Annotated[Settings, Depends(get_settings)]


def _client(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    return forwarded.split(",")[0].strip() or (request.client.host if request.client else "unknown")


def _is_https(request: Request) -> bool:
    return request.headers.get("x-forwarded-proto", request.url.scheme) == "https"


@router.get("/session")
def get_session(request: Request, settings: SettingsDep) -> SessionStatus:
    return SessionStatus(auth_required=settings.auth_required, authenticated=is_authenticated(request, settings))


@router.post("/login", responses={401: {"description": "Wrong password"}, 429: {"description": "Too many tries"}})
def login(body: LoginRequest, request: Request, response: Response, settings: SettingsDep) -> SessionStatus:
    if not settings.auth_required:
        return SessionStatus(auth_required=False, authenticated=True)
    client = _client(request)
    if login_limiter.blocked(client):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many attempts. Wait a minute and try again.")
    if not password_matches(body.password, settings):
        login_limiter.record_failure(client)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong password.")
    login_limiter.reset(client)
    response.set_cookie(
        COOKIE_NAME,
        create_session_token(settings),
        max_age=SESSION_SECONDS,
        httponly=True,
        samesite="lax",
        secure=_is_https(request),
        path="/",
    )
    return SessionStatus(auth_required=True, authenticated=True)


@router.post("/logout")
def logout(response: Response, settings: SettingsDep) -> SessionStatus:
    response.delete_cookie(COOKIE_NAME, path="/")
    return SessionStatus(auth_required=settings.auth_required, authenticated=not settings.auth_required)
