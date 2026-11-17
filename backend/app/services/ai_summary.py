"""Optional AI polish on top of the extractive summary.

The hybrid TextRank + MMR pipeline picks the most central, non-redundant
sentences; it stays the source of truth. When `ANTHROPIC_API_KEY` is set, Claude
rewrites those *selected sentences only* (never the whole book) into a fluent
abstract, crisp key points and short chapter summaries. That keeps cost low
(a few thousand input tokens per book) and grounds the output in the extract.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import anthropic
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.pipeline import BookAnalysis

log = logging.getLogger(__name__)

SYSTEM_PROMPT = """You turn extractive book summaries into clear, faithful prose for a personal reading library.

You receive sentences that an extractive summarizer (TextRank + MMR) selected from a book, grouped by chapter.
Rewrite them; do not invent facts, names, numbers or claims that are not supported by the given sentences.
Write in plain, confident English, present tense, third person ("The author argues..." is fine).
Do not mention the summarizer, the extraction process, or that sentences were provided."""


class ChapterAbstract(BaseModel):
    index: int = Field(description="The chapter index exactly as given in the input.")
    summary: str = Field(description="2-4 sentence summary of the chapter.")


class BookAbstract(BaseModel):
    summary: str = Field(description="Book overview in 2-4 short paragraphs separated by blank lines.")
    key_points: list[str] = Field(description="5-7 key takeaways, one sentence each.")
    chapters: list[ChapterAbstract]


@dataclass(slots=True)
class AiPolish:
    summary: str
    key_points: list[str]
    chapter_summaries: dict[int, str]  # chapter index -> summary


def _build_prompt(analysis: BookAnalysis, title: str, author: str | None) -> str:
    lines = [f"Title: {title}", f"Author: {author or 'Unknown'}", "", "Book-level extract:"]
    lines += [f"- {s}" for s in analysis.summary_sentences]
    lines += ["", "Key sentences:"] + [f"- {s}" for s in analysis.key_points]
    lines += ["", "Keywords: " + ", ".join(analysis.keywords), "", "Chapters:"]
    for i, ch in enumerate(analysis.chapters):
        lines.append(f"[{i}] {ch.title} (pages {ch.start_page}-{ch.end_page})")
        lines += [f"  - {s}" for s in ch.summary_sentences]
    return "\n".join(lines)


def polish(analysis: BookAnalysis, title: str, author: str | None) -> AiPolish | None:
    """Return the AI polish, or None when disabled or on any API failure (extractive stays)."""
    settings = get_settings()
    if not settings.ai_enabled or not analysis.summary_sentences:
        return None

    client = anthropic.Anthropic(api_key=settings.anthropic_api_key, max_retries=3, timeout=300.0)
    try:
        response = client.beta.messages.parse(
            model=settings.anthropic_model,
            max_tokens=16000,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": _build_prompt(analysis, title, author)}],
            output_format=BookAbstract,
            output_config={"effort": "medium"},
            # Server-side fallback if the primary model declines (routes by refusal category).
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
    except anthropic.APIStatusError as exc:
        log.warning("AI polish failed (%s): %s", exc.status_code, exc.message)
        return None
    except anthropic.APIConnectionError as exc:
        log.warning("AI polish failed (connection): %s", exc)
        return None

    if response.stop_reason == "refusal" or response.parsed_output is None:
        log.warning("AI polish skipped: stop_reason=%s", response.stop_reason)
        return None

    parsed: BookAbstract = response.parsed_output
    chapters = {c.index: c.summary.strip() for c in parsed.chapters if 0 <= c.index < len(analysis.chapters)}
    return AiPolish(
        summary=parsed.summary.strip(),
        key_points=[p.strip() for p in parsed.key_points if p.strip()],
        chapter_summaries=chapters,
    )
