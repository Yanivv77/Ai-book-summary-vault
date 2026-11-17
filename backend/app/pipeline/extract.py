"""Document text extraction for PDF and EPUB.

Ported from BookAnalyzer's `PDFProcessor` (PyPDF2 with a pdfminer fallback) and
extended with:
  * pypdf (PyPDF2's maintained successor),
  * PDF metadata (title/author) and bookmark outline (used for chapter detection),
  * EPUB support via ebooklib, split into ~page-sized pseudo-pages.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path

from .types import ExtractedDocument, OutlineEntry, Page

log = logging.getLogger(__name__)

_RE_PART = re.compile(r"^\s*(part|book|volume)\s+([ivxlc\d]+|one|two|three|four|five|six|seven|eight|nine|ten)\b", re.I)
EPUB_PSEUDO_PAGE_CHARS = 2800
MIN_TEXT_CHARS_PER_PAGE = 25


class ExtractionError(ValueError):
    """Raised when a document has no extractable text (e.g. a scanned PDF)."""


_RE_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


# A NUL with at least one adjacent letter (a lone NUL is just dropped by _RE_CONTROL).
_RE_BROKEN_LIGATURE = re.compile(r"[A-Za-z]+\x00[A-Za-z\x00]*|\x00[A-Za-z][A-Za-z\x00]*")
_LIGATURES = ("", "ff", "fi", "fl", "ffi", "ffl")  # "" = a stray NUL, just drop it


def _repair_word(word: str) -> str:
    """'di\\x00erent' -> 'different': try each ligature, keep the most frequent English word."""
    from wordfreq import zipf_frequency

    while "\x00" in word:
        head, tail = word.split("\x00", 1)
        options = [head + lig + tail for lig in _LIGATURES]
        word = max(options, key=lambda w: zipf_frequency(w.replace("\x00", ""), "en"))
    return word


def _sanitize(text: str) -> str:
    """Repair broken ligatures, then drop control characters (Postgres rejects NUL).

    PDFs whose fonts lack a Unicode map for the fi/ff/fl ligature glyphs come out of
    every extractor as NUL bytes in place of those letters (common in converted ebooks).
    """
    if "\x00" in text:
        text = _RE_BROKEN_LIGATURE.sub(lambda m: _repair_word(m.group(0)), text)
    return _RE_CONTROL.sub("", text)


def extract_document(path: str | Path) -> ExtractedDocument:
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        doc = _extract_pdf(path)
    elif suffix == ".epub":
        doc = _extract_epub(path)
    else:
        raise ExtractionError(f"Unsupported file type: {suffix}")

    doc.pages = [Page(p.number, _sanitize(p.text)) for p in doc.pages]
    doc.title = _sanitize(doc.title).strip() or None if doc.title else None
    doc.author = _sanitize(doc.author).strip() or None if doc.author else None
    doc.outline = [OutlineEntry(_sanitize(e.title), e.page) for e in doc.outline]

    text_pages = sum(1 for p in doc.pages if len(p.text.strip()) >= MIN_TEXT_CHARS_PER_PAGE)
    if text_pages == 0:
        raise ExtractionError(
            "No extractable text found. The file may be a scanned/image-only document (OCR is not supported)."
        )
    return doc


# --------------------------------------------------------------------------- PDF


def _extract_pdf(path: Path) -> ExtractedDocument:
    from pypdf import PdfReader

    try:
        reader = PdfReader(str(path))
        pages = [Page(i, (pg.extract_text() or "").strip()) for i, pg in enumerate(reader.pages, start=1)]
    except Exception as exc:  # malformed PDFs: fall back to pdfminer like BookAnalyzer did
        log.warning("pypdf failed on %s (%s); falling back to pdfminer", path.name, exc)
        return ExtractedDocument(pages=_extract_pdf_pdfminer(path))

    # pypdf occasionally returns nothing on PDFs that pdfminer reads fine.
    if not any(p.text for p in pages):
        pages = _extract_pdf_pdfminer(path) or pages

    meta = reader.metadata or {}
    return ExtractedDocument(
        pages=pages,
        title=_clean_meta(getattr(meta, "title", None)) or _title_from_first_page(pages),
        author=_clean_meta(getattr(meta, "author", None)),
        outline=_pdf_outline(reader),
    )


def _extract_pdf_pdfminer(path: Path) -> list[Page]:
    try:
        from pdfminer.high_level import extract_text

        text = extract_text(str(path)) or ""
    except Exception as exc:
        log.warning("pdfminer failed on %s: %s", path.name, exc)
        return []
    return [Page(i, chunk.strip()) for i, chunk in enumerate(text.split("\f"), start=1)]


def _pdf_outline(reader) -> list[OutlineEntry]:
    """Chapter-level bookmarks.

    pypdf represents nesting as `[entry, [children...], entry, ...]`. A top-level
    entry with children (e.g. "Part One") is replaced by its children (the
    chapters); entries without children (Introduction, Epilogue) are kept.
    Deeper levels (sections inside chapters) are ignored.
    """
    try:
        outline = list(reader.outline or [])
    except Exception:
        return []

    def to_entry(item) -> OutlineEntry | None:
        try:
            page = reader.get_destination_page_number(item) + 1
        except Exception:
            return None
        title = re.sub(r"\s+", " ", str(getattr(item, "title", "") or "")).strip()
        return OutlineEntry(title=title[:200], page=page) if title else None

    def children_of(i: int) -> list[OutlineEntry]:
        nxt = outline[i + 1] if i + 1 < len(outline) else None
        if not isinstance(nxt, list):
            return []
        return [e for c in nxt if not isinstance(c, list) and (e := to_entry(c))]

    groups = [(item, children_of(i)) for i, item in enumerate(outline) if not isinstance(item, list)]
    with_children = [g for g in groups if len(g[1]) >= 2]
    # A few top-level groups each holding several entries => those groups are parts, not chapters.
    few_big_groups = 0 < len(with_children) <= 5 and all(len(c) >= 3 for _, c in with_children)

    entries: list[OutlineEntry] = []
    for item, children in groups:
        title = str(getattr(item, "title", "") or "")
        if len(children) >= 2 and (_RE_PART.match(title) or few_big_groups):
            entries.extend(children)
        elif entry := to_entry(item):
            entries.append(entry)
    entries.sort(key=lambda e: e.page)
    return entries


def _title_from_first_page(pages: list[Page]) -> str | None:
    """Fallback when PDF metadata has no title: the first title-like line of the first text page."""
    for page in pages[:3]:
        for line in (ln.strip() for ln in page.text.splitlines()):
            if not line:
                continue
            words = re.findall(r"[A-Za-z][\w'-]*", line)
            long_words = [w for w in words if len(w) > 3]
            looks_like_title = (
                3 <= len(line) <= 80
                and 1 <= len(words) <= 12
                and not line.endswith((".", ",", ";"))
                and sum(w[0].isupper() for w in long_words) >= max(1, len(long_words) // 2)
            )
            return line if looks_like_title else None
    return None


def _clean_meta(value: object) -> str | None:
    if not value:
        return None
    text = re.sub(r"\s+", " ", str(value)).strip()
    # Ignore common junk values produced by authoring tools.
    if not text or text.lower() in {"untitled", "unknown", "microsoft word"} or text.lower().endswith(".doc"):
        return None
    return text[:300]


# -------------------------------------------------------------------------- EPUB


def _extract_epub(path: Path) -> ExtractedDocument:
    import ebooklib
    from bs4 import BeautifulSoup
    from ebooklib import epub

    book = epub.read_epub(str(path), options={"ignore_ncx": False})

    pages: list[Page] = []
    href_to_page: dict[str, int] = {}
    for idref, _linear in book.spine:
        item = book.get_item_with_id(idref)
        if item is None or item.get_type() != ebooklib.ITEM_DOCUMENT:
            continue
        soup = BeautifulSoup(item.get_content(), "html.parser")
        for tag in soup(["script", "style", "nav"]):
            tag.decompose()
        # Keep block structure as newlines so headings stay on their own line.
        text = soup.get_text("\n")
        text = re.sub(r"\n\s*\n+", "\n\n", text).strip()
        if not text:
            continue
        href_to_page[item.get_name()] = len(pages) + 1
        for piece in _split_pseudo_pages(text):
            pages.append(Page(len(pages) + 1, piece))

    outline: list[OutlineEntry] = []
    for entry in book.toc or []:
        link = entry[0] if isinstance(entry, tuple) else entry
        href = str(getattr(link, "href", "") or "").split("#")[0]
        title = str(getattr(link, "title", "") or "").strip()
        page = href_to_page.get(href)
        if title and page:
            outline.append(OutlineEntry(title=title[:200], page=page))
    outline.sort(key=lambda e: e.page)

    def first(field: str) -> str | None:
        values = book.get_metadata("DC", field)
        return _clean_meta(values[0][0]) if values else None

    return ExtractedDocument(pages=pages, title=first("title"), author=first("creator"), outline=outline)


def _split_pseudo_pages(text: str, size: int = EPUB_PSEUDO_PAGE_CHARS) -> list[str]:
    """Split on paragraph boundaries into chunks of roughly `size` characters."""
    out: list[str] = []
    buf: list[str] = []
    length = 0
    for para in text.split("\n\n"):
        if length + len(para) > size and buf:
            out.append("\n\n".join(buf))
            buf, length = [], 0
        buf.append(para)
        length += len(para) + 2
    if buf:
        out.append("\n\n".join(buf))
    return out
