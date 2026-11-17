"""Maximal Marginal Relevance selection (BookAnalyzer's `MMRSelector`).

score(i) = alpha * relevance(i) + beta * salience(i) - gamma * max_sim(i, selected)

Same objective and per-document cap as the original, but vectorised: the
original recomputed a similarity matrix for every candidate at every step
(O(k * n * k^2)); here we keep a running max-similarity vector (O(k * n)).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(slots=True, frozen=True)
class MMRConfig:
    alpha: float = 0.55  # relevance weight
    beta: float = 0.45  # salience (TextRank) weight
    gamma: float = 0.40  # redundancy penalty
    per_doc_cap: int = 0  # max picks per source group (0 = unlimited)


def _minmax(x: np.ndarray) -> np.ndarray:
    if x.size == 0:
        return x.astype(np.float32)
    lo, hi = float(x.min()), float(x.max())
    if hi - lo < 1e-9:
        return np.ones_like(x, dtype=np.float32)
    return ((x - lo) / (hi - lo)).astype(np.float32)


def mmr_select(
    sent_vecs: np.ndarray,
    relevance: np.ndarray,
    salience: np.ndarray,
    k: int,
    cfg: MMRConfig = MMRConfig(),
    group_ids: list[int] | None = None,
) -> list[int]:
    """Return indices of up to `k` selected sentences, in selection order."""
    n = int(sent_vecs.shape[0])
    if n == 0 or k <= 0:
        return []

    base = cfg.alpha * _minmax(relevance) + cfg.beta * _minmax(salience)
    max_sim = np.zeros(n, dtype=np.float32)
    available = np.ones(n, dtype=bool)
    groups = np.asarray(group_ids if group_ids is not None else [0] * n)
    used_per_group: dict[int, int] = {}

    selected: list[int] = []
    while len(selected) < min(k, n):
        score = base - cfg.gamma * max_sim
        score = np.where(available, score, -np.inf)
        best = int(np.argmax(score))
        if not np.isfinite(score[best]):
            break
        selected.append(best)
        available[best] = False

        group = int(groups[best])
        used_per_group[group] = used_per_group.get(group, 0) + 1
        if cfg.per_doc_cap and used_per_group[group] >= cfg.per_doc_cap:
            available &= groups != group

        max_sim = np.maximum(max_sim, sent_vecs @ sent_vecs[best])

    return selected
