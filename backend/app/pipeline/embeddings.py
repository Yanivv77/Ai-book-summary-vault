"""Sentence/passage embedders.

BookAnalyzer used sentence-transformers (torch, ~2 GB). We swap in fastembed
(ONNX runtime, CPU only, ~100 MB) so the pipeline runs comfortably on a small VPS.
All embedders return L2-normalised float32 matrices, which the summarizer relies on
(cosine similarity == dot product).
"""

from __future__ import annotations

import threading
from typing import ClassVar, Protocol

import numpy as np


class Embedder(Protocol):
    dim: int

    def embed(self, texts: list[str]) -> np.ndarray: ...


def _l2_normalize(x: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(x, axis=1, keepdims=True)
    return (x / np.maximum(norms, 1e-9)).astype(np.float32)


class FastEmbedEmbedder:
    """Dense embeddings via fastembed. The model is loaded lazily once per process."""

    _lock: ClassVar[threading.Lock] = threading.Lock()
    _models: ClassVar[dict[str, object]] = {}

    def __init__(self, model_name: str = "BAAI/bge-base-en-v1.5", cache_dir: str | None = None) -> None:
        from fastembed import TextEmbedding

        self.model_name = model_name
        self.cache_dir = cache_dir
        known = {m["model"]: m["dim"] for m in TextEmbedding.list_supported_models()}
        self.dim = known.get(model_name, 768)

    def _model(self):
        with self._lock:
            model = self._models.get(self.model_name)
            if model is None:
                from fastembed import TextEmbedding

                model = TextEmbedding(model_name=self.model_name, cache_dir=self.cache_dir)
                self._models[self.model_name] = model
            return model

    def embed(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        # Batches are padded to their longest text, so embedding length-sorted
        # input is several times faster on mixed-length sentences.
        order = np.argsort([len(t) for t in texts], kind="stable")
        sorted_vecs = np.array(list(self._model().embed([texts[i] for i in order], batch_size=32)), dtype=np.float32)
        vectors = np.empty_like(sorted_vecs)
        vectors[order] = sorted_vecs
        self.dim = int(vectors.shape[1])
        return _l2_normalize(vectors)


class HashingEmbedder:
    """Deterministic, dependency-light embedder for tests and offline fallbacks."""

    def __init__(self, dim: int = 768) -> None:
        from sklearn.feature_extraction.text import HashingVectorizer

        self.dim = dim
        self._vectorizer = HashingVectorizer(
            n_features=dim, ngram_range=(1, 2), alternate_sign=False, stop_words="english"
        )

    def embed(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        matrix = self._vectorizer.transform(texts).toarray().astype(np.float32)
        return _l2_normalize(matrix)
