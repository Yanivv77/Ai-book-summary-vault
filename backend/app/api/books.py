from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, File, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse

from app.core.db import SessionDep
from app.models import FileFormat, ProcessingStatus, ReadingStatus
from app.schemas import BookDetail, BookPage, BookSort, BookUpdate, DuplicateBook
from app.services import books, export, processing
from app.services.export import SummaryVariant
from app.services.storage import UploadTooLargeError

router = APIRouter(prefix="/books", tags=["books"])

NOT_FOUND = {404: {"description": "Book not found"}}


def _get_or_404(session: SessionDep, book_id: uuid.UUID):
    try:
        return books.get_book(session, book_id)
    except books.BookNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Book not found") from exc


@router.get("")
def list_books(
    session: SessionDep,
    q: Annotated[str | None, Query(max_length=200, description="Full-text search")] = None,
    reading_status: ReadingStatus | None = None,
    tag: str | None = None,
    sort: BookSort = BookSort.recent,
    limit: Annotated[int, Query(ge=1, le=200)] = 60,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> BookPage:
    q = q.strip() if q else None
    if q and sort == BookSort.recent:
        sort = BookSort.relevance
    return books.list_books(
        session, q=q or None, reading_status=reading_status, tag=tag, sort=sort, limit=limit, offset=offset
    )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=BookDetail,
    responses={
        400: {"description": "Unsupported file"},
        409: {"model": DuplicateBook, "description": "The same file is already in the library"},
        413: {"description": "File too large"},
    },
)
def upload_book(
    session: SessionDep, file: Annotated[UploadFile, File(description="PDF or EPUB")]
) -> BookDetail | JSONResponse:
    """Store the file and queue it for analysis. Poll the book until `processing_status` is `ready`."""
    try:
        book = books.create_book(session, file.filename or "upload", file.file)
    except books.UnsupportedFileError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    except UploadTooLargeError as exc:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, str(exc)) from exc
    except books.DuplicateBookError as exc:
        body = DuplicateBook(detail=str(exc), book_id=exc.existing.id, title=exc.existing.title)
        return JSONResponse(status_code=status.HTTP_409_CONFLICT, content=body.model_dump(mode="json"))
    processing.enqueue(book.id)
    return books.to_detail(books.get_book(session, book.id))


@router.get("/{book_id}", responses=NOT_FOUND)
def get_book(session: SessionDep, book_id: uuid.UUID) -> BookDetail:
    return books.to_detail(_get_or_404(session, book_id))


@router.patch("/{book_id}", responses=NOT_FOUND)
def update_book(session: SessionDep, book_id: uuid.UUID, patch: BookUpdate) -> BookDetail:
    _get_or_404(session, book_id)
    return books.to_detail(books.update_book(session, book_id, patch))


@router.delete("/{book_id}", status_code=status.HTTP_204_NO_CONTENT, responses=NOT_FOUND)
def delete_book(session: SessionDep, book_id: uuid.UUID) -> Response:
    _get_or_404(session, book_id)
    books.delete_book(session, book_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{book_id}/reprocess", responses={**NOT_FOUND, 409: {"description": "Already processing"}})
def reprocess_book(session: SessionDep, book_id: uuid.UUID) -> BookDetail:
    book = _get_or_404(session, book_id)
    if book.processing_status in (ProcessingStatus.queued, ProcessingStatus.processing):
        raise HTTPException(status.HTTP_409_CONFLICT, "Book is already being processed")
    book = books.mark_queued(session, book_id)
    processing.enqueue(book_id)
    return books.to_detail(book)


@router.get(
    "/{book_id}/export",
    response_class=PlainTextResponse,
    responses={
        **NOT_FOUND,
        409: {"description": "Book is not summarized yet"},
        200: {"content": {"text/markdown": {}}},
    },
)
def export_book_summary(
    session: SessionDep, book_id: uuid.UUID, variant: SummaryVariant = SummaryVariant.auto
) -> PlainTextResponse:
    """The summary, key ideas, keywords and chapter summaries as a Markdown file."""
    book = _get_or_404(session, book_id)
    if book.processing_status != ProcessingStatus.ready:
        raise HTTPException(status.HTTP_409_CONFLICT, "This book has not been summarized yet")
    return PlainTextResponse(
        export.to_markdown(book, variant),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{export.filename_for(book)}"'},
    )


@router.get(
    "/{book_id}/file",
    response_class=FileResponse,
    responses={**NOT_FOUND, 200: {"content": {"application/pdf": {}, "application/epub+zip": {}}}},
)
def download_book_file(session: SessionDep, book_id: uuid.UUID) -> FileResponse:
    book = _get_or_404(session, book_id)
    path = books.file_path(book)
    if not path.exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "File is missing from storage")
    media = "application/pdf" if book.file_format == FileFormat.pdf else "application/epub+zip"
    return FileResponse(path, media_type=media, filename=book.original_filename, content_disposition_type="inline")
