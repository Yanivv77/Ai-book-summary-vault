"""Export a book's summary as Markdown."""

from __future__ import annotations

import re
import unicodedata
from datetime import datetime
from enum import StrEnum

from app.models import Book

EN_DASH = chr(0x2013)  # typographic page ranges ("pp. 13" + EN_DASH + "22")


class SummaryVariant(StrEnum):
    auto = "auto"  # the rewritten summary when there is one, else the extracted one
    rewritten = "rewritten"
    extracted = "extracted"


def filename_for(book: Book) -> str:
    """`the-socrates-express-summary.md`: ASCII, lowercase, hyphenated."""
    ascii_title = unicodedata.normalize("NFKD", book.title).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_title.lower()).strip("-")[:80] or "book"
    return f"{slug}-summary.md"


def _use_rewritten(book: Book, variant: SummaryVariant) -> bool:
    if variant == SummaryVariant.extracted:
        return False
    return bool(book.ai_summary)


def to_markdown(book: Book, variant: SummaryVariant = SummaryVariant.auto, now: datetime | None = None) -> str:
    rewritten = _use_rewritten(book, variant)
    summary = (book.ai_summary if rewritten else book.summary_extractive) or ""

    meta = [book.author, f"{book.page_count} pages" if book.page_count else None]
    tags = ", ".join(sorted(t.name for t in book.tags))
    lines = [f"# {book.title}", ""]
    byline = " · ".join(m for m in meta if m)
    if byline:
        lines += [f"*{byline}*", ""]
    if book.rating or tags:
        details = []
        if book.rating:
            details.append(f"Rating: {'★' * book.rating}{'☆' * (5 - book.rating)}")
        if tags:
            details.append(f"Tags: {tags}")
        lines += [" · ".join(details), ""]

    if rewritten and book.ai_one_liner:
        lines += [f"> **In one sentence:** {book.ai_one_liner.strip()}", ""]

    lines += ["## Summary", "", summary.strip(), ""]

    if rewritten and book.ai_key_ideas:
        lines += ["## Main points", ""]
        lines += [f"{i}. **{idea['title']}.** {idea['text']}" for i, idea in enumerate(book.ai_key_ideas, start=1)]
        lines.append("")
    elif book.key_points:
        lines += ["## Main points", ""]
        lines += [f"{i}. {point}" for i, point in enumerate(book.key_points, start=1)]
        lines.append("")

    if book.chapters:
        lines += ["## Chapters", ""]
        for i, ch in enumerate(book.chapters, start=1):
            single = ch.start_page == ch.end_page
            pages = f"p. {ch.start_page}" if single else f"pp. {ch.start_page}{EN_DASH}{ch.end_page}"
            lines += [f"### {i}. {ch.title}", "", f"*{pages}*", ""]
            if rewritten and ch.ai_summary:
                lines += [f"**{ch.ai_summary.strip()}**", ""]
                points = ch.ai_key_points or []
            else:
                points = ch.key_points or [ch.summary_extractive.strip()]
            lines += [f"- {p}" for p in points] + [""]

    kind = "rewritten from the extracted sentences" if rewritten else "extracted with TextRank + MMR"
    stamp = (now or datetime.now()).strftime("%Y-%m-%d")
    lines += ["---", "", f"*Summary {kind}. Exported from AI Book Summary Vault on {stamp}.*", ""]
    return "\n".join(lines)
