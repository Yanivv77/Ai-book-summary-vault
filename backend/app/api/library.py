from __future__ import annotations

from fastapi import APIRouter

from app.core.config import get_settings
from app.core.db import SessionDep
from app.schemas import HealthStatus, LibraryStats, TagCount
from app.services import books

router = APIRouter(tags=["library"])
public_router = APIRouter(tags=["library"])


@router.get("/tags")
def list_tags(session: SessionDep) -> list[TagCount]:
    return books.list_tags(session)


@router.get("/stats")
def get_library_stats(session: SessionDep) -> LibraryStats:
    return books.library_stats(session)


@public_router.get("/health")
def health() -> HealthStatus:
    return HealthStatus(status="ok", ai_enabled=get_settings().ai_enabled)
