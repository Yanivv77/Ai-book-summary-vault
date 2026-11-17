"""End-to-end book analysis: BookAnalyzer's `process_book`, cleaned up.

    extract -> clean pages -> quality sentences -> embed once
      -> page reducer (best candidates per page)
      -> chapter detection (outline / headings / topic shifts)
      -> hybrid TextRank + MMR per chapter and for the whole book
      -> keywords (book + per chapter)

The result is a plain `BookAnalysis`; persistence and the optional LLM polish
live in the service layer.
"""

from __future__ import annotations

import logging
import math
import re
import time
from collections.abc import Callable
from pathlib import Path

import numpy as np

from .cleaner import compact_code_text, compact_pdf_text, quality_sentences
from .embeddings import Embedder
from .extract import ExtractionError, extract_document
from .keywords import extract_keywords
from .page_reducer import PageReducerConfig, reduce_page
from .structure import detect_sections
from .summarizer import MMRConfig, hybrid_select, mmr_select
from .types import BookAnalysis, ChapterAnalysis, Chunk, ContentType, Section

log = logging.getLogger(__name__)

ProgressFn = Callable[[str], None]

_RE_CODE_HINT = re.compile(r"[{};]|==|!=|=>|->|::|\bdef\b|\bimport\b|\breturn\b|\bclass\b|^\s*(#|//|>>>)")
CONTEXT_SENTENCES = 12  # per chapter, for the AI rewrite
PASSAGE_CHARS = 1000
MIN_PASSAGE_CHARS = 200


def _passages(chunks: list[Chunk]) -> list[Chunk]:
    """Split pages into ~PASSAGE_CHARS retrieval passages on paragraph/line boundaries."""
    out: list[Chunk] = []
    for chunk in chunks:
        if chunk.content_type == "code":
            continue
        buf = ""
        for piece in re.split(r"\n+", chunk.text):
            if buf and len(buf) + len(piece) > PASSAGE_CHARS:
                out.append(Chunk(chunk.page_number, buf.strip(), chunk.content_type))
                buf = ""
            buf = f"{buf} {piece}" if buf else piece
        if len(buf.strip()) >= MIN_PASSAGE_CHARS or (buf.strip() and not out):
            out.append(Chunk(chunk.page_number, buf.strip()[: PASSAGE_CHARS * 2], chunk.content_type))
        elif buf.strip() and out and out[-1].page_number == chunk.page_number:
            out[-1].text = f"{out[-1].text} {buf.strip()}"
    return [c for c in out if len(c.text) >= MIN_PASSAGE_CHARS]


def _code_score(text: str) -> float:
    """BookAnalyzer `code_score_text`: share of code-like lines + mean non-alpha ratio."""
    lines = [ln for ln in text.splitlines() if ln.strip()][:20]
    if not lines:
        return 0.0

    def nonalpha(s: str) -> float:
        return sum(1 for ch in s if not ch.isalpha() and not ch.isspace()) / max(1, len(s))

    code_like = sum(1 for ln in lines if _RE_CODE_HINT.search(ln) or nonalpha(ln) > 0.45)
    mean_na = sum(nonalpha(ln) for ln in lines) / len(lines)
    return float(min(1.0, 0.7 * code_like / len(lines) + 0.3 * min(1.0, mean_na)))


def _content_type(score: float) -> ContentType:
    return "code" if score >= 0.65 else "semi" if score >= 0.45 else "prose"


_RE_FRONT_TITLE = re.compile(r"^\s*(preface|foreword|introduction to the .* edition|note on the text)\b", re.I)


def _is_front_matter(section: Section) -> bool:
    """Sections kept as chapters but excluded from the book-level summary/keywords."""
    return section.kind == "front" or bool(_RE_FRONT_TITLE.match(section.title))


def _paragraph_target(n_pages: int) -> int:
    """Book summary length: ~1 sentence per 20 pages, between 8 and 18."""
    return max(8, min(18, round(n_pages / 20)))


