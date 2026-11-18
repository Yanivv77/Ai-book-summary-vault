"""API integration tests against a real Postgres (tsvector + pgvector are Postgres-only).

Uses a separate `<db>_test` database on the docker-compose Postgres. Skipped when
Postgres isn't reachable.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from tests.conftest import write_book_pdf

BASE_URL = os.environ.get("DATABASE_URL", "postgresql+psycopg://books:books@localhost:5432/books")
TEST_URL = make_url(BASE_URL).set(database=f"{make_url(BASE_URL).database}_test")


def _ensure_test_db() -> bool:
    try:
        admin = create_engine(make_url(BASE_URL).set(database="postgres"), isolation_level="AUTOCOMMIT")
        with admin.connect() as conn:
            exists = conn.execute(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": TEST_URL.database})
            if not exists.scalar():
                conn.execute(text(f'CREATE DATABASE "{TEST_URL.database}"'))
        admin.dispose()
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _ensure_test_db(), reason="Postgres is not reachable")


@pytest.fixture(scope="module")
def client(tmp_path_factory: pytest.TempPathFactory) -> Iterator:
    os.environ["DATABASE_URL"] = TEST_URL.render_as_string(hide_password=False)
    os.environ["STORAGE_DIR"] = str(tmp_path_factory.mktemp("storage"))
    os.environ["ANTHROPIC_API_KEY"] = ""
    os.environ["APP_PASSWORD"] = ""  # auth is covered by test_auth.py

    from alembic import command
    from alembic.config import Config
    from fastapi.testclient import TestClient

    from app.core import db
    from app.core.config import get_settings
    from app.pipeline import BookAnalyzer, HashingEmbedder
    from app.services import processing

    get_settings.cache_clear()
    db._engine = None

    backend = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend / "migrations"))
    with db.get_engine().begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    command.upgrade(cfg, "head")

    processing.set_analyzer(BookAnalyzer(HashingEmbedder()))
    # Run jobs inline so tests are deterministic.
    processing.enqueue = lambda book_id: processing.process_book(book_id)  # type: ignore[assignment]

    from app.api import books as books_api
    from app.main import create_app

    books_api.processing.enqueue = processing.enqueue  # type: ignore[assignment]
    with TestClient(create_app()) as test_client:
        yield test_client


@pytest.fixture(scope="module")
def book_file(tmp_path_factory) -> Path:
    # Generated once: reportlab stamps each new PDF with a timestamp/ID, so a regenerated
    # file would have different bytes (and a different fingerprint).
    return write_book_pdf(tmp_path_factory.mktemp("books") / "a_practical-life.pdf")


@pytest.fixture(scope="module")
def uploaded(client, book_file) -> dict:
    pdf = book_file
    with pdf.open("rb") as fh:
        res = client.post("/api/books", files={"file": ("a_practical-life.pdf", fh, "application/pdf")})
    assert res.status_code == 201, res.text
    return res.json()


def test_upload_processes_book(client, uploaded):
    book = client.get(f"/api/books/{uploaded['id']}").json()
    assert book["processing_status"] == "ready", book["processing_error"]
    assert book["title"] == "A Practical Life"  # from PDF metadata, replacing the filename title
    assert book["author"] == "Test Author"
    assert book["page_count"] == 18
    assert [c["title"] for c in book["chapters"]] == [
        "Chapter 1: Gardening Basics",
        "Chapter 2: Saving Money",
        "Chapter 3: Sleeping Well",
    ]
    assert book["summary_extractive"]
    assert book["key_points"]
    assert book["ai_summary"] is None  # no API key in tests
    assert book["processing_started_at"] <= book["processed_at"]


def test_passages_are_indexed_after_summary(client, uploaded):
    from app.core.db import get_engine

    with get_engine().connect() as conn:
        count = conn.execute(text("SELECT count(*) FROM passages WHERE book_id = :id"), {"id": uploaded["id"]})
        assert count.scalar() > 0


def test_crash_marks_book_failed_instead_of_stuck(client, uploaded, monkeypatch):
    from app.services import processing

    def boom(*_args, **_kwargs):
        raise RuntimeError("simulated crash")

    monkeypatch.setattr(processing.get_analyzer(), "analyze", boom)
    url = f"/api/books/{uploaded['id']}"
    assert client.post(f"{url}/reprocess").status_code == 200
    book = client.get(url).json()
    assert book["processing_status"] == "failed"
    assert "unexpectedly" in book["processing_error"]

    # Leave the shared book as later tests expect it: processed again, without the crash.
    monkeypatch.undo()
    assert client.post(f"{url}/reprocess").status_code == 200
    assert client.get(url).json()["processing_status"] == "ready"


def test_search_matches_summary_text_with_snippet(client, uploaded):
    res = client.get("/api/books", params={"q": "sleep"}).json()
    assert res["total"] == 1
    assert "[[" in (res["items"][0]["match_snippet"] or "")
    assert client.get("/api/books", params={"q": "quantum chromodynamics"}).json()["total"] == 0


def test_update_status_rating_and_tags(client, uploaded):
    url = f"/api/books/{uploaded['id']}"
    res = client.patch(url, json={"reading_status": "reading", "rating": 4, "tags": ["Self Help", "habits", "habits"]})
    assert res.status_code == 200, res.text
    body = res.json()
    assert (body["reading_status"], body["rating"], body["tags"]) == ("reading", 4, ["habits", "self help"])

    assert client.get("/api/books", params={"tag": "habits"}).json()["total"] == 1
    assert client.get("/api/books", params={"reading_status": "finished"}).json()["total"] == 0
    assert {t["name"] for t in client.get("/api/tags").json()} == {"habits", "self help"}

    assert client.patch(url, json={"rating": None}).json()["rating"] is None
    assert client.patch(url, json={"rating": 6}).status_code == 422


def test_stats(client, uploaded):
    stats = client.get("/api/stats").json()
    assert stats["total"] == 1
    assert stats["reading"] + stats["want_to_read"] + stats["finished"] == 1


def test_duplicate_upload_returns_existing_book(client, uploaded, book_file):
    before = client.get("/api/stats").json()["total"]
    with book_file.open("rb") as fh:  # identical bytes under a different name
        res = client.post("/api/books", files={"file": ("same-book-renamed.pdf", fh, "application/pdf")})
    assert res.status_code == 409
    body = res.json()
    assert body["book_id"] == uploaded["id"]
    assert body["title"] == "A Practical Life"
    assert "already in your library" in body["detail"]
    assert client.get("/api/stats").json()["total"] == before  # nothing was added
    storage = Path(os.environ["STORAGE_DIR"]) / "books"
    assert len(list(storage.glob("*.pdf"))) == before  # the duplicate's file was removed


def test_export_markdown(client, uploaded):
    from app.services.export import EN_DASH

    url = f"/api/books/{uploaded['id']}/export"
    res = client.get(url)
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/markdown")
    assert 'filename="a-practical-life-summary.md"' in res.headers["content-disposition"]
    md = res.text
    assert md.startswith("# A Practical Life\n")
    assert "*Test Author · 18 pages*" in md
    expected = [
        "## Summary",
        "## Main points",
        "## Chapters",
        "### 1. Chapter 1: Gardening Basics",
        f"*pp. 1{EN_DASH}6*",
    ]
    for part in expected:
        assert part in md
    assert "extracted with TextRank + MMR" in md
    assert "Keywords" not in md
    assert client.get(url, params={"variant": "extracted"}).status_code == 200
    assert client.get(url, params={"variant": "nonsense"}).status_code == 422


def test_rejects_unsupported_file(client):
    res = client.post("/api/books", files={"file": ("notes.txt", b"hello", "text/plain")})
    assert res.status_code == 400


def test_reprocess_and_delete(client, uploaded):
    url = f"/api/books/{uploaded['id']}"
    assert client.post(f"{url}/reprocess").status_code == 200
    assert client.get(url).json()["processing_status"] == "ready"
    assert client.get(f"{url}/file").status_code == 200

    assert client.delete(url).status_code == 204
    assert client.get(url).status_code == 404
    assert client.get("/api/tags").json() == []
