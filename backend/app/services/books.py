"""Library operations: create, list/search, update, delete, tags, stats."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import BinaryIO

from pydantic import BaseModel
from sqlalchemy import case, func, or_, text
from sqlalchemy.orm import selectinload
from sqlmodel import Session, col, select

from app.core.config import get_settings
from app.models import Book, BookTag, FileFormat, ProcessingStatus, ReadingStatus, Tag, utcnow
from app.schemas import BookDetail, BookListItem, BookPage, BookSort, BookUpdate, LibraryStats, TagCount

from . import storage

PREVIEW_CHARS = 280
SEARCH_CONFIG = "english"


class BookNotFoundError(LookupError):
    pass


class UnsupportedFileError(ValueError):
    pass


class DuplicateBookError(ValueError):
    """The exact same file (by SHA-256) is already in the library."""

    def __init__(self, existing: Book) -> None:
        super().__init__(f"“{existing.title}” is already in your library.")
        self.existing = existing


# --------------------------------------------------------------------- mapping
def _preview(book: Book) -> str | None:
    text_ = book.ai_summary or book.summary_extractive
    if not text_:
        return None
    flat = " ".join(text_.split())
    return flat if len(flat) <= PREVIEW_CHARS else flat[:PREVIEW_CHARS].rsplit(" ", 1)[0] + "…"


def _fields(book: Book, schema: type[BaseModel], exclude: set[str]) -> dict[str, object]:
    return {name: getattr(book, name) for name in schema.model_fields if name not in exclude}


def to_list_item(book: Book, snippet: str | None = None) -> BookListItem:
    return BookListItem.model_validate(
        {
            **_fields(book, BookListItem, exclude={"tags", "keywords", "summary_preview", "match_snippet"}),
            "tags": sorted(t.name for t in book.tags),
            "keywords": book.keywords[:6],
            "summary_preview": _preview(book),
            "match_snippet": snippet,
        }
    )


def to_detail(book: Book) -> BookDetail:
    return BookDetail.model_validate(
        {
            **_fields(book, BookDetail, exclude={"tags", "chapters"}),
            "tags": sorted(t.name for t in book.tags),
            "chapters": book.chapters,
        }
    )


# ---------------------------------------------------------------------- create
def title_from_filename(filename: str) -> str:
    """Placeholder title until the file's own metadata is read."""
    stem = Path(filename).stem.replace("_", " ").replace("-", " ")
    return " ".join(stem.split())[:300] or "Untitled"


def create_book(session: Session, filename: str, stream: BinaryIO) -> Book:
    ext = Path(filename).suffix.lower().lstrip(".")
    if ext not in {f.value for f in FileFormat}:
        raise UnsupportedFileError("Only PDF and EPUB files are supported.")

    book_id = uuid.uuid4()
    dest = storage.book_path(book_id, ext)
    size, sha = storage.save_stream(stream, dest, get_settings().max_upload_mb * 1024 * 1024)

    existing = session.exec(select(Book).where(Book.file_sha256 == sha)).first()
    if existing is not None:
        storage.delete_file(dest)
        raise DuplicateBookError(existing)

    book = Book(
        id=book_id,
        title=title_from_filename(filename),
        original_filename=Path(filename).name[:300],
        file_format=FileFormat(ext),
        file_size=size,
        file_sha256=sha,
    )
    session.add(book)
    session.commit()
    session.refresh(book)
    refresh_search_vector(session, book.id)
    return book


def file_path(book: Book) -> Path:
    return storage.book_path(book.id, str(book.file_format))


# ------------------------------------------------------------------------ read
def get_book(session: Session, book_id: uuid.UUID) -> Book:
    book = session.exec(
        select(Book).where(Book.id == book_id).options(selectinload(Book.tags), selectinload(Book.chapters))  # type: ignore[arg-type]
    ).first()
    if book is None:
        raise BookNotFoundError(str(book_id))
    return book


def list_books(
    session: Session,
    *,
    q: str | None = None,
    reading_status: ReadingStatus | None = None,
    tag: str | None = None,
    sort: BookSort = BookSort.recent,
    limit: int = 50,
    offset: int = 0,
) -> BookPage:
    stmt = select(Book).options(selectinload(Book.tags))  # type: ignore[arg-type]
    count_stmt = select(func.count()).select_from(Book)

    filters = []
    if reading_status:
        filters.append(col(Book.reading_status) == reading_status)
    if tag:
        filters.append(
            col(Book.id).in_(
                select(BookTag.book_id).join(Tag, col(Tag.id) == col(BookTag.tag_id)).where(Tag.name == tag.lower())
            )
        )

    query = func.websearch_to_tsquery(SEARCH_CONFIG, q) if q else None
    rank = None
    snippet = None
    if q and query is not None:
        like = f"%{q.strip()}%"
        filters.append(
            or_(
                col(Book.search_vector).op("@@")(query),
                col(Book.title).ilike(like),
                col(Book.author).ilike(like),
            )
        )
        rank = func.ts_rank_cd(col(Book.search_vector), query) + case((col(Book.title).ilike(like), 1.0), else_=0.0)
        snippet = func.ts_headline(
            SEARCH_CONFIG,
            func.coalesce(col(Book.ai_summary), col(Book.summary_extractive), ""),
            query,
            "StartSel=[[, StopSel=]], MaxWords=28, MinWords=10, MaxFragments=1",
        )

    for f in filters:
        stmt = stmt.where(f)
        count_stmt = count_stmt.where(f)

    if sort == BookSort.relevance and rank is not None:
        stmt = stmt.order_by(rank.desc(), col(Book.created_at).desc())
    elif sort == BookSort.title:
        stmt = stmt.order_by(func.lower(col(Book.title)))
    elif sort == BookSort.rating:
        stmt = stmt.order_by(col(Book.rating).desc().nulls_last(), col(Book.created_at).desc())
    else:
        stmt = stmt.order_by(col(Book.created_at).desc())

    total = session.exec(count_stmt).one()

    if snippet is not None:
        rows = session.execute(stmt.add_columns(snippet).limit(limit).offset(offset)).all()
        items = [to_list_item(book, _clean_snippet(snip)) for book, snip in rows]
    else:
        items = [to_list_item(book) for book in session.exec(stmt.limit(limit).offset(offset)).all()]
    return BookPage(items=items, total=total)


