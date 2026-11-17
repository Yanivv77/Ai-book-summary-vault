"""TextRank salience (PageRank over the sentence-similarity graph).

Ported unchanged in behaviour from BookAnalyzer's `TextRank`; negative cosine
similarities are clipped and self-loops removed so the graph is well formed.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(slots=True, frozen=True)
class TextRankConfig:
    damping: float = 0.85
    max_iter: int = 60
    tol: float = 1e-5


def textrank_scores(sim_matrix: np.ndarray, cfg: TextRankConfig = TextRankConfig()) -> np.ndarray:
    n = int(sim_matrix.shape[0])
    if n == 0:
        return np.zeros(0, dtype=np.float32)

    w = np.clip(sim_matrix.astype(np.float64), 0.0, None)
    np.fill_diagonal(w, 0.0)
    row_sum = w.sum(axis=1, keepdims=True)
    w = np.divide(w, row_sum, out=np.zeros_like(w), where=row_sum != 0)

    teleport = np.full(n, 1.0 / n)
    pr = teleport.copy()
    for _ in range(cfg.max_iter):
        new_pr = cfg.damping * w.T.dot(pr) + (1 - cfg.damping) * teleport
        if np.abs(new_pr - pr).sum() < cfg.tol:
            pr = new_pr
            break
        pr = new_pr

    total = pr.sum()
    return (pr / total if total > 0 else pr).astype(np.float32)
