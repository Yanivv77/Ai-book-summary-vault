"""API contracts. These Pydantic models are the source of truth for the generated
TypeScript client (`npm run generate:api`)."""

from __future__ import annotations

import re
import uuid
from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models import FileFormat, ProcessingStatus, ReadingStatus

__all__ = [
    "BookDetail",
    "BookListItem",
    "BookPage",
    "BookSort",
    "BookUpdate",
    "ChapterRead",
    "FileFormat",
    "LibraryStats",
    "ProcessingStatus",
    "ReadingStatus",
    "TagCount",
]

TAG_PATTERN = r"^[\w][\w \-&+.']{0,48}$"


class BookSort(StrEnum):
    recent = "recent"
    title = "title"
    rating = "rating"
    relevance = "relevance"


class ChapterRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    position: int
    title: str
    start_page: int
    end_page: int
    summary_extractive: str
    ai_summary: str | None = Field(description="The chapter's main takeaway in 1-2 sentences (AI rewrite only).")
    key_points: list[str] = Field(description="The chapter's main points as extracted sentences.")
    ai_key_points: list[str] | None = Field(description="The chapter's 3-5 main points (AI rewrite only).")
    keywords: list[str]


class BookBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    author: str | None
    file_format: FileFormat
    page_count: int | None
    reading_status: ReadingStatus
    rating: int | None = Field(ge=1, le=5)
    processing_status: ProcessingStatus
    tags: list[str]
    created_at: datetime


class BookListItem(BookBase):
    keywords: list[str] = Field(description="Top keywords (at most 6).")
    summary_preview: str | None = Field(description="First ~280 characters of the best available summary.")
    match_snippet: str | None = Field(
        default=None,
        description="Search hit context; matched terms are wrapped in [[ and ]]. Only set when searching.",
    )


class KeyIdea(BaseModel):
    title: str = Field(description="The idea in a few words")
    text: str = Field(description="One or two sentences explaining it")


class BookDetail(BookBase):
    original_filename: str
    file_size: int
    processing_error: str | None
    summary_extractive: str | None
    ai_summary: str | None
    ai_one_liner: str | None = Field(description="The whole book in one sentence (AI rewrite only).")
    key_points: list[str] = Field(description="Most central extracted sentences.")
    ai_key_ideas: list[KeyIdea] | None = Field(description="Titled key ideas (AI rewrite only).")
    keywords: list[str]
    chapters: list[ChapterRead]
    updated_at: datetime
    processing_started_at: datetime | None = Field(description="When the worker started analysing the book.")
    processed_at: datetime | None


class BookPage(BaseModel):
    items: list[BookListItem]
    total: int


class BookUpdate(BaseModel):
    """Partial update. Send `rating: null` to clear the rating."""

    title: str | None = Field(default=None, min_length=1, max_length=300)
    author: str | None = Field(default=None, max_length=300)
    reading_status: ReadingStatus | None = None
    rating: int | None = Field(default=None, ge=1, le=5)
    tags: list[str] | None = Field(default=None, max_length=20)

    @field_validator("tags")
    @classmethod
    def _normalize_tags(cls, tags: list[str] | None) -> list[str] | None:
        if tags is None:
            return None
        out: list[str] = []
        for tag in tags:
            name = " ".join(tag.strip().lower().split())
            if not name:
                continue
            if not re.match(TAG_PATTERN, name):
                raise ValueError(f"Invalid tag: {tag!r}")
            if name not in out:
                out.append(name)
        return out


class DuplicateBook(BaseModel):
    """Returned with 409 when the uploaded file is already in the library."""

    detail: str
    book_id: uuid.UUID
    title: str


class TagCount(BaseModel):
    name: str
    count: int


class LibraryStats(BaseModel):
    total: int
    want_to_read: int
    reading: int
    finished: int
    processing: int
    failed: int


class HealthStatus(BaseModel):
    status: str
    ai_enabled: bool


class LoginRequest(BaseModel):
    password: str = Field(min_length=1, max_length=200)


class SessionStatus(BaseModel):
    auth_required: bool = Field(description="True when the server has APP_PASSWORD set.")
    authenticated: bool
