# /// script
# requires-python = ">=3.12"
# dependencies = ["playwright>=1.50"]
# ///
"""Browser checks for duplicate detection, drag-and-drop upload and summary export.

    uv run e2e/features.py --existing path/to/book-already-in-library.epub --new path/to/new-book.pdf

Needs the dev servers running and at least one processed book. The book uploaded from
`--new` is deleted again at the end, so the library is left as it was.
"""

from __future__ import annotations

import argparse
import base64
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import Page, expect, sync_playwright


def api(base: str, path: str, method: str = "GET"):
    req = urllib.request.Request(f"{base}{path}", method=method)
    with urllib.request.urlopen(req) as res:
        body = res.read()
        return json.loads(body) if body and res.headers.get_content_type() == "application/json" else None


def drop_files(page: Page, files: list[tuple[str, bytes, str]]) -> None:
    """Drag files over the window and drop them, like a user dragging from the desktop."""
    payload = [{"name": n, "b64": base64.b64encode(b).decode(), "type": t} for n, b, t in files]
    page.evaluate(
        """async (files) => {
          const dt = new DataTransfer();
          for (const f of files) {
            const bytes = Uint8Array.from(atob(f.b64), c => c.charCodeAt(0));
            dt.items.add(new File([bytes], f.name, { type: f.type }));
          }
          const fire = (type) => document.body.dispatchEvent(
            new DragEvent(type, { bubbles: true, cancelable: true, dataTransfer: dt }));
          fire('dragenter'); fire('dragover');
          await new Promise(r => setTimeout(r, 50));
          window.__overlayShown = !!document.querySelector('[data-testid=drop-overlay]');
          fire('drop');
        }""",
        payload,
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://localhost:5173")
    parser.add_argument("--existing", type=Path, required=True, help="a file already in the library")
    parser.add_argument("--new", type=Path, required=True, help="a book not yet in the library")
    parser.add_argument("--out", type=Path, default=Path("e2e/screenshots"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    base = args.base_url
    failures: list[str] = []
    errors: list[str] = []

    def check(ok: bool, what: str) -> None:
        print(("PASS " if ok else "FAIL ") + what)
        if not ok:
            failures.append(what)

    before_ids = {b["id"] for b in api(base, "/api/books?limit=200")["items"]}
    added_id: str | None = None

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(viewport={"width": 1366, "height": 900}, accept_downloads=True)
        page = ctx.new_page()
        # The browser logs every non-2xx response; the 409s from duplicate uploads are expected.
        page.on(
            "console",
            lambda m: errors.append(m.text) if m.type == "error" and "409 (Conflict)" not in m.text else None,
        )
        page.goto(base)
        page.wait_for_load_state("networkidle")

        # 1. Duplicate via the file picker -> toast with "Open" that navigates to the existing book
        page.locator('[data-testid="upload-input"]').first.set_input_files(str(args.existing))
        toast = page.get_by_text("Already in your library")
        expect(toast).to_be_visible(timeout=60_000)
        page.screenshot(path=args.out / "duplicate-toast.png")
        page.get_by_role("button", name="Open").click()
        page.wait_for_url(re.compile(r"/books/"), timeout=10_000)
        check(True, "duplicate upload shows 'Already in your library' and Open goes to the book")
        check(len(api(base, "/api/books?limit=200")["items"]) == len(before_ids), "duplicate added no book")

        # 2. Drag and drop: unsupported file, duplicate, then a new book
        page.goto(base)
        page.wait_for_load_state("networkidle")
        drop_files(page, [("notes.txt", b"just some notes", "text/plain")])
        check(page.evaluate("window.__overlayShown"), "dragging files over the window shows the drop overlay")
        expect(page.get_by_text("isn't a PDF or EPUB")).to_be_visible(timeout=5_000)
        check(True, "dropping a .txt file is rejected with a message")
        expect(page.get_by_test_id("drop-overlay")).to_have_count(0)
        check(True, "overlay disappears after the drop")

        drop_files(page, [(args.existing.name, args.existing.read_bytes(), "application/epub+zip")])
        expect(page.get_by_text("Already in your library").last).to_be_visible(timeout=60_000)
        check(True, "dropping a duplicate shows the duplicate message")

        drop_files(page, [(args.new.name, args.new.read_bytes(), "application/pdf")])
        expect(page.get_by_text(re.compile(r"^Added "))).to_be_visible(timeout=60_000)
        new_ids = {b["id"] for b in api(base, "/api/books?limit=200")["items"]} - before_ids
        check(len(new_ids) == 1, "dropping a new PDF adds exactly one book")
        added_id = next(iter(new_ids), None)
        page.screenshot(path=args.out / "after-drop.png")

        # 3. Export from a processed book: Markdown download and print view
        ready = next(b for b in api(base, "/api/books?limit=200")["items"] if b["processing_status"] == "ready")
        page.goto(f"{base}/books/{ready['id']}")
        page.wait_for_load_state("networkidle")
        page.get_by_role("button", name="Export").click()
        with page.expect_download() as dl:
            page.get_by_test_id("export-markdown").click()
        download = dl.value
        md_path = args.out / download.suggested_filename
        download.save_as(md_path)
        md = md_path.read_text(encoding="utf-8")
        check(md_path.name.endswith("-summary.md"), f"markdown file name ({md_path.name})")
        check(md.startswith(f"# {ready['title']}"), "markdown starts with the book title")
        check(all(h in md for h in ("## Summary", "## Chapters")), "markdown has Summary and Chapters sections")

        page.keyboard.press("Escape")
        page.emulate_media(media="print")
        page.screenshot(path=args.out / "print-view.png", full_page=True)
        chrome_hidden = page.evaluate(
            "() => [...document.querySelectorAll("
            "'body > div > header, body > div > footer, [aria-label=\"Reading status\"], [aria-label=\"Book actions\"]')]"
            ".every(el => !el.checkVisibility())"
        )
        check(chrome_hidden, "print view hides the app header, footer and controls")
        pdf = page.pdf(path=str(args.out / "summary.pdf"), format="A4")
        check(len(pdf) > 10_000, f"print to PDF produces a document ({len(pdf) // 1024} KB)")
        page.emulate_media(media="screen")
        browser.close()

    # Leave the library as it was: wait for the dropped book's job, then delete it.
    if added_id:
        deadline = time.time() + 600
        while time.time() < deadline:
            status = api(base, f"/api/books/{added_id}")["processing_status"]
            if status in ("ready", "failed"):
                break
            time.sleep(5)
        check(status == "ready", f"dropped book processed ({status})")
        api(base, f"/api/books/{added_id}", method="DELETE")
        print(f"cleanup: deleted the dropped test book {added_id}")

    check(not errors, f"no console errors {errors[:3] if errors else ''}")
    print("\nRESULT:", "PASS" if not failures else f"FAIL ({len(failures)})")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
