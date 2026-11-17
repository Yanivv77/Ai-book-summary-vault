"""Hybrid summarizer: TextRank salience + relevance + MMR diversity.

This merges BookAnalyzer's `HybridSummarizer` and `SummaryRouter`. Fixes vs. the
original wiring in `Builder`:
  * TextRank salience is actually used (the builder passed `sal = ones`, which
    silently disabled TextRank for both chapter and global summaries),
  * the router is invoked through a real method (the builder called the router
    object directly, raised, and always fell into the fallback branch).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .mmr import MMRConfig, mmr_select
from .relevance import relevance_scores
from .textrank import textrank_scores


@dataclass(slots=True)
class HybridResult:
    indices: list[int]  # selected indices, in original document order
    salience: np.ndarray  # TextRank score for every input sentence


def hybrid_select(
    sent_vecs: np.ndarray,
    k: int,
    *,
    query_vec: np.ndarray | None = None,
    group_ids: list[int] | None = None,
    per_group_cap_ratio: float = 0.0,
) -> HybridResult:
    n = int(sent_vecs.shape[0])
    if n == 0:
        return HybridResult([], np.zeros(0, dtype=np.float32))

    salience = textrank_scores(sent_vecs @ sent_vecs.T)
    relevance = relevance_scores(query_vec, sent_vecs)

    cap = int(np.ceil(per_group_cap_ratio * k)) if per_group_cap_ratio > 0 else 0
    # BookAnalyzer's router presets: salience-led without a query, balanced with one.
    if query_vec is None:
        cfg = MMRConfig(alpha=0.35, beta=0.65, gamma=0.40, per_doc_cap=cap)
    else:
        cfg = MMRConfig(alpha=0.55, beta=0.45, gamma=0.40, per_doc_cap=cap)

    chosen = mmr_select(sent_vecs, relevance, salience, k=k, cfg=cfg, group_ids=group_ids)
    return HybridResult(sorted(chosen), salience)
