from __future__ import annotations

from pathlib import Path

import pytest

TOPICS = {
    "Gardening Basics": [
        "Healthy soil is the foundation of every productive vegetable garden.",
        "Compost adds organic matter that feeds the microbes living in healthy soil.",
        "Most vegetables need at least six hours of direct sunlight every day.",
        "Watering deeply and less often encourages plants to grow deeper roots.",
        "Mulch keeps soil moisture steady and suppresses weeds around young plants.",
        "Crop rotation prevents soil diseases from building up in the same bed.",
    ],
    "Saving Money": [
        "A monthly budget shows exactly where your income is going each month.",
        "Paying yourself first means moving savings aside before any spending happens.",
        "An emergency fund should cover three to six months of essential expenses.",
        "High interest debt grows quickly, so paying it down early saves real money.",
        "Automatic transfers make saving a habit that requires no willpower at all.",
        "Small daily purchases add up to surprisingly large amounts over a year.",
    ],
    "Sleeping Well": [
        "Adults need between seven and nine hours of sleep for good health.",
        "Keeping a consistent bedtime helps regulate the body's internal clock.",
        "Bright screens late at night delay the release of the sleep hormone melatonin.",
        "A cool, dark and quiet bedroom makes it easier to fall asleep quickly.",
        "Caffeine in the afternoon can still disturb sleep many hours later.",
        "Short naps early in the day restore alertness without hurting night sleep.",
    ],
}


def write_book_pdf(path: Path, pages_per_chapter: int = 6) -> Path:
    """A small 'book' with three chapters, 'Chapter N' headings and a bookmark outline."""
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas

    c = canvas.Canvas(str(path), pagesize=letter)
    c.setTitle("A Practical Life")
    c.setAuthor("Test Author")
    _, height = letter
    for ch_idx, (title, sentences) in enumerate(TOPICS.items(), start=1):
        for page in range(pages_per_chapter):
            y = height - 72
            if page == 0:
                c.bookmarkPage(f"ch{ch_idx}")
                c.addOutlineEntry(f"Chapter {ch_idx}: {title}", f"ch{ch_idx}", level=0)
                c.drawString(72, y, f"Chapter {ch_idx}")
                y -= 20
                c.drawString(72, y, title)
                y -= 30
            for i in range(10):
                c.drawString(72, y, sentences[(page + i) % len(sentences)])
                y -= 18
            c.showPage()
    c.save()
    return path


@pytest.fixture
def book_pdf(tmp_path: Path) -> Path:
    return write_book_pdf(tmp_path / "book.pdf")
