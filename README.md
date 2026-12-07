# AI Book Summary Vault

**Your reading, distilled.** A self-hosted library that reads your PDF and EPUB books and gives you the
main points of the whole book and of every chapter, in plain English.

![Book page: the book in one sentence, the summary and its main points](docs/screenshot-book.png)

- **Summaries you can actually use:** the book in one sentence, a short overview, the book's main points,
  and for each chapter its key takeaway plus 3-5 bullet points.
- **Works offline.** Summaries come from a local NLP pipeline (TextRank + MMR over sentence embeddings).
  Add a Claude API key if you want them rewritten in plain English (about 5-10 cents per book).
- **A real reading list:** Want to read / Reading / Finished, 1-5 stars, tags, and full-text search across
  titles, authors and summaries.
- **Easy to feed:** drop PDF/EPUB files anywhere in the app. Duplicates are recognised by content.
- **Take it with you:** export any summary as Markdown, or print / save it as PDF.
- **Yours:** runs on your computer or your own server, behind a password. Nothing leaves it unless you
  turn on the Claude rewrite, which only sees the selected sentences, never the whole book.

| Every chapter: its takeaway and main points | Your library |
| --- | --- |
| ![Chapter takeaways and main points](docs/screenshot-chapters.png) | ![Library](docs/screenshot-library.png) |

## Quick start

