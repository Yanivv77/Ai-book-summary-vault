"""Per-page candidate selection (BookAnalyzer's `BestSentence` page reducer).

score = w_sem * cos(sentence, page centroid) + w_idf * informativeness
      + w_kw * keyword hits + w_num * numeric facts + w_pos * position + w_len * length

then a light MMR over the shortlist so a page contributes diverse candidates.
Changes vs. the original: embeddings are passed in (computed once for the whole
book in one batch, instead of a model call per page), and candidates must pass
the cleaner's quality filter so fragments/captions never reach the summarizer.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

import numpy as np

from .cleaner import first_person_ratio, is_self_contained
from .summarizer import MMRConfig, mmr_select

_RE_TOKEN = re.compile(r"[a-zA-Z0-9']{3,}")
_RE_NUM_UNIT = re.compile(
    r"\b\d+(?:[.,]\d+)?\s?(%|percent|km|kg|years?|months?|days?|hours?|minutes?|people|times|million|billion)\b",
    re.I,
)
_NOISE = ("table of contents", "all rights reserved", "copyright", "isbn", "printed in", "license")


@dataclass(slots=True, frozen=True)
class PageReducerConfig:
    shortlist_k: int = 8
    return_k: int = 3
    w_sem: float = 0.60
    w_idf: float = 0.25
    w_keywords: float = 0.08
    w_numeric: float = 0.03
    w_position: float = 0.02
    w_length: float = 0.02
    w_first_person: float = 0.25  # penalty: memoir/anecdote lines ("I relabel my predicament...")
    length_mu: float = 140.0
    length_sigma: float = 90.0
    require_self_contained: bool = True  # drop sentences that point back ("He...", "This...", "But...")


def _minmax(x: np.ndarray) -> np.ndarray:
    if x.size == 0:
        return x
    lo, hi = float(x.min()), float(x.max())
    if hi - lo < 1e-9:
        return np.zeros_like(x, dtype=np.float32)
    return ((x - lo) / (hi - lo)).astype(np.float32)


def _tokens(s: str) -> list[str]:
    return [m.group(0).lower() for m in _RE_TOKEN.finditer(s)]


def _informativeness(sents: list[str]) -> np.ndarray:
    """Sum of within-page IDF over sqrt(length): favours content-dense sentences."""
    df: dict[str, int] = {}
    tokenized = [_tokens(s) for s in sents]
    for toks in tokenized:
        for t in set(toks):
            df[t] = df.get(t, 0) + 1
    n = len(sents)
    idf = {t: math.log((1 + n) / (1 + c)) + 1.0 for t, c in df.items()}
    vals = [sum(idf[t] for t in toks) / math.sqrt(len(toks)) if toks else 0.0 for toks in tokenized]
    return _minmax(np.array(vals, dtype=np.float32))


def _keyword_bonus(sents: list[str], keywords: list[str]) -> np.ndarray:
    if not keywords:
        return np.zeros(len(sents), dtype=np.float32)
    lows = [s.lower() for s in sents]
    return np.array([min(1.0, 0.34 * sum(k in low for k in keywords)) for low in lows], dtype=np.float32)


def reduce_page(
    sents: list[str],
    vecs: np.ndarray,
    keywords: list[str],
    cfg: PageReducerConfig = PageReducerConfig(),
) -> list[int]:
    """Return indices (in page order) of the page's best candidate sentences."""
    if not sents:
        return []
    # The page's topic comes from all its sentences; only some of them may be picked.
    centroid = vecs.mean(axis=0)
    centroid /= max(float(np.linalg.norm(centroid)), 1e-9)

    keep = [
        i
        for i, s in enumerate(sents)
        if not any(p in s.lower() for p in _NOISE) and (not cfg.require_self_contained or is_self_contained(s))
    ]
    if not keep:
        return []
    sents = [sents[i] for i in keep]
    vecs = vecs[keep]
    n = len(sents)
    semantic = vecs @ centroid

    lengths = np.array([len(s) for s in sents], dtype=np.float32)
    score = (
        cfg.w_sem * semantic
        + cfg.w_idf * _informativeness(sents)
        + cfg.w_keywords * _keyword_bonus(sents, keywords)
        + cfg.w_numeric * np.array([min(1.0, 0.5 * len(_RE_NUM_UNIT.findall(s))) for s in sents])
        + cfg.w_position * (np.linspace(1.0, 0.2, num=n) if n > 1 else np.ones(1))
        + cfg.w_length * np.exp(-((lengths - cfg.length_mu) ** 2) / (2 * cfg.length_sigma**2))
        - cfg.w_first_person * np.array([min(1.0, 8 * first_person_ratio(s)) for s in sents])
    ).astype(np.float32)

    shortlist = np.argsort(score)[::-1][: min(cfg.shortlist_k, n)]
    if len(shortlist) <= cfg.return_k:
        picked = list(shortlist)
    else:
        sub = mmr_select(
            vecs[shortlist],
            relevance=score[shortlist],
            salience=score[shortlist],
            k=cfg.return_k,
            cfg=MMRConfig(alpha=0.5, beta=0.5, gamma=0.45),
        )
        picked = [int(shortlist[j]) for j in sub]
    return sorted(keep[i] for i in picked)
