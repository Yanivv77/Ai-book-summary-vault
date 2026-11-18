from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.routing import APIRoute

from app.api import api_router
from app.core.config import get_settings
from app.services import processing

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger(__name__)
# One line per HTTP request (model download, Claude) is noise in `docker compose logs`.
logging.getLogger("httpx").setLevel(logging.WARNING)


def _operation_id(route: APIRoute) -> str:
    """Use the route function name as operationId, e.g. `list_books` -> SDK `listBooks`."""
    return route.name


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    resumed = processing.resume_pending()
    if resumed:
        log.info("re-queued %d unfinished book(s)", resumed)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Book Summary Manager API",
        version="0.1.0",
        description="Personal library with BookAnalyzer's hybrid (TextRank + MMR) book summaries.",
        generate_unique_id_function=_operation_id,
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(api_router)
    return app


app = create_app()
