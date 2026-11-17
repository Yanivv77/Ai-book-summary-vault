"""Optional AI rewrite on top of the extractive summary.

The hybrid TextRank + MMR pipeline picks the most central, non-redundant sentences; it
stays the source of truth. When `ANTHROPIC_API_KEY` is set, Claude turns those selected
sentences (never the whole book) into a clear, plain-English summary: the book in one
sentence, a short overview, the book's titled main points and, per chapter, a one-to-two
sentence takeaway plus its 3-5 main points. That keeps cost low and grounds the output in
the extract.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import anthropic
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.pipeline import BookAnalysis

log = logging.getLogger(__name__)

SYSTEM_PROMPT = """You write book summaries for a personal reading library. Your reader is busy and wants to \
understand a book quickly and remember it.

You receive sentences that an extractive summarizer selected from the book, grouped by chapter. Build the \
summary only from them: never add facts, names, numbers, quotes or claims they do not support.

How to write:
- Plain, everyday English. Short sentences (usually under 20 words). Active voice.
- Say what the book means, not just what it covers: lead with the point, then the reason.
- No jargon. If a term from the book matters, explain it in a few words the first time.
- Modern wording even when the book is old (no "thou", "thy" or archaic phrasing).
- Be specific and concrete; prefer the book's own examples to generic statements.
- Main points are claims or lessons ("Most worry is about things we cannot control"), never topics \
("Worry") or descriptions of the text ("The chapter discusses worry").
- Name the author or the people the book discusses when it helps; otherwise write about the ideas.
- No filler ("This book explores...", "In conclusion", "delves into"), no hype, no emojis.
- Do not mention the summarizer, the selected sentences or this process."""


class KeyIdeaOut(BaseModel):
    title: str = Field(description="The idea in 3-6 plain words, like a short headline. No trailing period.")
    text: str = Field(description="One or two plain sentences explaining the idea and why it matters.")


class ChapterOut(BaseModel):
    index: int = Field(description="The chapter index exactly as given in the input.")
    summary: str = Field(description="The chapter's single most important takeaway in 1-2 plain sentences.")
    key_points: list[str] = Field(
        description=(
            "The chapter's 3-5 main points, most important first. Each is one short, plain, self-contained "
            "sentence (at most 25 words) a reader can remember; no overlap with each other or with the summary."
        )
    )


class BookAbstract(BaseModel):
    one_liner: str = Field(description="The whole book in one plain sentence of at most 25 words.")
    summary: str = Field(
        description="A clear overview in 2-3 short paragraphs (2-4 sentences each), separated by blank lines."
    )
    key_ideas: list[KeyIdeaOut] = Field(description="The book's 5-7 main points, most important first.")
    chapters: list[ChapterOut] = Field(description="One entry per chapter in the input.")


@dataclass(slots=True)
class KeyIdea:
    title: str
    text: str


@dataclass(slots=True)
class ChapterPolish:
    summary: str
    key_points: list[str]


@dataclass(slots=True)
class AiPolish:
    one_liner: str
    summary: str
    key_ideas: list[KeyIdea]
    chapters: dict[int, ChapterPolish]  # chapter index -> takeaway + main points


def _build_prompt(analysis: BookAnalysis, title: str, author: str | None) -> str:
    lines = [f"Title: {title}", f"Author: {author or 'Unknown'}", "", "Most central sentences of the whole book:"]
    lines += [f"- {s}" for s in analysis.summary_sentences]
    lines += ["", "Further key sentences:"] + [f"- {s}" for s in analysis.key_points]
    lines += ["", "Chapters (index, title, pages, then the chapter's most central sentences in reading order):"]
    for i, ch in enumerate(analysis.chapters):
        lines.append(f"[{i}] {ch.title} (pages {ch.start_page}-{ch.end_page})")
        lines += [f"  - {s}" for s in (ch.context_sentences or ch.summary_sentences)]
    return "\n".join(lines)


def polish(analysis: BookAnalysis, title: str, author: str | None) -> AiPolish | None:
    """Return the AI rewrite, or None when disabled or on any API failure (extractive stays)."""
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
    chapters = {
        c.index: ChapterPolish(c.summary.strip(), [p.strip() for p in c.key_points if p.strip()][:6])
        for c in parsed.chapters
        if 0 <= c.index < len(analysis.chapters)
    }
    ideas = [
        KeyIdea(title=k.title.strip().rstrip("."), text=k.text.strip())
        for k in parsed.key_ideas
        if k.title.strip() and k.text.strip()
    ]
    return AiPolish(
        one_liner=parsed.one_liner.strip(),
        summary=parsed.summary.strip(),
        key_ideas=ideas,
        chapters=chapters,
    )
