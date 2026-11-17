"""Adaptive keyphrase extraction (BookAnalyzer's `AdaptiveKeywordExtractor`).

RAKE-style segments + sliding n-grams, a dynamic stop-set learned from document
frequency, and phrase scoring = RAKE word score * IDF * log(1 + tf) * early boost.

Fixes / improvements over the original:
  * the "early appearance" boost now works (the original always passed `{}`),
  * a standard English stop-word list is merged into the dynamic stop-set,
  * results are de-duplicated (a phrase contained in a higher-ranked one is dropped),
  * phrases are capped at 3 words: these are shown to people as tags/keywords.
"""

from __future__ import annotations

import math
import re
from collections import Counter

from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

_RE_SPLIT = re.compile(r"[^\w\-]+", flags=re.U)
_RE_ALNUM = re.compile(r"^(?=.*[A-Za-z])[A-Za-z0-9\-]+$")
_RE_CODE_LINE = re.compile(r"(\bdef\b|\bclass\b|\bimport\b|::|==|!=|->|=>|[{};]|//|/\*)")
_EXTRA_STOP = {
    "chapter", "page", "figure", "table", "section", "also", "like", "just", "really", "said",
    "says", "will", "would", "could", "should", "might", "must", "one", "two", "three", "many",
    "much", "even", "well", "way", "ways", "thing", "things", "make", "made", "get", "got", "lot",
    "example", "examples", "exercise", "exercises", "use", "used", "using", "uses", "time", "times",
    "result", "results", "run", "called", "call", "want", "need", "know", "new", "good", "case",
    "point", "start", "word", "words", "pages", "book", "chapters", "following", "shown",
    "does", "thou", "thee", "thy", "thine", "thyself", "dost", "doth", "hast", "hath", "wilt",
    "shalt", "didst", "art", "unto", "ye", "upon", "shall", "consider",
    # contraction fragments ("don't" -> "don") and generic narrative verbs/nouns
    "did", "don", "didn", "doesn", "isn", "wasn", "aren", "won", "couldn", "wouldn", "shouldn", "haven", "ll",
    "ve", "think", "thought", "day", "days", "year", "years", "old", "went", "came", "told", "asked", "say",
    "tell", "look", "looked", "feel", "felt", "seems", "maybe", "perhaps", "yes", "okay",
    "university press", "press",
}  # fmt: skip
_STOP = frozenset(ENGLISH_STOP_WORDS) | _EXTRA_STOP


