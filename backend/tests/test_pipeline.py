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
    assert len(result.chunks) == len(result.chunk_embeddings)
