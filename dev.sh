#!/usr/bin/env bash
# One-command local dev: Postgres (docker) + migrations + API + web app.
# Ctrl+C stops the API and web app; Postgres keeps running (`docker compose down` to stop).
set -euo pipefail
cd "$(dirname "$0")"

[ -f backend/.env ] || cp backend/.env.example backend/.env

docker compose up -d --wait db
(cd backend && uv sync --quiet && uv run alembic upgrade head)
[ -d frontend/node_modules ] || (cd frontend && npm install)

trap 'kill 0' EXIT INT TERM
(cd backend && uv run fastapi dev --port 8000) &
(cd frontend && npm run dev) &
wait
