"""BookAnalyzer's hybrid summarization pipeline (TextRank + MMR + embeddings).

Framework-free: depends only on numpy/scikit-learn/pypdf/ebooklib and an `Embedder`.
"""

from .analyzer import BookAnalyzer
from .embeddings import Embedder, FastEmbedEmbedder, HashingEmbedder
from .extract import ExtractionError
from .types import BookAnalysis, ChapterAnalysis

__all__ = [
    "BookAnalysis",
    "BookAnalyzer",
    "ChapterAnalysis",
    "Embedder",
    "ExtractionError",
    "FastEmbedEmbedder",
    "HashingEmbedder",
]
