"""Text normalisation and sentence segmentation.

Ported from BookAnalyzer's `TextCleaner`. Kept: unicode/hyphenation/line-join
normalisation, code-block compaction, abbreviation-aware sentence splitting and
the quality filter. Changed:
  * dropped textbook-specific regex hacks (numpy repair, `Chapter\\n1` -> `Chapter_1`)
    that corrupted headings in general books,
  * short unterminated lines (headings, running heads) are treated as hard
    boundaries so they no longer get glued onto the next sentence,
  * English-only abbreviation list (the original mixed Polish and English).
"""

from __future__ import annotations

import html
import re

_RE_SOFTS = re.compile(r"[­​﻿]")
_RE_TRAIL_HYPH_NL = re.compile(r"(\w)-\s*\n\s*(\w)")
_RE_JOIN_NO_PUNCT_NL = re.compile(r"(?<![.!?:;])[ \t]*\n[ \t]*(?=[a-z(\"'\[])")
_RE_MULTI_NL = re.compile(r"\n\s*\n+")
_RE_CODEY_LINE = re.compile(
    r"[{}\[\]();=:></*\\]|^\s*(def|class|for|while|if|elif|else|try|except|import|from|return)\b"
)

_ABBR = r"mr|mrs|ms|dr|prof|sr|jr|st|inc|ltd|co|corp|vs|etc|e\.g|i\.e|fig|no|vol|ch|pp|approx|cf|al"
_RE_ABBR_END = re.compile(rf"\b(?:{_ABBR})\.$", re.I)
_RE_INITIAL_END = re.compile(r"\b[A-Z]\.$")
_RE_SENT_BOUNDARY = re.compile(r"(?:(?<=[.!?])|(?<=[.!?][\"')\]]))\s+(?=[\"'(\[]?[A-Z0-9])")
_RE_CODE_IN_SENTENCE = re.compile(r">>>|\b\w+\([^)]*\)|==|!=|\bdef \w|\bimport \w|[{};]|\w+\.\w+\(|\[\d*:\d*\]")
_TERMINALS = (".", "!", "?", "…", '."', '?"', '!"', ".'", ".)")


def compact_pdf_text(text: str) -> str:
    """Normalise raw extracted PDF text while keeping meaningful line breaks."""
    if not text:
        return ""
    t = html.unescape(text)
    t = t.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
    t = t.replace("–", "-").replace("—", " - ").replace(" ", " ")
    t = t.replace("ﬁ", "fi").replace("ﬂ", "fl")
    t = _RE_SOFTS.sub("", t)
    t = _RE_TRAIL_HYPH_NL.sub(r"\1\2", t)
    t = _RE_JOIN_NO_PUNCT_NL.sub(" ", t)
    t = re.sub(r",[ \t]*\n[ \t]*", ", ", t)
    t = re.sub(r"[ \t]+([,;:.)\]}!?%])", r"\1", t)
    t = re.sub(r"([(\[{])[ \t]+", r"\1", t)
    lines = [re.sub(r"[ \t]{2,}", " ", ln).strip() for ln in t.splitlines()]
    t = "\n".join(lines)
    return _RE_MULTI_NL.sub("\n\n", t).strip()


def compact_code_text(text: str) -> str:
    """Collapse code-ish blocks into single lines (BookAnalyzer's `compact_code_text`)."""
    if not text:
        return ""
    out: list[str] = []
    for block in re.split(r"\n{2,}", text.strip()):
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if not lines:
            continue
        codeish = sum(1 for ln in lines if _RE_CODEY_LINE.search(ln)) >= max(1, len(lines) // 2)
        joined = " ".join(lines)
        if codeish:
            joined = re.sub(r"\s+([,;:.)\]}!?%])", r"\1", joined)
            joined = re.sub(r"([(\[{])\s+", r"\1", joined)
            joined = re.sub(r"[ \t]{2,}", " ", joined)
        out.append(joined.strip())
    return "\n\n".join(out)


def _is_terminated(line: str) -> bool:
    return line.rstrip().endswith(_TERMINALS)


_RE_HEADING_START = re.compile(r"^(chapter|part|section|appendix|\d+(\.\d+)*\.?\s)\b", re.I)


def _is_heading_like(line: str) -> bool:
    """Short, unterminated, title-cased / numbered lines (headings, running heads, captions)."""
    if len(line) >= 80 or _is_terminated(line) or line.endswith((",", ";", "-", ":")):
        return False
    if line.isupper() or _RE_HEADING_START.match(line) or line.isdigit():
        return True
    words = [w for w in re.findall(r"[A-Za-z][\w']*", line) if len(w) > 3]
    return bool(words) and sum(w[0].isupper() for w in words) / len(words) >= 0.7


def split_sentences(text: str) -> list[str]:
    """Abbreviation-aware sentence splitter.

    Lines that are short and unterminated (headings, captions, running heads) are
    split off as their own fragments; the quality filter later drops them.
    """
    if not text or not text.strip():
        return []
    # Bullets / list markers start a new item.
    text = re.sub(r"\s*[•●▪◦]\s*", "\n\n", text)

    # 1) Build paragraphs, breaking at heading-like lines.
    blocks: list[str] = []
    buf: list[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            if buf:
                blocks.append(" ".join(buf))
                buf = []
            continue
        if _is_heading_like(line):
            # heading-ish: flush what we have, emit the line alone
            if buf:
                blocks.append(" ".join(buf))
                buf = []
            blocks.append(line)
            continue
        buf.append(line)
    if buf:
        blocks.append(" ".join(buf))

    # 2) Split each block on sentence boundaries, re-joining after abbreviations.
    sentences: list[str] = []
    for block in blocks:
        parts = [p.strip() for p in _RE_SENT_BOUNDARY.split(block) if p.strip()]
        fixed: list[str] = []
        for part in parts:
            if fixed and (_RE_ABBR_END.search(fixed[-1]) or _RE_INITIAL_END.search(fixed[-1])):
                fixed[-1] = f"{fixed[-1]} {part}"
            else:
                fixed.append(part)
        sentences.extend(fixed)
    return sentences


def is_quality_sentence(
    sentence: str,
    min_chars: int = 50,
    max_chars: int = 340,
    min_alpha_ratio: float = 0.65,
) -> bool:
    """BookAnalyzer's `filter_quality_sentences` criteria, applied to one sentence."""
    s = sentence.strip()
    length = len(s)
    if length < min_chars or length > max_chars:
        return False
    if not (s[0].isupper() or s[0] in "\"'("):
        return False
    if not _is_terminated(s):
        return False
    alpha = sum(1 for c in s if c.isalpha())
    if alpha < length * min_alpha_ratio:
        return False
    # Drop inline code, citations / reference-list entries and URLs.
    if _RE_CODE_IN_SENTENCE.search(s):
        return False
    return not re.search(r"https?://|www\.|\bdoi\b|\bISBN\b|\(\d{4}\)\.\s*$", s, re.I)


def quality_sentences(text: str) -> list[str]:
    """Sentences that are complete, prose-like and summary-worthy."""
    return [s for s in split_sentences(text) if is_quality_sentence(s)]
