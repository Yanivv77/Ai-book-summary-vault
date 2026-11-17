"""Measure extractive summary quality on real books, with and without a pipeline change.

    uv run python scripts/eval_summaries.py book1.pdf book2.epub [--show]

There are no reference summaries for arbitrary books, so this scores properties a good
summary has and a bad one lacks:

  dangling      share of summary sentences that open by pointing back ("He...", "This...", "But...")
  first_person  share of sentences narrated in the first person (anecdotes, memoir asides)
  redundancy    mean of each sentence's highest cosine similarity to another (lower = less repetition)
  centrality    mean cosine similarity to the book's centroid (higher = more on-topic)
  coverage      share of chapters the book summary takes at least one sentence from
  chapter_dangling  dangling share across all chapter summaries

Runs each book twice: `baseline` (context filter off) and `current` (the shipped config).
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings
from app.pipeline import BookAnalyzer, FastEmbedEmbedder
from app.pipeline.cleaner import first_person_ratio, is_self_contained
from app.pipeline.page_reducer import PageReducerConfig

CONFIGS = {
    "baseline": replace(PageReducerConfig(), require_self_contained=False, w_first_person=0.0),
    "current": PageReducerConfig(),
}


def score(analysis, embedder) -> dict[str, float]:
    sents = analysis.summary_sentences
    vecs = embedder.embed(sents)
    sim = vecs @ vecs.T
    np.fill_diagonal(sim, -1)
    centroid = vecs.mean(axis=0)
    centroid /= np.linalg.norm(centroid) + 1e-9
    chapter_sents = [s for ch in analysis.chapters for s in ch.summary_sentences]

    # Which chapter did each summary sentence come from? Find its page via the passages.
    def page_of(sentence: str) -> int | None:
        probe = " ".join(sentence.split())[:60]
        return next((p.page_number for p in analysis.chunks if probe in " ".join(p.text.split())), None)

    pages = [page_of(s) for s in sents]
    covered = sum(any(p is not None and ch.start_page <= p <= ch.end_page for p in pages) for ch in analysis.chapters)
    return {
        "sentences": len(sents),
        "dangling": sum(not is_self_contained(s) for s in sents) / max(1, len(sents)),
        "first_person": sum(first_person_ratio(s) > 0.03 for s in sents) / max(1, len(sents)),
        "redundancy": float(sim.max(axis=1).mean()) if len(sents) > 1 else 0.0,
        "centrality": float((vecs @ centroid).mean()),
        "coverage": covered / max(1, len(analysis.chapters)),
        "chapter_dangling": sum(not is_self_contained(s) for s in chapter_sents) / max(1, len(chapter_sents)),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("books", nargs="+", type=Path)
    parser.add_argument("--show", action="store_true", help="print both summaries")
    args = parser.parse_args()

    settings = get_settings()
    embedder = FastEmbedEmbedder(settings.embedding_model, str(settings.embedding_cache_dir))
    better_when_lower = {"dangling", "first_person", "redundancy", "chapter_dangling"}

    for book in args.books:
        results = {}
        summaries = {}
        for name, cfg in CONFIGS.items():
            analysis = BookAnalyzer(embedder, cfg).analyze(book)
            results[name] = score(analysis, embedder)
            summaries[name] = analysis.summary_sentences
        print(f"\n== {book.name}")
        print(f"{'metric':<18}{'baseline':>10}{'current':>10}")
        for metric in results["baseline"]:
            b, c = results["baseline"][metric], results["current"][metric]
            better = (c < b) if metric in better_when_lower else (c > b)
            mark = "" if abs(c - b) < 1e-9 or metric == "sentences" else ("  better" if better else "  worse")
            fmt = "{:>10.0f}" if metric == "sentences" else "{:>10.2f}"
            print(f"{metric:<18}{fmt.format(b)}{fmt.format(c)}{mark}")
        if args.show:
            for name, sents in summaries.items():
                print(f"\n-- {name}")
                for s in sents:
                    print(f"  • {s}")


if __name__ == "__main__":
    main()
