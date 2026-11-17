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
    # URLs (also as PDFs break them: "http: // site. org"), credits, citations.
    return not re.search(
        r"https?\s*:\s*/\s*/|www\s*\.|\.\s?(com|org|net|io)\b|\bdoi\b|\bISBN\b|^(credit|source|photo|figure|fig)\b|\(\d{4}\)\.\s*$",
        s,
        re.I,
    )


# --------------------------------------------------------------- context check
# A summary sentence must make sense on its own. Sentences that open by pointing back at
# something the reader hasn't seen ("He…", "This observation…", "But…", "Or maybe…") read
# as non sequiturs once lifted out of the book, so they are not summary candidates.
_DANGLING_FIRST = frozenset(
    [
        # pronouns and demonstratives that need an antecedent
        "he", "she", "him", "her", "his", "hers", "it", "its", "they", "them", "their", "theirs",
        "this", "that", "these", "those", "such", "both", "either", "neither", "which", "whose",
        # connectives that continue an earlier thought
        "but", "and", "or", "so", "yet", "nor", "also", "then", "thus", "hence", "however", "therefore",
        "still", "instead", "besides", "moreover", "furthermore", "meanwhile", "otherwise", "indeed",
        "likewise", "similarly", "nevertheless", "nonetheless", "accordingly", "consequently", "anyway",
        "again", "later", "afterward", "afterwards", "maybe", "perhaps",
        # replies
        "yes", "no", "okay",
    ]
)  # fmt: skip
_DANGLING_OPENERS = (
    "for this", "in this", "at this", "by this", "with this", "from this", "of this", "to this",
    "in that", "at that", "after that", "before that", "because of this", "as a result",
    "on the other hand", "in other words", "for example", "for instance", "even so", "that is",
    "in turn", "in fact", "as such", "the latter", "the former", "the same", "the other",
    "the next", "the first", "the second", "the third", "the last", "the following", "not only that",
)  # fmt: skip
_RE_DIALOGUE = re.compile(
    r"[\"”']\s*,?\s*(he|she|they|i|we|you)\s+(said|says|asked|asks|replied|replies|told|tells)\b", re.I
)
_RE_FIRST_WORDS = re.compile(r"[A-Za-z']+")
_RE_FIRST_PERSON = re.compile(r"\b(I|me|my|mine|myself)\b")
# "he/she/his/her" with no name before it in the sentence: the referent is in an earlier sentence.
_RE_THIRD_PERSON = re.compile(r"\b(he|she|him|her|his|hers|himself|herself)\b", re.I)
_RE_NAME = re.compile(r"\b[A-Z][a-z]{2,}")
_RE_INLINE_ATTRIBUTION = re.compile(r",\s*(he|she|they)\s+(said|says|wrote|writes|argued|argues|noted|notes),", re.I)
_RE_BACK_REFERENCE = re.compile(
    r"\b(do|did|does|doing|like|about|from|with|of)\s+(that|this|it|them|so)\b[.,;:]?$"
    r"|\b(do|did|does|doing) (that|this|so)\b",
    re.I,
)


def _unresolved_third_person(s: str) -> bool:
    match = _RE_THIRD_PERSON.search(s)
    if not match:
        return False
    # A name before the pronoun resolves it. Mid-sentence capitals are names; the first word is
    # capitalised anyway, so it only counts when rare as an ordinary word ("Gandhi", not "Death").
    names = (m for m in _RE_NAME.finditer(s[: match.start()]) if m.start() > 0 or _is_rare_word(m.group(0)))
    return next(names, None) is None


def _is_rare_word(word: str) -> bool:
    from wordfreq import zipf_frequency

    return zipf_frequency(word.lower(), "en") < 4.0


def is_self_contained(sentence: str) -> bool:
    """True when a sentence can be read without the sentences before it."""
    s = sentence.strip().lstrip("\"'“‘(").strip()
    words = [w.lower() for w in _RE_FIRST_WORDS.findall(s[:80])]
    if not words:
        return False
    if words[0] in _DANGLING_FIRST:
        return False
    opening = " ".join(words[:5])
    if any(opening == o or opening.startswith(o + " ") for o in _DANGLING_OPENERS):
        return False
    if _RE_DIALOGUE.search(s) or _RE_INLINE_ATTRIBUTION.search(s):
        return False
    if _RE_BACK_REFERENCE.search(s):
        return False
    return not _unresolved_third_person(s)


def first_person_ratio(sentence: str) -> float:
    """Share of words that are I/me/my: anecdote and memoir lines make weak summary sentences."""
    words = _RE_FIRST_WORDS.findall(sentence)
    return len(_RE_FIRST_PERSON.findall(sentence)) / max(1, len(words))


def quality_sentences(text: str) -> list[str]:
    """Sentences that are complete, prose-like and summary-worthy."""
    return [s for s in split_sentences(text) if is_quality_sentence(s)]
