"""Database tables (SQLModel).

No `from __future__ import annotations` here: SQLModel resolves relationship
annotations at class creation, so forward references are written as strings.
"""

import uuid
from datetime import UTC, datetime
from enum import StrEnum

from pgvector.sqlalchemy import Vector
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlmodel import Field, Relationship, SQLModel

EMBEDDING_DIM = 768  # BAAI/bge-base-en-v1.5; changing it needs a migration (see 0004)


def utcnow() -> datetime:
    return datetime.now(UTC)


class ReadingStatus(StrEnum):
    want_to_read = "want_to_read"
    reading = "reading"
    finished = "finished"


class ProcessingStatus(StrEnum):
    queued = "queued"
    processing = "processing"
    ready = "ready"
    failed = "failed"


class FileFormat(StrEnum):
    pdf = "pdf"
    epub = "epub"


class BookTag(SQLModel, table=True):
    __tablename__ = "book_tags"

    book_id: uuid.UUID = Field(
        sa_column=Column(ForeignKey("books.id", ondelete="CASCADE"), primary_key=True),
    )
    tag_id: int = Field(sa_column=Column(ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True))


class Tag(SQLModel, table=True):
    __tablename__ = "tags"

    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(sa_column=Column(String(50), unique=True, nullable=False))

    books: list["Book"] = Relationship(back_populates="tags", link_model=BookTag)


class Book(SQLModel, table=True):
    __tablename__ = "books"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    title: str = Field(sa_column=Column(String(300), nullable=False))
    author: str | None = Field(default=None, sa_column=Column(String(300)))

    original_filename: str = Field(sa_column=Column(String(300), nullable=False))
    file_format: FileFormat = Field(sa_column=Column(String(10), nullable=False))
    file_size: int
    file_sha256: str = Field(sa_column=Column(String(64), nullable=False, index=True))
    page_count: int | None = None

    reading_status: ReadingStatus = Field(
        default=ReadingStatus.want_to_read, sa_column=Column(String(20), nullable=False, index=True)
    )
    rating: int | None = Field(default=None, sa_column=Column(Integer))

    processing_status: ProcessingStatus = Field(
        default=ProcessingStatus.queued, sa_column=Column(String(20), nullable=False, index=True)
    )
    processing_error: str | None = Field(default=None, sa_column=Column(Text))

    # Extractive (TextRank + MMR) output is always stored; `ai_*` holds the optional LLM polish.
    summary_extractive: str | None = Field(default=None, sa_column=Column(Text))
    ai_summary: str | None = Field(default=None, sa_column=Column(Text))
    ai_one_liner: str | None = Field(default=None, sa_column=Column(Text))
    key_points: list[str] = Field(default_factory=list, sa_column=Column(JSONB, nullable=False, server_default="[]"))
    # [{"title": "...", "text": "..."}]
    ai_key_ideas: list[dict[str, str]] | None = Field(default=None, sa_column=Column(JSONB))
    keywords: list[str] = Field(default_factory=list, sa_column=Column(JSONB, nullable=False, server_default="[]"))

    search_vector: str | None = Field(default=None, sa_column=Column(TSVECTOR))

    created_at: datetime = Field(default_factory=utcnow, sa_column=Column(DateTime(timezone=True), nullable=False))
    updated_at: datetime = Field(default_factory=utcnow, sa_column=Column(DateTime(timezone=True), nullable=False))
    processing_started_at: datetime | None = Field(default=None, sa_column=Column(DateTime(timezone=True)))
    processed_at: datetime | None = Field(default=None, sa_column=Column(DateTime(timezone=True)))

    tags: list[Tag] = Relationship(back_populates="books", link_model=BookTag)
    chapters: list["Chapter"] = Relationship(
        back_populates="book",
        sa_relationship_kwargs={"order_by": "Chapter.position", "cascade": "all, delete-orphan"},
    )


class Chapter(SQLModel, table=True):
    __tablename__ = "chapters"

    id: int | None = Field(default=None, primary_key=True)
    book_id: uuid.UUID = Field(sa_column=Column(ForeignKey("books.id", ondelete="CASCADE"), nullable=False, index=True))
    position: int
    title: str = Field(sa_column=Column(String(300), nullable=False))
    start_page: int
    end_page: int
    summary_extractive: str = Field(sa_column=Column(Text, nullable=False))
    ai_summary: str | None = Field(default=None, sa_column=Column(Text))
    # Main points: extracted = the chapter's selected sentences; ai = the rewrite's bullets.
    key_points: list[str] = Field(default_factory=list, sa_column=Column(JSONB, nullable=False, server_default="[]"))
    ai_key_points: list[str] | None = Field(default=None, sa_column=Column(JSONB))
    keywords: list[str] = Field(default_factory=list, sa_column=Column(JSONB, nullable=False, server_default="[]"))

    book: Book = Relationship(back_populates="chapters")


class Passage(SQLModel, table=True):
    """Retrieval passages with embeddings (pgvector), ready for RAG chat."""

    __tablename__ = "passages"

    id: int | None = Field(default=None, primary_key=True)
    book_id: uuid.UUID = Field(sa_column=Column(ForeignKey("books.id", ondelete="CASCADE"), nullable=False, index=True))
    page: int
    text: str = Field(sa_column=Column(Text, nullable=False))
    embedding: list[float] = Field(sa_column=Column(Vector(EMBEDDING_DIM), nullable=False))
