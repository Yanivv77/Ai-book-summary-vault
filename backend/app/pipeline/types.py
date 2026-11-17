"""Plain data containers passed between pipeline stages.

The pipeline is framework-free (no FastAPI / DB imports) so it can be tested and
reused on its own. Services translate these into SQLModel rows.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

ContentType = Literal["prose", "semi", "code"]


@dataclass(slots=True)
class Page:
    """One physical PDF page (or one pseudo-page of an EPUB chapter)."""

    number: int  # 1-based
    text: str


@dataclass(slots=True)
class OutlineEntry:
    """A top-level bookmark / table-of-contents entry pointing at a page."""

    title: str
    page: int  # 1-based


@dataclass(slots=True)
class ExtractedDocument:
    pages: list[Page]
    title: str | None = None
    author: str | None = None
    outline: list[OutlineEntry] = field(default_factory=list)


@dataclass(slots=True)
class Chunk:
    """A cleaned page plus the sentence candidates the page reducer picked from it."""

    page_number: int
    text: str
    content_type: ContentType = "prose"
    code_score: float = 0.0
    candidates: list[str] = field(default_factory=list)


@dataclass(slots=True)
class Section:
    title: str
    start_page: int
    end_page: int
    chunks: list[Chunk]
    kind: str = "segment"


@dataclass(slots=True)
class ChapterAnalysis:
    title: str
    start_page: int
    end_page: int
    summary_sentences: list[str]
    keywords: list[str]
    # A wider set of the chapter's best sentences (reading order), given to the AI rewrite
    # so it has enough material; not stored.
    context_sentences: list[str] = field(default_factory=list)


@dataclass(slots=True)
class BookAnalysis:
    title: str | None
    author: str | None
    page_count: int
    summary_sentences: list[str]
    key_points: list[str]
    keywords: list[str]
    chapters: list[ChapterAnalysis]
    chunks: list[Chunk]  # retrieval passages (~1k chars), embedded via BookAnalyzer.embed_passages