You need [Docker](https://docs.docker.com/get-docker/) (Docker Desktop on Windows/macOS).

```bash
git clone https://github.com/Yanivv77/ai-book-summary-vault.git
cd ai-book-summary-vault
cp .env.example .env
docker compose up -d --build
```

Open **http://localhost** and drop in a book. The first book takes a little longer: the embedding model
(~200 MB) is downloaded once. A 300-page book takes about 2-4 minutes on a small server, in the background.

Port 80 already in use? Set `HTTP_PORT=8080` in `.env` and open http://localhost:8080.

Stop with `docker compose down`; your library is kept in Docker volumes.

## Put it on your own server

Any Linux VPS with **2 vCPU and 2 GB RAM** works (for example Hostinger KVM 2, Hetzner CX22, DigitalOcean).
With a domain you get HTTPS automatically:

```bash
# on the server, after installing Docker
git clone https://github.com/Yanivv77/ai-book-summary-vault.git && cd ai-book-summary-vault
cp .env.example .env
nano .env        # DOMAIN=books.example.com, APP_PASSWORD=..., POSTGRES_PASSWORD=...
docker compose up -d --build
```

Point the domain's DNS **A record** at the server and open ports 80 and 443. That's it: Caddy fetches a
Let's Encrypt certificate on the first visit.

The full step-by-step guide (firewall, updates, backups, no-domain setups, troubleshooting) is in
**[docs/DEPLOY.md](docs/DEPLOY.md)**.

> Always set `APP_PASSWORD` on a server. Without it, anyone who finds the address can use the app.

## Configuration

Everything lives in `.env` (copy it from [`.env.example`](.env.example)):

| Variable | Default | What it does |
| -------- | ------- | ------------ |
| `DOMAIN` | `http://localhost` | `books.example.com` for HTTPS on a server, `http://` for plain HTTP on any address |
| `APP_PASSWORD` | empty | the sign-in password; empty means no sign-in (local use only) |
| `POSTGRES_PASSWORD` | `change-me-please` | database password (letters and digits); set it before the first start |
| `ANTHROPIC_API_KEY` | empty | turns on the plain-English rewrite with Claude |
| `ANTHROPIC_MODEL` | `claude-opus-5-5` | any Claude model ID |
| `MAX_UPLOAD_MB` | `100` | largest accepted file |
| `HTTP_PORT` / `HTTPS_PORT` | `80` / `443` | ports on the host |

## How the summaries are made

1. **Extract** the text per page (PDF) or per ~2.8k-character pseudo-page (EPUB), plus title, author and
   the bookmark outline / table of contents.
2. **Clean** the pages and keep only complete, prose-like sentences (no fragments, captions, code or URLs).
3. **Embed** every candidate sentence once with `bge-base-en-v1.5` (fastembed, ONNX, CPU).
4. **Pick the best sentences per page:** central, information-dense and diverse. Only sentences that make
   sense on their own qualify (no "He…", "This…", "But…" or unresolved pronouns).
5. **Find the chapters** from the outline when there is one, else "Chapter N" headings, else headings and
   topic shifts; front and back matter are dropped.
6. **Select** per chapter and for the whole book with TextRank salience + centroid relevance, then MMR to
   remove repetition. The book summary is spread over all chapters. Reading order is kept.
7. Optional **Claude rewrite** of the selected sentences (up to 12 per chapter): the book in one sentence, a
   short overview, the book's 5-7 main points and, per chapter, a takeaway plus 3-5 main points.
8. The book is marked ready; then ~1k-character passages are embedded into **pgvector** for search and a
   future chat feature.

The pipeline started as a port of [BookAnalyzer](https://github.com/Klaudiusz321/BookAnalyzer)'s hybrid
summarizer and was then reworked:

- TextRank now actually influences the result (upstream passed constant salience), and MMR is vectorised.
- Chapters come from PDF bookmarks / the EPUB table of contents first; running heads are filtered out.
- A self-contained-sentence filter took dangling sentences in summaries from 44-62% to 0% on three test books.
- torch / sentence-transformers were replaced by fastembed (ONNX): about 10x smaller, fine on a 2-vCPU VPS.

## Development

Prerequisites: Docker, [uv](https://docs.astral.sh/uv/), Node.js 22.18 or newer.

```bash
./dev.sh
```

`dev.sh` starts only Postgres in Docker, applies migrations and runs the API (http://localhost:8000,
docs at `/docs`) and the web app with hot reload (http://localhost:5173). Local settings live in
`backend/.env` (created from `backend/.env.example`).

| What | Where | Command |
| ---- | ----- | ------- |
| Sync TypeScript types/client with the API | `frontend/` | `npm run generate:api` |
| Typecheck / lint / build the web app | `frontend/` | `npm run typecheck` · `npm run lint` · `npm run build` |
| Backend tests (needs the compose Postgres) | `backend/` | `uv run pytest` |
| Lint + format Python | `backend/` | `uv run ruff check --fix . && uv run ruff format .` |
| New database migration | `backend/` | `uv run alembic revision --autogenerate -m "..."` |
| Browser smoke test | repo root | `uv run e2e/smoke.py book.pdf [--base-url http://localhost --password ...]` |
| Summary quality, before vs after a change | `backend/` | `uv run python scripts/eval_summaries.py book.pdf` |

**Contract-first API.** FastAPI's OpenAPI schema is the contract: `npm run generate:api` exports it (no server
needed) and generates a typed SDK plus TanStack Query helpers into `frontend/src/client/`. Rename a field in
`backend/app/schemas/` and every stale use in the frontend becomes a type error. Never edit generated files.

### Stack

| Layer | Tools |
| ----- | ----- |
| Backend | FastAPI, Pydantic v2, SQLModel + Alembic, PostgreSQL 17 + pgvector, uv, Ruff, pytest |
| NLP | fastembed (`bge-base-en-v1.5`), scikit-learn, pypdf / pdfminer, ebooklib, wordfreq |
| Frontend | Vite, React 19, TypeScript, Tailwind v4, shadcn/ui, TanStack Router + Query |
| Deploy | Docker Compose, Caddy (automatic HTTPS) |

### Project layout

```
backend/
  app/pipeline/    the NLP core (framework-free, unit tested)
  app/services/    books (CRUD, search, tags), processing (job queue), ai_summary (Claude), export
  app/api/         thin FastAPI routers        app/core/  config, database, auth
  app/models/      SQLModel tables             app/schemas/  API contracts (source of the TS types)
  migrations/      Alembic                     tests/  pipeline, API and auth tests
frontend/
  src/routes/      pages: library (/), book (/books/$bookId), sign-in (/login)
  src/features/    book cards, covers, rating, tags, upload
  src/client/      generated by hey-api (do not edit)
deploy/Caddyfile   web server: static app, /api proxy, HTTPS
docs/              deployment guide and screenshots
e2e/               Playwright browser tests
```

## Limits

- English books only (sentence splitting, stop words and the embedding model are English).
- Scanned / image-only PDFs are rejected with a clear message (no OCR yet).
- One user per installation; books are processed one at a time.

## Contributing

Issues and pull requests are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE)