class KeywordExtractor:
    def __init__(
        self,
        min_token_len: int = 3,
        max_ngram: int = 3,
        max_df_ratio: float = 0.35,
        freq_mass_cut: float = 0.15,
    ) -> None:
        self.min_token_len = min_token_len
        self.max_ngram = max_ngram
        self.max_df_ratio = max_df_ratio
        self.freq_mass_cut = freq_mass_cut

    # ---------------------------------------------------------------- tokenizing
    def _sentences(self, text: str) -> list[str]:
        out: list[str] = []
        for line in text.splitlines():
            line = line.strip()
            if not line or _RE_CODE_LINE.search(line):
                continue
            out.extend(s.strip() for s in re.split(r"(?<=[.!?])\s+", line) if s.strip())
        return out

    def _tokenize(self, text: str) -> list[str]:
        return [
            t
            for t in _RE_SPLIT.split(text.lower())
            if len(t) >= self.min_token_len and _RE_ALNUM.match(t) and not t.startswith("-")
        ]

    # ------------------------------------------------------------ dynamic stops
    def _dynamic_stopset(self, sent_tokens: list[list[str]]) -> set[str]:
        df: Counter[str] = Counter()
        tf: Counter[str] = Counter()
        for toks in sent_tokens:
            df.update(set(toks))
            tf.update(toks)
        n = max(1, len(sent_tokens))
        stop = {w for w, c in df.items() if c / n > self.max_df_ratio} | set(_STOP)

        total, running, added = sum(tf.values()) or 1, 0, 0
        cap = int(0.30 * max(1, len(tf)))  # never drop more than 30% of the vocabulary
        for w, c in tf.most_common():
            if running / total >= self.freq_mass_cut or added >= cap:
                break
            if w not in stop:
                stop.add(w)
                added += 1
            running += c
        return stop

    # --------------------------------------------------------------- candidates
    def _candidates(self, sent_tokens: list[list[str]], stop: set[str]) -> list[tuple[int, list[str]]]:
        phrases: list[tuple[int, list[str]]] = []
        for pos, toks in enumerate(sent_tokens):
            # RAKE: maximal runs of non-stop tokens
            run: list[str] = []
            for t in [*toks, None]:
                if t is None or t in stop:
                    if 1 <= len(run) <= self.max_ngram:
                        phrases.append((pos, run))
                    run = []
                else:
                    run.append(t)
            # sliding n-grams over the non-stop tokens
            content = [t for t in toks if t not in stop]
            for n in range(2, self.max_ngram + 1):
                phrases.extend((pos, content[i : i + n]) for i in range(len(content) - n + 1))
        return phrases

    def extract(self, text: str, top_k: int = 25) -> list[tuple[str, float]]:
        sentences = self._sentences(text)
        if not sentences:
            return []
        sent_tokens = [self._tokenize(s) for s in sentences]
        stop = self._dynamic_stopset(sent_tokens)
        phrases = self._candidates(sent_tokens, stop)
        if not phrases:
            return []

        n_sents = len(sentences)
        min_count = 1 if n_sents < 120 else 2 if n_sents < 400 else 3
        df: Counter[str] = Counter()
        for toks in sent_tokens:
            df.update(set(toks))
        idf = {w: 1.0 + math.log((1.0 + n_sents) / (1.0 + c)) for w, c in df.items()}

        tf: Counter[str] = Counter()
        degree: Counter[str] = Counter()
        phrase_tf: Counter[str] = Counter()
        earliest: dict[str, int] = {}
        # RAKE runs and sliding n-grams overlap; count a phrase once per sentence.
        unique = {(pos, tuple(ph)) for pos, ph in phrases}
        for pos, ph in sorted(unique):
            tf.update(ph)
            for w in set(ph):
                degree[w] += len(ph) - 1
            key = " ".join(ph)
            phrase_tf[key] += 1
            earliest.setdefault(key, pos)

        word_score = {w: ((degree[w] + 1.0) / max(1, tf[w])) * idf.get(w, 1.0) for w in tf}

        scores: dict[str, float] = {}
        for key, count in phrase_tf.items():
            words = key.split()
            if len(set(words)) != len(words) or count < min_count:
                continue  # repeated words or rare phrases are noise at book scale
            base = sum(word_score[w] for w in words) / len(words)
            length_boost = 1.0 + 0.5 * math.log(len(words))
            # Stronger-than-log frequency: recurring concepts should beat rare long phrases,
            # which RAKE's degree score otherwise favours (e.g. names in acknowledgements).
            freq_boost = float(count) ** 0.6
            early_boost = 1.0 + 0.35 * (1.0 - earliest[key] / n_sents)
            scores[key] = base * length_boost * freq_boost * early_boost

        ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
        return _dedupe(ranked, top_k)


def _dedupe(ranked: list[tuple[str, float]], top_k: int) -> list[tuple[str, float]]:
    """Drop phrases that overlap a higher-ranked phrase (substring either way)."""
    out: list[tuple[str, float]] = []
    for phrase, score in ranked:
        padded = f" {phrase} "
        if any(padded in f" {kept} " or f" {kept} " in padded for kept, _ in out):
            continue
        out.append((phrase, score))
        if len(out) >= top_k:
            break
    return out


def extract_keywords(text: str, top_k: int = 25, max_ngram: int = 3) -> list[str]:
    return [phrase for phrase, _ in KeywordExtractor(max_ngram=max_ngram).extract(text, top_k=top_k)]
