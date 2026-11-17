# Marginalia: personal book summary manager

Upload a PDF or EPUB and get a summary of the whole book, a summary of each chapter and the key ideas, in plain English.
Then keep your reading list in one place: status (Want to read / Reading / Finished), a 1-5 rating, tags, and
full-text search across titles, authors and summaries.

- **Add books** with the button or by dropping PDF/EPUB files anywhere in the app (several at once).
- **Duplicates** are recognised by content (SHA-256), whatever the file name: you get a link to the copy you
  already have instead of a second entry.
- **Export** a summary from the book page as Markdown, or print it / save it as PDF.

The summarization core is [BookAnalyzer](https://github.com/Klaudiusz321/BookAnalyzer)'s hybrid extractive
pipeline (TextRank + MMR over sentence embeddings), ported into `backend/app/pipeline/`, cleaned up and fixed.
An optional Claude step rewrites the extracted sentences into a fluent abstract.

| Layer    | Stack |
| -------- | ----- |
| Backend  | FastAPI, Pydantic v2, SQLModel + Alembic, PostgreSQL 17 + pgvector, uv, Ruff, pytest |
| NLP      | BookAnalyzer pipeline, fastembed (`bge-base-en-v1.5`, ONNX, CPU), scikit-learn, pypdf, ebooklib |
| Frontend | Vite, React 19, TypeScript, Tailwind v4, shadcn/ui, TanStack Router + Query |
| Contract | OpenAPI 3.1 from FastAPI → `@hey-api/openapi-ts` (typed SDK + TanStack Query helpers) |

## Quick start

Prerequisites: Docker, [uv](https://docs.astral.sh/uv/), Node.js ≥ 22.18.

```bash
./dev.sh
```

That starts Postgres, applies migrations, and runs the API on http://localhost:8000 (docs at `/docs`) and the
web app on http://localhost:5173. The first processed book downloads the embedding model (~70 MB) once.

Or step by step:

```bash
docker compose up -d                                  # Postgres + pgvector only
cd backend && cp .env.example .env && uv sync
uv run alembic upgrade head
uv run fastapi dev                                    # http://localhost:8000
cd ../frontend && npm install && npm run dev          # http://localhost:5173 (proxies /api)
```

### Optional: AI-polished summaries

Set `ANTHROPIC_API_KEY` in `backend/.env`. New (or re-analysed) books then also get a rewritten overview, key
points and chapter summaries; the UI shows a *Rewritten / Extracted* toggle. Claude only sees the sentences the
extractive pipeline selected (a few thousand tokens per book), never the whole book. Without a key everything runs
offline.

## Everyday commands

| What | Where | Command |
| ---- | ----- | ------- |
| Sync TS types/client with the API | `frontend/` | `npm run generate:api` |
| Typecheck / lint / build web app | `frontend/` | `npm run typecheck` · `npm run lint` · `npm run build` |
| Backend tests | `backend/` | `uv run pytest` (API tests use a `books_test` DB on the compose Postgres) |
| Lint + format Python | `backend/` | `uv run ruff check --fix . && uv run ruff format .` |
| New migration | `backend/` | `uv run alembic revision --autogenerate -m "..."` then `uv run alembic upgrade head` |
| End-to-end smoke test | repo root | `uv run e2e/smoke.py path/to/book.pdf` (servers running; once: `uvx playwright install chromium`) |
| Duplicate / drag-drop / export checks | repo root | `uv run e2e/features.py --existing <book in library> --new <new book>` (removes the new book again) |
| Summary quality, before vs after | `backend/` | `uv run python scripts/eval_summaries.py book.pdf [book2.epub] [--show]` |

### Contract-first types

`npm run generate:api` exports the OpenAPI schema directly from the FastAPI app object (no server needed) into
`frontend/openapi.json`, then generates `frontend/src/client/` (types, SDK, `*Options()` / `*Mutation()` helpers,
query keys). Rename or retype a field in `backend/app/schemas/` and the next `generate:api` turns every stale use in
the frontend into a TypeScript error. Route function names are used as operation IDs, so `list_books` becomes
`listBooks` / `listBooksOptions`. Generated files are committed so contract changes show up in review; never edit
them by hand.

## Project layout

```
backend/
  app/
    pipeline/      BookAnalyzer NLP core (framework-free, unit tested)
      extract.py     PDF (pypdf → pdfminer fallback) and EPUB text, metadata, outline/TOC
      cleaner.py     normalisation, sentence splitting, quality filter
      page_reducer.py  best candidate sentences per page (BookAnalyzer BestSentence)
      structure.py   chapter detection: outline → "Chapter N" headings → heuristics + topic shifts
      summarizer/    textrank.py, relevance.py, mmr.py, hybrid.py
      keywords.py    adaptive RAKE + sliding n-grams
      analyzer.py    orchestration → BookAnalysis
    services/      books (CRUD, search, tags), processing (job queue), ai_summary (Claude), storage
    api/           thin FastAPI routers
    models/        SQLModel tables     schemas/  API contracts (source of the TS types)
  migrations/      Alembic
  tests/           pipeline unit tests, API integration tests, mocked AI tests
frontend/
  src/routes/      TanStack file routes: library (/) and book (/books/$bookId)
  src/features/books/  cards, cover, rating, tags, upload, mutation hooks
  src/client/      generated by hey-api (do not edit)
e2e/smoke.py       Playwright flow test
```

## How summaries are made

1. **Extract** text per page (PDF) or per ~2.8k-character pseudo-page (EPUB), plus title/author and the
   bookmark outline / table of contents.
2. **Clean** pages and keep only complete, prose-like sentences (no fragments, captions, code, URLs).
3. **Embed** all candidate sentences once (fastembed, length-sorted batches).
4. **Page reducer** picks up to 3 diverse, central, information-dense sentences per page. Only sentences that
   make sense on their own qualify: no "He…", "This…", "But…", "Or maybe…", reported speech or unresolved
   he/she; first-person anecdotes are penalised.
5. **Chapters** come from the outline when it exists (Part containers expanded into their chapters), else
   "Chapter N" headings, else headings + topic-shift boundaries; front/back matter is dropped.
6. **Hybrid selection** per chapter and for the book: TextRank salience + centroid relevance, then MMR to remove
   redundancy. The book summary is spread over the chapters as evenly as its length allows. Reading order kept.
7. **Keywords** (used for ranking and search, not shown); **key ideas** are the most central, distinct sentences.
8. Optional **AI rewrite** (with `ANTHROPIC_API_KEY`) of the selected sentences only (up to 12 per chapter):
   the book in one sentence, a short plain-English overview, the book's 5-7 titled main points and, per
   chapter, a 1-2 sentence takeaway plus its 3-5 main points. Without a key, each chapter's main points are
   its selected sentences.
9. The book is marked ready; then passages (~1k chars) are embedded into **pgvector** (HNSW index) for
   retrieval / future chat.

Measured with `scripts/eval_summaries.py` on three books, the self-contained filter took sentences that point
back to something unseen from 44–62% of the book summary to 0%, and from 19–58% to 0% in chapter summaries,
while every chapter of *The Socrates Express* is now represented.

### What changed vs. upstream BookAnalyzer

- TextRank never influenced results upstream (the builder passed `salience = ones`); it now does.
- The router was called as a function, raised, and always fell back; fixed.
- MMR is vectorised: O(n·k) instead of rebuilding a similarity matrix per candidate per step.
- Chapter detection uses PDF bookmarks / EPUB TOC first (most reliable signal), running heads are filtered.
- Keyword early-position boost works (it was always empty); phrases are counted once per sentence and deduped.
- Bullets, inline code and front matter no longer leak into summaries; regex hacks that broke headings removed.
- torch / sentence-transformers replaced by fastembed (ONNX): ~10× smaller install, fine on a 2-vCPU VPS.
- Embeddings use `bge-base-en-v1.5` (768-dim) instead of `bge-small`: on *The Socrates Express* its chapter
  picks are clearly more substantive ("Rousseau's philosophy can be summed up in four words: nature good,
  society bad."). It costs ~3× the embedding time: ~3 min for a 323-page PDF on 2 vCPUs, in the background.

## Configuration (`backend/.env`)

| Variable | Default | Notes |
| -------- | ------- | ----- |
| `DATABASE_URL` | `postgresql+psycopg://books:books@localhost:5432/books` | matches `docker-compose.yml` |
| `STORAGE_DIR` | `storage` | uploaded files (relative to `backend/`) |
| `CORS_ORIGINS` | `http://localhost:5173` | only needed if the web app is not served via the Vite proxy |
| `ANTHROPIC_API_KEY` | empty | enables the AI polish |
| `ANTHROPIC_MODEL` | `claude-opus-5-5` | |
| `EMBEDDING_MODEL` | `BAAI/bge-base-en-v1.5` | 768-dim; another 768-dim fastembed model works as is, a different dimension needs a migration |
| `INDEX_PASSAGES` | `true` | set `false` to skip passage embeddings (faster processing) |
| `MAX_UPLOAD_MB` | `100` | |

## Notes and limitations

- English books only (tokenisation, stop words and the embedding model are English).
- Scanned / image-only PDFs are rejected with a clear message (no OCR).
- Processing runs on one in-process worker thread; unfinished jobs are re-queued on restart.
- TypeScript is pinned to 6.x: `@hey-api/openapi-ts` needs the TypeScript JS compiler API, which the native
  TypeScript 7 compiler does not ship.
- Chat with a book is not built yet. The pgvector passage index is in place for it.
