"""Book processing jobs: run the pipeline, optional AI polish, persist results.

Jobs run on a single background worker thread so heavy NLP work never competes
with itself on a small VPS. On startup, books left `queued`/`processing` by a
previous run are re-enqueued, so a restart never strands a book.
"""

from __future__ import annotations

import logging
import threading
import uuid
from concurrent.futures import Future, ThreadPoolExecutor

from sqlalchemy import delete
from sqlmodel import Session, col, select

from app.core.config import get_settings
from app.core.db import get_engine
from app.models import EMBEDDING_DIM, Book, Chapter, Passage, ProcessingStatus, utcnow
from app.pipeline import BookAnalysis, BookAnalyzer, Embedder, ExtractionError, FastEmbedEmbedder
from app.pipeline.types import Chunk

from . import ai_summary, books

log = logging.getLogger(__name__)

_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="book-worker")
_analyzer: BookAnalyzer | None = None
_analyzer_lock = threading.Lock()


def get_analyzer() -> BookAnalyzer:
    global _analyzer
    with _analyzer_lock:
        if _analyzer is None:
            settings = get_settings()
            embedder: Embedder = FastEmbedEmbedder(settings.embedding_model, str(settings.embedding_cache_dir))
            if embedder.dim != EMBEDDING_DIM and settings.index_passages:
                raise RuntimeError(
                    f"EMBEDDING_MODEL {settings.embedding_model} has {embedder.dim} dimensions but the passages "
                    f"table stores {EMBEDDING_DIM}. Use a {EMBEDDING_DIM}-dim model or add a migration."
                )
            _analyzer = BookAnalyzer(embedder)
        return _analyzer


def set_analyzer(analyzer: BookAnalyzer) -> None:
    """Test hook: inject an analyzer (e.g. with the hashing embedder)."""
    global _analyzer
    _analyzer = analyzer


def enqueue(book_id: uuid.UUID) -> Future[None]:
    return _executor.submit(process_book, book_id)


def resume_pending() -> int:
    with Session(get_engine()) as session:
        ids = session.exec(
            select(Book.id).where(
                col(Book.processing_status).in_([ProcessingStatus.queued, ProcessingStatus.processing])
            )
        ).all()
    for book_id in ids:
        enqueue(book_id)
    return len(ids)


def _paragraphs(sentences: list[str], per_paragraph: int = 3) -> str:
    """BookAnalyzer's `paragraphize`: group selected sentences into short paragraphs."""
    paras = [" ".join(sentences[i : i + per_paragraph]) for i in range(0, len(sentences), per_paragraph)]
    return "\n\n".join(paras)


def process_book(book_id: uuid.UUID) -> None:
    """Job entry point. Never raises: a crash marks the book failed instead of leaving it 'processing'."""
    try:
        _process(book_id)
    except Exception:
        log.exception("processing failed for book %s", book_id)
        try:
            _fail(book_id, "Processing failed unexpectedly. Check the server logs and try again.")
        except Exception:
            log.exception("could not mark book %s as failed", book_id)


def _process(book_id: uuid.UUID) -> None:
    with Session(get_engine()) as session:
        book = session.get(Book, book_id)
        if book is None:
            return
        book.processing_status = ProcessingStatus.processing
        book.processing_error = None
        book.processing_started_at = utcnow()
        session.add(book)
        session.commit()
        path = books.file_path(book)
        title, author = book.title, book.author

    analyzer = get_analyzer()
    try:
        analysis = analyzer.analyze(path, progress=lambda stage: log.info("book %s: %s", book_id, stage))
    except ExtractionError as exc:
        _fail(book_id, str(exc))
        return
    polish = ai_summary.polish(analysis, analysis.title or title, analysis.author or author)
    if not _save(book_id, analysis, polish):
        return

    # The book is already 'ready' and visible; the retrieval index is built afterwards.
    if get_settings().index_passages and analysis.chunks:
        try:
            _save_passages(book_id, analysis.chunks, analyzer.embed_passages(analysis.chunks))
        except Exception:
            log.exception("passage indexing failed for book %s (summary is unaffected)", book_id)


def _save_passages(book_id: uuid.UUID, passages: list[Chunk], vectors: list[list[float]]) -> None:
    with Session(get_engine()) as session:
        if session.get(Book, book_id) is None:  # deleted meanwhile
            return
        session.execute(delete(Passage).where(col(Passage.book_id) == book_id))
        session.add_all(
            Passage(book_id=book_id, page=p.page_number, text=p.text, embedding=vec)
            for p, vec in zip(passages, vectors, strict=True)
        )
        session.commit()
    log.info("book %s: indexed %d passages", book_id, len(passages))


def _fail(book_id: uuid.UUID, message: str) -> None:
    with Session(get_engine()) as session:
        book = session.get(Book, book_id)
        if book is None:
            return
        book.processing_status = ProcessingStatus.failed
        book.processing_error = message
        book.updated_at = utcnow()
        session.add(book)
        session.commit()


def _save(book_id: uuid.UUID, analysis: BookAnalysis, polish: ai_summary.AiPolish | None) -> bool:
    with Session(get_engine()) as session:
        book = session.get(Book, book_id)
        if book is None:  # deleted while processing
            return False

        # Metadata from the file only fills in what the user hasn't set themselves.
        if analysis.title and book.title == books.title_from_filename(book.original_filename):
            book.title = analysis.title[:300]
        if analysis.author and not book.author:
            book.author = analysis.author[:300]

        book.page_count = analysis.page_count
        book.summary_extractive = _paragraphs(analysis.summary_sentences)
        book.key_points = analysis.key_points
        book.keywords = analysis.keywords
        book.ai_summary = polish.summary if polish else None
        book.ai_one_liner = polish.one_liner if polish else None
        book.ai_key_ideas = [{"title": k.title, "text": k.text} for k in polish.key_ideas] if polish else None

        session.execute(delete(Chapter).where(col(Chapter.book_id) == book_id))
        session.execute(delete(Passage).where(col(Passage.book_id) == book_id))
        for i, ch in enumerate(analysis.chapters):
            ai = polish.chapters.get(i) if polish else None
            session.add(
                Chapter(
                    book_id=book_id,
                    position=i,
                    title=ch.title[:300],
                    start_page=ch.start_page,
                    end_page=ch.end_page,
                    summary_extractive=" ".join(ch.summary_sentences),
                    ai_summary=ai.summary if ai else None,
                    key_points=ch.summary_sentences,
                    ai_key_points=(ai.key_points or None) if ai else None,
                    keywords=ch.keywords,
                )
            )
        book.processing_status = ProcessingStatus.ready
        book.processing_error = None
        book.processed_at = book.updated_at = utcnow()
        session.add(book)
        session.commit()
        books.refresh_search_vector(session, book_id)
    log.info("book %s ready (%d chapters)", book_id, len(analysis.chapters))
    return True
