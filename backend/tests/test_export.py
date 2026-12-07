from __future__ import annotations

import uuid
from datetime import datetime

from app.models import Book, Chapter, FileFormat
from app.services.export import SummaryVariant, filename_for, to_markdown


def _book() -> Book:
    book = Book(
        id=uuid.uuid4(),
        title="The Socrates Express",
        author="Eric Weiner",
        original_filename="socrates.pdf",
        file_format=FileFormat.pdf,
        file_size=1,
        file_sha256="x" * 64,
        page_count=323,
        summary_extractive="Philosophy, like riding trains, is something people did before they knew better.",
        key_points=["Death has a way of focusing the mind."],
        keywords=["philosophy", "stoic"],
        ai_one_liner="Old philosophers offer practical tools for living a better day, from waking up to dying.",
        ai_summary="Weiner rides trains across the world.\n\nEach stop pairs a thinker with one skill.",
        ai_key_ideas=[{"title": "Ask better questions", "text": "Socrates shows how questions beat answers."}],
    )
    book.chapters = [
        Chapter(
            position=0,
            title="Chapter 1: How to Get Out of Bed like Marcus Aurelius",
            start_page=13,
            end_page=22,
            summary_extractive="If you don't like your life, chances are you don't like your mornings.",
            ai_summary="Marcus Aurelius got up by reminding himself he had work to do as a human being.",
            key_points=["If you don't like your life, chances are you don't like your mornings."],
            ai_key_points=["Mornings set the tone for the day.", "Duty is a reason to get up."],
        )
    ]
    return book


def test_rewritten_export_has_one_liner_titled_ideas_and_no_keywords():
    md = to_markdown(_book(), SummaryVariant.auto, now=datetime(2026, 11, 17))
    assert "> **In one sentence:** Old philosophers offer practical tools" in md
    assert "Weiner rides trains across the world.\n\nEach stop pairs" in md
    assert "1. **Ask better questions.** Socrates shows how questions beat answers." in md
    assert "**Marcus Aurelius got up by reminding himself he had work to do as a human being.**" in md
    assert "- Mornings set the tone for the day.\n- Duty is a reason to get up." in md
    assert "## Main points" in md
    assert "Keywords" not in md and "stoic" not in md
    footer = "*Summary rewritten from the extracted sentences. Exported from AI Book Summary Vault on 2026-11-17.*"
    assert md.rstrip().endswith(footer)


def test_extracted_export_uses_extracted_text_only():
    md = to_markdown(_book(), SummaryVariant.extracted)
    assert "In one sentence" not in md
    assert "Philosophy, like riding trains" in md
    assert "1. Death has a way of focusing the mind." in md
    assert "- If you don't like your life, chances are you don't like your mornings." in md
    assert "Mornings set the tone" not in md


def test_filename_is_ascii_slug():
    book = _book()
    book.title = "Sei Shōnagon: Pillow Book!"
    assert filename_for(book) == "sei-shonagon-pillow-book-summary.md"