def _chapter_target(n_candidates: int, n_pages: int) -> int:
    return max(3, min(7, round(math.sqrt(n_candidates)), max(3, n_pages // 4)))


class BookAnalyzer:
    def __init__(self, embedder: Embedder, reducer: PageReducerConfig | None = None) -> None:
        self.embedder = embedder
        self.reducer = reducer or PageReducerConfig()

    def analyze(self, path: str | Path, progress: ProgressFn | None = None) -> BookAnalysis:
        started = time.perf_counter()
        last = [started, ""]

        def report(stage: str) -> None:
            now = time.perf_counter()
            if last[1]:
                log.info("stage %s took %.1fs", last[1], now - last[0])
            last[0], last[1] = now, stage
            if progress:
                progress(stage)

        report("extracting")
        doc = extract_document(path)

        # 1) clean pages, classify content type, collect quality sentences
        chunks: list[Chunk] = []
        page_sents: list[list[str]] = []
        for page in doc.pages:
            raw = page.text.strip()
            if not raw:
                continue
            score = _code_score(raw)
            ctype = _content_type(score)
            text = compact_code_text(raw) if ctype == "code" else compact_pdf_text(raw)
            chunks.append(Chunk(page.number, text, ctype, round(score, 3)))
            page_sents.append([] if ctype == "code" else quality_sentences(text))

        if not any(page_sents):
            raise ExtractionError("Could not find enough readable prose to summarize this document.")

        # 2) embed every candidate sentence once
        report("embedding")
        flat = [s for sents in page_sents for s in sents]
        flat_vecs = self.embedder.embed(flat)
        offsets = np.cumsum([0] + [len(s) for s in page_sents])
        log.info("embedded %d candidate sentences", len(flat))

        # 3) chapters (outline / headings / topic shifts over page centroids)
        dim = flat_vecs.shape[1] if flat_vecs.size else self.embedder.dim
        page_vectors = np.zeros((len(chunks), dim), dtype=np.float32)
        for i in range(len(chunks)):
            if offsets[i + 1] > offsets[i]:
                page_vectors[i] = flat_vecs[offsets[i] : offsets[i + 1]].mean(axis=0)
        sections = [
            s
            for s in detect_sections(chunks, doc.outline, page_vectors)
            if not (s.kind == "front" and s.end_page - s.start_page < 6)
        ]
        body_pages = {c.page_number for s in sections if not _is_front_matter(s) for c in s.chunks}

        report("keywords")
        body_text = "\n".join(c.text for c in chunks if c.content_type != "code" and c.page_number in body_pages)
        keywords = extract_keywords(body_text, top_k=40)

        # 4) page reducer: best candidates per page (with their vectors)
        report("summarizing")
        cand_vecs: dict[int, np.ndarray] = {}
        for i, (chunk, sents) in enumerate(zip(chunks, page_sents, strict=True)):
            vecs = flat_vecs[offsets[i] : offsets[i + 1]]
            picked = reduce_page(sents, vecs, keywords[:20], self.reducer)
            chunk.candidates = [sents[j] for j in picked]
            if picked:
                cand_vecs[chunk.page_number] = vecs[picked]

        # 5) chapter summaries
        chapters = [c for c in (self._summarize_section(s, cand_vecs) for s in sections) if c]

        # 6) whole-book summary: body chapters only, capped per chapter for coverage
        body = [s for s in sections if not _is_front_matter(s)] or sections
        pool, pool_vecs, groups = self._pool(body, cand_vecs)
        target = _paragraph_target(len(doc.pages))
        # Spread the summary over the chapters as evenly as its length allows
        # (16 sentences over 16 chapters = one each), so no part of the book is skipped.
        n_groups = max(1, len(set(groups)))
        per_chapter = max(1, math.ceil(target / n_groups))
        result = hybrid_select(pool_vecs, target, group_ids=groups, per_group_cap_ratio=per_chapter / target)
        summary = [pool[i] for i in result.indices]
        key_points = self._key_points(pool, pool_vecs, result.salience)

        report("done")

        log.info(
            "analyzed %s: %d pages, %d chapters, %d candidate sentences in %.1fs",
            Path(path).name, len(doc.pages), len(chapters), len(pool), time.perf_counter() - started,
        )  # fmt: skip
        return BookAnalysis(
            title=doc.title,
            author=doc.author,
            page_count=len(doc.pages),
            summary_sentences=summary,
            key_points=key_points,
            keywords=keywords[:15],
            chapters=chapters,
            # Retrieval passages are split here but embedded separately (`embed_passages`):
            # it is the slowest step and the summary shouldn't wait for it.
            chunks=_passages(chunks),
        )

    def embed_passages(self, passages: list[Chunk]) -> list[list[float]]:
        """Embeddings for retrieval (pgvector). Slow on big books; run after the summary is saved."""
        started = time.perf_counter()
        vectors = self.embedder.embed([p.text for p in passages])
        log.info("embedded %d passages in %.1fs", len(passages), time.perf_counter() - started)
        return [v.tolist() for v in vectors]

    # ---------------------------------------------------------------- helpers
    @staticmethod
    def _section_pool(section: Section, cand_vecs: dict[int, np.ndarray]) -> tuple[list[str], np.ndarray, list[int]]:
        sents: list[str] = []
        vecs: list[np.ndarray] = []
        pages: list[int] = []
        for chunk in section.chunks:
            if chunk.page_number in cand_vecs:
                sents.extend(chunk.candidates)
                vecs.append(cand_vecs[chunk.page_number])
                pages.extend([chunk.page_number] * len(chunk.candidates))
        matrix = np.vstack(vecs) if vecs else np.zeros((0, 1), dtype=np.float32)
        return sents, matrix, pages

    def _summarize_section(self, section: Section, cand_vecs: dict[int, np.ndarray]) -> ChapterAnalysis | None:
        sents, vecs, pages = self._section_pool(section, cand_vecs)
        if not sents:
            return None
        n_pages = section.end_page - section.start_page + 1
        k = _chapter_target(len(sents), n_pages)
        result = hybrid_select(vecs, k, group_ids=pages, per_group_cap_ratio=0.4)
        # A wider, still non-redundant selection as material for the AI rewrite.
        context = hybrid_select(vecs, min(CONTEXT_SENTENCES, len(sents)), group_ids=pages, per_group_cap_ratio=0.3)
        text = "\n".join(c.text for c in section.chunks if c.content_type != "code")
        return ChapterAnalysis(
            title=section.title,
            start_page=section.start_page,
            end_page=section.end_page,
            summary_sentences=[sents[i] for i in result.indices],
            # Short texts make one-off 3-word phrases look significant; cap at 2 words.
            keywords=extract_keywords(text, top_k=6, max_ngram=2),
            context_sentences=[sents[i] for i in context.indices],
        )

    def _pool(
        self, sections: list[Section], cand_vecs: dict[int, np.ndarray]
    ) -> tuple[list[str], np.ndarray, list[int]]:
        sents: list[str] = []
        vecs: list[np.ndarray] = []
        groups: list[int] = []
        for gi, section in enumerate(sections):
            s, v, _ = self._section_pool(section, cand_vecs)
            if s:
                sents.extend(s)
                vecs.append(v)
                groups.extend([gi] * len(s))
        matrix = np.vstack(vecs) if vecs else np.zeros((0, self.embedder.dim), dtype=np.float32)
        return sents, matrix, groups

    @staticmethod
    def _key_points(pool: list[str], vecs: np.ndarray, salience: np.ndarray, k: int = 6) -> list[str]:
        """Most central yet mutually diverse statements (pure TextRank-led MMR)."""
        if not pool:
            return []
        idx = mmr_select(vecs, relevance=salience, salience=salience, k=k, cfg=MMRConfig(0.5, 0.5, 0.7))
        return [pool[i] for i in idx]
