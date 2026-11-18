from fastapi import APIRouter, Depends

from app.core.auth import require_session

from . import auth, books, library

api_router = APIRouter(prefix="/api")
# Open: sign-in and the health check. Everything else needs a session when APP_PASSWORD is set.
api_router.include_router(auth.router)
api_router.include_router(library.public_router)
api_router.include_router(books.router, dependencies=[Depends(require_session)])
api_router.include_router(library.router, dependencies=[Depends(require_session)])

__all__ = ["api_router"]