def _clean_snippet(snippet: str | None) -> str | None:
    if not snippet or "[[" not in snippet:
        return None  # matched on title/author only: the card already shows it
    return " ".join(snippet.split())


# ---------------------------------------------------------------------- update
def update_book(session: Session, book_id: uuid.UUID, patch: BookUpdate) -> Book:
    book = get_book(session, book_id)
    data = patch.model_dump(exclude_unset=True)
    tags = data.pop("tags", None)
    for field, value in data.items():
        if field in {"title", "reading_status"} and value is None:
            continue  # not nullable
        setattr(book, field, value)
    if tags is not None:
        book.tags = _get_or_create_tags(session, tags)
    book.updated_at = utcnow()
    session.add(book)
    session.commit()
    refresh_search_vector(session, book.id)
    _delete_orphan_tags(session)
    return get_book(session, book_id)


def _get_or_create_tags(session: Session, names: list[str]) -> list[Tag]:
    existing = {t.name: t for t in session.exec(select(Tag).where(col(Tag.name).in_(names))).all()}
    tags = []
    for name in names:
        tag = existing.get(name)
        if tag is None:
            tag = Tag(name=name)
            session.add(tag)
        tags.append(tag)
    return tags


def _delete_orphan_tags(session: Session) -> None:
    session.execute(text("DELETE FROM tags WHERE id NOT IN (SELECT tag_id FROM book_tags)"))
    session.commit()


def mark_queued(session: Session, book_id: uuid.UUID) -> Book:
    book = get_book(session, book_id)
    book.processing_status = ProcessingStatus.queued
    book.processing_error = None
    book.processing_started_at = None
    book.updated_at = utcnow()
    session.add(book)
    session.commit()
    return get_book(session, book_id)


# ---------------------------------------------------------------------- delete
def delete_book(session: Session, book_id: uuid.UUID) -> None:
    book = get_book(session, book_id)
    path = file_path(book)
    session.delete(book)
    session.commit()
    _delete_orphan_tags(session)
    storage.delete_file(path)


# ------------------------------------------------------------- tags and stats
def list_tags(session: Session) -> list[TagCount]:
    rows = session.exec(
        select(Tag.name, func.count(col(BookTag.book_id)))
        .join(BookTag, col(BookTag.tag_id) == col(Tag.id))
        .group_by(col(Tag.name))
        .order_by(func.count(col(BookTag.book_id)).desc(), col(Tag.name))
    ).all()
    return [TagCount(name=name, count=count) for name, count in rows]


def library_stats(session: Session) -> LibraryStats:
    def count_where(*conds) -> int:
        stmt = select(func.count()).select_from(Book)
        for c in conds:
            stmt = stmt.where(c)
        return session.exec(stmt).one()

    return LibraryStats(
        total=count_where(),
        want_to_read=count_where(col(Book.reading_status) == ReadingStatus.want_to_read),
        reading=count_where(col(Book.reading_status) == ReadingStatus.reading),
        finished=count_where(col(Book.reading_status) == ReadingStatus.finished),
        processing=count_where(col(Book.processing_status).in_([ProcessingStatus.queued, ProcessingStatus.processing])),
        failed=count_where(col(Book.processing_status) == ProcessingStatus.failed),
    )


# ---------------------------------------------------------------------- search
_SEARCH_SQL = text(
    """
    UPDATE books b SET search_vector =
        setweight(to_tsvector('english', coalesce(b.title, '')), 'A') ||
        setweight(to_tsvector('english', coalesce(b.author, '')), 'A') ||
        setweight(to_tsvector('english', coalesce((
            SELECT string_agg(t.name, ' ') FROM tags t JOIN book_tags bt ON bt.tag_id = t.id
            WHERE bt.book_id = b.id), '')), 'B') ||
        setweight(to_tsvector('english',
            coalesce(b.ai_summary, '') || ' ' || coalesce(b.summary_extractive, '') || ' ' ||
            coalesce((SELECT string_agg(k, ' ') FROM jsonb_array_elements_text(b.keywords) k), '')), 'C') ||
        setweight(to_tsvector('english', coalesce((
            SELECT string_agg(c.title || ' ' || coalesce(c.ai_summary, c.summary_extractive), ' ')
            FROM chapters c WHERE c.book_id = b.id), '')), 'D')
    WHERE b.id = :book_id
    """
)


def refresh_search_vector(session: Session, book_id: uuid.UUID) -> None:
    session.execute(_SEARCH_SQL, {"book_id": book_id})
    session.commit()
