"""Query/centroid relevance scores (BookAnalyzer's `QueryRelevance`, "shift" rescale)."""

from __future__ import annotations

import numpy as np


def relevance_scores(target_vec: np.ndarray | None, sent_vecs: np.ndarray) -> np.ndarray:
    """Cosine relevance of each sentence to a target vector, rescaled to [0, 1].

    With no explicit query, BookAnalyzer treated all sentences as equally relevant.
    We use the document centroid instead: it rewards sentences that are on-topic
    for the book/chapter as a whole, which noticeably reduces anecdote-only picks.
    """
    n = int(sent_vecs.shape[0])
    if n == 0:
        return np.zeros(0, dtype=np.float32)
    if target_vec is None:
        target_vec = sent_vecs.mean(axis=0)
    norm = float(np.linalg.norm(target_vec))
    if norm < 1e-9:
        return np.full(n, 0.5, dtype=np.float32)
    sims = sent_vecs @ (target_vec / norm)
    return (0.5 * (sims + 1.0)).astype(np.float32)
