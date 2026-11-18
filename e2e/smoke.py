# /// script
# requires-python = ">=3.12"
# dependencies = ["playwright>=1.50"]
# ///
"""End-to-end smoke test of the main flow against the running dev servers.

    uv run e2e/smoke.py path/to/book.pdf [--base-url http://localhost:5173] [--shots e2e/screenshots]
    uv run e2e/smoke.py book.epub --base-url http://localhost --password "$APP_PASSWORD"   # docker

[Sign in, when --password is given] -> upload -> wait for summary -> set status, rating, tag -> filter -> mobile layout check.
Works only on the book it uploads (found by id from the upload response) and deletes it at
the end, so the books already in the library are never touched. The file must not already
be in the library (duplicates are rejected).
First run: `uvx playwright install chromium`.
"""

from __future__ import annotations

import argparse
import http.cookiejar
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import Page, expect, sync_playwright


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("book", type=Path)
    parser.add_argument("--base-url", default="http://localhost:5173")
    parser.add_argument("--shots", type=Path, default=Path("e2e/screenshots"))
    parser.add_argument("--timeout", type=int, default=600, help="seconds to wait for processing")
    parser.add_argument("--password", help="APP_PASSWORD, when the server has one")
    args = parser.parse_args()
    args.shots.mkdir(parents=True, exist_ok=True)

    created: list[str] = []  # ids of books this run uploaded; always deleted at the end
    try:
        return run(args, created)
    finally:
        api = _api_opener(args.base_url, args.password)
        for book_id in created:
            api.open(urllib.request.Request(f"{args.base_url}/api/books/{book_id}", method="DELETE"))
            print(f"cleanup: deleted the test book {book_id}")


def _api_opener(base_url: str, password: str | None) -> urllib.request.OpenerDirector:
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    if password:
        body = json.dumps({"password": password}).encode()
        login = urllib.request.Request(
            f"{base_url}/api/auth/login", data=body, headers={"Content-Type": "application/json"}
        )
        opener.open(login)
    return opener


def sign_in(page: Page, base_url: str, password: str) -> None:
    page.goto(base_url)
    page.wait_for_url(re.compile(r"/login"))
    page.get_by_label("Password").fill("definitely-wrong")
    page.get_by_role("button", name="Sign in").click()
    expect(page.get_by_role("alert")).to_contain_text("Wrong password")
    page.get_by_label("Password").fill(password)
    page.get_by_role("button", name="Sign in").click()
    page.wait_for_url(lambda url: "/login" not in url)
    print("signed in")


def run(args: argparse.Namespace, created: list[str]) -> int:
    errors: list[str] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1366, "height": 900})
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))

        if args.password:
            sign_in(page, args.base_url, args.password)
            errors.clear()  # the deliberate wrong password logs a 401 in the console
        page.goto(args.base_url)
        page.wait_for_load_state("networkidle")
        page.screenshot(path=args.shots / "01-library.png", full_page=True)

        # Upload, and take the new book's id from the API response (never "the first card").
        with page.expect_response(lambda r: r.url.endswith("/api/books") and r.request.method == "POST") as resp:
            page.locator('[data-testid="upload-input"]').first.set_input_files(str(args.book))
        if resp.value.status != 201:
            print(f"FAIL: upload returned {resp.value.status}: {resp.value.text()[:200]}")
            return 1
        book_id = resp.value.json()["id"]
        created.append(book_id)
        book_url = f"{args.base_url}/books/{book_id}"
        expect(page.get_by_text(re.compile(r"^Added "))).to_be_visible(timeout=60_000)

        # Open that book and wait for processing
        page.goto(book_url)
        deadline = time.time() + args.timeout
        summary = page.get_by_role("heading", name="Summary")
        while not summary.is_visible():
            if page.get_by_text("We couldn't summarize this book").is_visible():
                page.screenshot(path=args.shots / "error.png", full_page=True)
                print("FAIL: processing failed")
                return 1
            if time.time() > deadline:
                print("FAIL: processing timed out")
                return 1
            page.wait_for_timeout(2000)
        page.screenshot(path=args.shots / "02-book.png", full_page=True)
        title = page.get_by_role("button", name="Edit title").inner_text()
        print(f"book ready: {title!r}")

        # Personal library metadata
        page.get_by_role("radiogroup", name="Reading status").get_by_role("radio", name="Reading", exact=True).click()
        page.get_by_role("radio", name="4 stars").click()
        page.get_by_role("button", name="Add tag").click()
        page.get_by_placeholder("Add a tag…").fill("smoke test")
        page.keyboard.press("Enter")
        expect(page.get_by_role("button", name="Remove tag smoke test")).to_be_visible()
        page.wait_for_load_state("networkidle")

        # The library's Reading filter shows it
        page.get_by_role("link", name="Library").click()
        page.get_by_role("radiogroup", name="Filter by reading status").get_by_role(
            "radio", name=re.compile(r"^Reading")
        ).click()
        expect(page.get_by_role("link", name=re.compile(re.escape(title[:20])))).to_be_visible()
        page.screenshot(path=args.shots / "03-filtered.png", full_page=True)

        # Mobile: no horizontal overflow on library and book pages
        mobile = page.context.browser.new_context(
            viewport={"width": 390, "height": 844}, storage_state=page.context.storage_state()
        ).new_page()
        for url in (args.base_url, book_url):
            mobile.goto(url)
            mobile.wait_for_load_state("networkidle")
            overflow = mobile.evaluate("document.documentElement.scrollWidth - window.innerWidth")
            if overflow > 0:
                errors.append(f"horizontal overflow {overflow}px on {url}")
        mobile.screenshot(path=args.shots / "04-mobile.png", full_page=True)

        browser.close()

    if errors:
        print("FAIL:\n  " + "\n  ".join(errors))
        return 1
    print(f"PASS (screenshots in {args.shots})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
