from __future__ import annotations

import numpy as np

from app.pipeline import BookAnalyzer, HashingEmbedder
from app.pipeline.cleaner import is_quality_sentence, split_sentences
from app.pipeline.keywords import extract_keywords
from app.pipeline.summarizer import MMRConfig, mmr_select, textrank_scores


def test_textrank_ranks_central_sentence_highest():
    # node 0 is similar to everyone, the others only to node 0
    sim = np.array([[1, 0.9, 0.9, 0.9], [0.9, 1, 0, 0], [0.9, 0, 1, 0], [0.9, 0, 0, 1]], dtype=np.float32)
    scores = textrank_scores(sim)
    assert int(np.argmax(scores)) == 0
    assert abs(float(scores.sum()) - 1.0) < 1e-5


def test_mmr_skips_near_duplicates():
    a = np.array([1.0, 0.0], dtype=np.float32)
    b = np.array([0.0, 1.0], dtype=np.float32)
    vecs = np.stack([a, a, b])  # 0 and 1 are identical
    picked = mmr_select(vecs, np.array([1.0, 0.99, 0.5]), np.ones(3), k=2, cfg=MMRConfig(0.5, 0.0, 1.0))
    assert sorted(picked) == [0, 2]


def test_mmr_respects_group_cap():
    vecs = np.eye(4, dtype=np.float32)
    picked = mmr_select(vecs, np.ones(4), np.ones(4), k=3, cfg=MMRConfig(per_doc_cap=1), group_ids=[0, 0, 1, 2])
    assert len({[0, 0, 1, 2][i] for i in picked}) == 3


def test_split_sentences_handles_abbreviations_and_headings():
    text = "CHAPTER ONE\nDr. Smith arrived at 5 p.m. on Monday. He was late, e.g. by an hour. Then he left."
    sents = split_sentences(text)
    assert sents[0] == "CHAPTER ONE"
    assert "Dr. Smith arrived" in sents[1]
    assert sents[-1] == "Then he left."


def test_quality_filter_rejects_fragments_and_code():
    assert is_quality_sentence("Healthy soil is the foundation of every productive vegetable garden.")
    assert not is_quality_sentence("Figure 3")
    assert not is_quality_sentence(">>> print(michael) prints the value of the variable to the screen.")


def test_extraction_strips_nul_and_control_characters(monkeypatch):
    from app.pipeline import extract
    from app.pipeline.types import ExtractedDocument, OutlineEntry, Page

    dirty = ExtractedDocument(
        pages=[Page(1, "Socrates asked\x07 questions.\nA di\x00erent \x00eld, re\x00ected.")],
        title="The\x00 Title",
        author="\x00",
        outline=[OutlineEntry("Chapter\x00 1", 1)],
    )
    monkeypatch.setattr(extract, "_extract_pdf", lambda _path: dirty)
    doc = extract.extract_document("book.pdf")
    # NUL inside a word is a broken ligature: repaired; elsewhere it is dropped.
    assert doc.pages[0].text == "Socrates asked questions.\nA different field, reflected."
    assert doc.title == "The Title"
    assert doc.author is None
    assert doc.outline[0].title == "Chapter 1"


class _FakeOutlineReader:
    def __init__(self, outline):
        self.outline = outline

    def get_destination_page_number(self, item):
        return item.page - 1


def _item(title: str, page: int):
    from types import SimpleNamespace

    return SimpleNamespace(title=title, page=page)


def test_outline_expands_parts_but_not_chapter_sections():
    from app.pipeline.extract import _pdf_outline

    parts = _FakeOutlineReader(
        [
            _item("Introduction", 3),
            _item("Part One: Dawn", 10),
            [_item("Chapter 1: Marcus", 11), _item("Chapter 2: Socrates", 20)],
            _item("Part Two: Noon", 30),
            [_item("Chapter 3: Rousseau", 31), _item("Chapter 4: Thoreau", 40)],
            _item("Epilogue", 50),
        ]
    )
    assert [e.title for e in _pdf_outline(parts)] == [
        "Introduction", "Chapter 1: Marcus", "Chapter 2: Socrates", "Chapter 3: Rousseau", "Chapter 4: Thoreau",
        "Epilogue",
    ]  # fmt: skip

    chapters = _FakeOutlineReader(
        [_item(f"Chapter {i}", i * 10) if j == 0 else [_item(f"{i}.{k}", i * 10 + k) for k in range(1, 4)]
         for i in range(1, 9) for j in range(2)]
    )  # fmt: skip
    assert [e.title for e in _pdf_outline(chapters)] == [f"Chapter {i}" for i in range(1, 9)]


def test_self_contained_rejects_sentences_that_point_back():
    from app.pipeline.cleaner import is_self_contained

    dangling = [
        "He had also the art of being humorous in an agreeable way.",
        "This observation seems awfully peculiar for a man who spent a lifetime reading.",
        "But it is thy duty so to look on and so to do everything.",
        "Or maybe it's Kant's Categorical Imperative that intrigues her.",
        "Throughout his life, he imagined people were staring at him.",
        "Too often, he said, people jump to the book rather than stay with their thoughts.",
        "Once we do that, life feels quite different to us.",
        "A natural way to do that is with lists of strings.",
        "Yes, people moving quickly are less likely to notice a person in distress.",
        "In this sort of personal, lived philosophy, the goal is not abstract knowledge.",
        '"Philosophy is a way of life," she said, smiling at the crowd.',
    ]
    standalone = [
        "Death, especially an unnaturally early one, has a way of focusing the mind.",
        "Python has a math module that provides most of the familiar mathematical functions.",
        "Gandhi believed his strength came from a disciplined daily routine.",
        "There are people who handle life's minor setbacks with aplomb.",
        "If you can write a recursive definition of something, you can write a Python program to evaluate it.",
    ]
    assert [s for s in dangling if is_self_contained(s)] == []
    assert [s for s in standalone if not is_self_contained(s)] == []


def test_quality_filter_rejects_broken_urls_and_credits():
    assert not is_quality_sentence("Credit: This exercise is inspired by an example at http: // puzzlers. org.")
    assert not is_quality_sentence("You can download the code for this chapter from www. greenteapress. com today.")


def test_keywords_are_deduplicated():
    from tests.conftest import TOPICS

    text = "\n".join(s for sentences in TOPICS.values() for s in sentences)
    kws = extract_keywords(text, top_k=10)
    assert kws
    for i, a in enumerate(kws):
        for b in kws[i + 1 :]:
            assert f" {a} " not in f" {b} " and f" {b} " not in f" {a} "


def test_analyzer_end_to_end(book_pdf):
    result = BookAnalyzer(HashingEmbedder()).analyze(book_pdf)

    assert result.title == "A Practical Life"
    assert result.author == "Test Author"
    assert result.page_count == 18
    assert [c.title for c in result.chapters] == [
        "Chapter 1: Gardening Basics",
        "Chapter 2: Saving Money",
        "Chapter 3: Sleeping Well",
    ]
    assert [(c.start_page, c.end_page) for c in result.chapters] == [(1, 6), (7, 12), (13, 18)]
    assert 3 <= len(result.summary_sentences) <= 18
    # every chapter is represented in the book-level summary (per-chapter cap)
    joined = " ".join(result.summary_sentences).lower()
    assert "soil" in joined or "garden" in joined
    assert "sleep" in joined
    assert "saving" in joined or "budget" in joined or "debt" in joined
    assert result.key_points
    assert result.chunks
    assert all(len(p.text) >= 200 for p in result.chunks)
