"""Chapter / section detection.

Strategy (best signal first):
  1. **Outline**: the PDF bookmarks / EPUB table of contents, when it looks like a
     real chapter list. This is new and is by far the most reliable signal.
  2. **Explicit chapter headings** ("Chapter 3", "Part II", ...) found at the top
     of pages, after removing running heads. (BookAnalyzer `_find_headers`.)
  3. **Fused heuristics**: headings + topic-shift boundaries from page-embedding
     similarity, with a minimum gap and small-section merging.
     (BookAnalyzer `_fuse_boundaries` / `_topic_boundaries` / `_merge_small_sections`.)

Front/back matter (contents, copyright, index, ...) is dropped from the chapter list.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

import numpy as np

from .types import Chunk, OutlineEntry, Section

_RE_CHAPTER = re.compile(r"^\s*(?:chapter|part|book)\s+(?:[ivxlcdm]+|\d+|[a-z]+)\b.*$", re.I)
_RE_H1_ALLCAPS = re.compile(r"^[A-Z][A-Z \-:,'&]{6,}$")
_RE_H1_NUM = re.compile(r"^\s*\d{1,2}\.?\s+[A-Z][\w\-' ,:]{4,}$")
_RE_APPENDIX = re.compile(r"^\s*appendix\s+(?:[A-Z]|\d+)\b.*$", re.I)
_RE_PAGENO = re.compile(r"^(?:page\s+)?\d+$|^-\s*\d+\s*-$", re.I)
_SKIP_TITLES = re.compile(
    r"^(cover|title( page)?|half title|copyright|contents|table of contents|dedication|epigraph|"
    r"also by|praise for|about the (author|publisher)|index|(selected |select )?bibliography|references|"
    r"notes|endnotes|sources|works cited|"
    r"acknowledg(e)?ments?|other books|newsletter|sign up|landmarks|list of (figures|tables)|"
    r"glossary|further reading|credits|permissions|colophon|imprint|uncopyright|license|"
    r"about this (e)?book|transcriber'?s note)\b",
    re.I,
)


@dataclass(slots=True, frozen=True)
class StructureConfig:
    running_top_lines: int = 2
    running_min_freq: float = 0.08
    min_header_len: int = 4
    max_header_len: int = 120
    min_gap_pages: int = 5
    topic_window: int = 4
    topic_mad_scale: float = 1.2
    min_section_pages: int = 3
    min_chapter_headers: int = 3


def is_skippable_title(title: str) -> bool:
    return bool(_SKIP_TITLES.match(title.strip()))


def detect_sections(
    chunks: list[Chunk],
    outline: list[OutlineEntry],
    page_vectors: np.ndarray | None = None,
    cfg: StructureConfig = StructureConfig(),
) -> list[Section]:
    """Split page chunks into chapter-like sections (always returns >= 1 section)."""
    if not chunks:
        return []
    sections = (
        _from_outline(chunks, outline)
        or _from_chapter_headings(chunks, cfg)
        or _from_heuristics(chunks, page_vectors, cfg)
    )
    kept = [s for s in sections if not is_skippable_title(s.title)]
    return kept or sections


# ------------------------------------------------------------------- 1. outline
def _from_outline(chunks: list[Chunk], outline: list[OutlineEntry]) -> list[Section]:
    entries: list[OutlineEntry] = []
    for e in outline:
        if entries and entries[-1].page == e.page:
            # Several bookmarks on one page: keep the more descriptive non-skippable one.
            if is_skippable_title(entries[-1].title) and not is_skippable_title(e.title):
                entries[-1] = e
            continue
        entries.append(e)
    content = [e for e in entries if not is_skippable_title(e.title)]
    if len(content) < 2:
        return []
    return _sections_from_starts(chunks, [(e.page, e.title, "chapter") for e in entries])


# ------------------------------------------------------- 2. explicit headings
def _top_lines(chunk: Chunk, running: set[str], n: int = 6) -> list[str]:
    lines = [ln.strip() for ln in chunk.text.split("\n") if ln.strip()]
    return [ln for ln in lines[:n] if ln not in running and not _RE_PAGENO.match(ln)]


def _running_heads(chunks: list[Chunk], cfg: StructureConfig) -> set[str]:
    counts: Counter[str] = Counter()
    for ch in chunks:
        lines = [ln.strip() for ln in ch.text.split("\n") if ln.strip()]
        candidates = lines[: cfg.running_top_lines] + lines[-cfg.running_top_lines :]
        for ln in set(candidates):
            if cfg.min_header_len <= len(ln) <= cfg.max_header_len and not _RE_PAGENO.match(ln):
                counts[re.sub(r"\d+", "#", ln)] += 1
    threshold = max(3, int(cfg.running_min_freq * len(chunks)))
    frequent = {ln for ln, c in counts.items() if c >= threshold}
    return {
        ln.strip()
        for ch in chunks
        for ln in ch.text.split("\n")[:3] + ch.text.split("\n")[-3:]
        if re.sub(r"\d+", "#", ln.strip()) in frequent
    }


def _from_chapter_headings(chunks: list[Chunk], cfg: StructureConfig) -> list[Section]:
    running = _running_heads(chunks, cfg)
    starts: list[tuple[int, str, str]] = []
    for ch in chunks:
        top = _top_lines(ch, running)
        for i, line in enumerate(top[:3]):
            if _RE_CHAPTER.match(line) and len(line) <= cfg.max_header_len:
                # "Chapter 3" alone on a line: append the following title line if present.
                title = line
                if len(line) < 14 and i + 1 < len(top) and len(top[i + 1]) < 90:
                    title = f"{line}: {top[i + 1]}"
                starts.append((ch.page_number, title, "chapter"))
                break
    starts = _dedupe_starts(starts, gap=2)
    if len(starts) < cfg.min_chapter_headers:
        return []
    return _sections_from_starts(chunks, starts)


# ---------------------------------------------------------- 3. fused heuristics
def _from_heuristics(chunks: list[Chunk], page_vectors: np.ndarray | None, cfg: StructureConfig) -> list[Section]:
    n = len(chunks)
    if n <= cfg.min_section_pages * 2:
        return [Section("Full text", chunks[0].page_number, chunks[-1].page_number, chunks, "document")]

    running = _running_heads(chunks, cfg)
    header_idx: dict[int, str] = {}
    for i, ch in enumerate(chunks):
        top = _top_lines(ch, running)
        for line in top[:3]:
            if _RE_APPENDIX.match(line) or _RE_H1_ALLCAPS.match(line) or _RE_H1_NUM.match(line):
                header_idx[i] = line[: cfg.max_header_len]
                break

    topic = _topic_boundaries(page_vectors, cfg) if page_vectors is not None else []
    candidates = sorted({0, *header_idx.keys(), *topic})
    cuts = [candidates[0]]
    for c in candidates[1:]:
        if c - cuts[-1] >= cfg.min_gap_pages and n - c >= cfg.min_section_pages:
            cuts.append(c)

    starts = []
    for idx in cuts:
        title = header_idx.get(idx) or _fallback_title(chunks[idx], running) or f"Part {len(starts) + 1}"
        starts.append((chunks[idx].page_number, title, "section" if idx in header_idx else "segment"))
    return _sections_from_starts(chunks, starts)


def _topic_boundaries(vectors: np.ndarray, cfg: StructureConfig) -> list[int]:
    """Local minima of windowed page-to-page similarity (BookAnalyzer `_topic_boundaries`)."""
    n = int(vectors.shape[0])
    w = cfg.topic_window
    if n < 2 * w + 2:
        return []
    sims = []
    for i in range(n - 1):
        a = vectors[max(0, i - w + 1) : i + 1].mean(axis=0)
        b = vectors[i + 1 : min(n, i + 1 + w)].mean(axis=0)
        sims.append(float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9)))
    s = np.array(sims, dtype=np.float32)
    med = float(np.median(s))
    mad = float(np.median(np.abs(s - med))) + 1e-9
    thr = med - cfg.topic_mad_scale * mad
    # boundary after page i => next section starts at index i + 1
    return [i + 1 for i in range(1, len(s) - 1) if s[i - 1] > s[i] < s[i + 1] and s[i] < thr]


def _fallback_title(chunk: Chunk, running: set[str]) -> str | None:
    for line in _top_lines(chunk, running):
        if 4 <= len(line) <= 80 and not line.endswith((".", ",")):
            return line
    return None


# --------------------------------------------------------------------- helpers
def _dedupe_starts(starts: list[tuple[int, str, str]], gap: int) -> list[tuple[int, str, str]]:
    out: list[tuple[int, str, str]] = []
    for page, title, kind in sorted(starts):
        if out and (page - out[-1][0] <= gap or out[-1][1].lower() == title.lower()):
            continue
        out.append((page, title, kind))
    return out


def _sections_from_starts(chunks: list[Chunk], starts: list[tuple[int, str, str]]) -> list[Section]:
    """Assign every page chunk to the latest section start at or before it."""
    starts = sorted(starts, key=lambda s: s[0])
    first_page = chunks[0].page_number
    if not starts or starts[0][0] > first_page:
        starts.insert(0, (first_page, "Opening", "front"))

    sections: list[Section] = []
    for i, (page, title, kind) in enumerate(starts):
        end = starts[i + 1][0] - 1 if i + 1 < len(starts) else chunks[-1].page_number
        members = [c for c in chunks if page <= c.page_number <= end]
        if not members:
            continue
        sections.append(Section(title=title, start_page=page, end_page=max(page, end), chunks=members, kind=kind))
    return sections
