from fastapi import APIRouter

from . import books, library

api_router = APIRouter(prefix="/api")
api_router.include_router(books.router)
api_router.include_router(library.router)

__all__ = ["api_router"]
