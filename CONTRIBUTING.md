# Contributing

Thanks for helping! Bug reports, ideas and pull requests are all welcome.

## Set up

```bash
git clone https://github.com/Yanivv77/ai-book-summary-vault.git && cd ai-book-summary-vault
./dev.sh      # Postgres in Docker + API (:8000) + web app (:5173), with hot reload
```

Needs Docker, [uv](https://docs.astral.sh/uv/) and Node.js 22.18+. See the README's Development section.

## Before you open a pull request

```bash
cd backend  && uv run ruff check . && uv run ruff format --check . && uv run pytest
cd frontend && npm run typecheck && npm run lint && npm run build
```

CI runs the same checks plus a Docker build.

- **Changed an API schema** (`backend/app/schemas/`)? Run `npm run generate:api` in `frontend/` and commit
  the regenerated `openapi.json` and `src/client/`. CI fails if they are out of date.
- **Changed a table** (`backend/app/models/`)? Add an Alembic migration in `backend/migrations/versions/`.
- **Changed the summarizer** (`backend/app/pipeline/`)? Compare before/after with
  `uv run python scripts/eval_summaries.py some-book.pdf` and mention the numbers in the PR.
- **Changed the UI**? Follow [DESIGN.md](DESIGN.md) and add a screenshot to the PR (desktop and phone).

## Style

- Small, focused commits with [Conventional Commit](https://www.conventionalcommits.org/) messages, e.g.
  `feat: export summaries as Markdown` or `fix(pipeline): keep chapter titles with numbers`.
- Python: Ruff (line length 120), type hints, plain functions over classes where it reads better.
- TypeScript: use the generated client and query helpers; no hand-written fetch calls.
- Keep the app simple to self-host: no new services or required API keys without discussion first.
