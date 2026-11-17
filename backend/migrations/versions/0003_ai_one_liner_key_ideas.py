"""AI rewrite format v2: one-line summary and titled key ideas

books.ai_one_liner: the whole book in one sentence.
books.ai_key_ideas: [{"title", "text"}] replaces books.ai_key_points (plain strings);
re-analyse a book to fill the new fields.

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-17
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("books", sa.Column("ai_one_liner", sa.Text()))
    op.add_column("books", sa.Column("ai_key_ideas", postgresql.JSONB()))
    op.drop_column("books", "ai_key_points")


def downgrade() -> None:
    op.add_column("books", sa.Column("ai_key_points", postgresql.JSONB()))
    op.drop_column("books", "ai_key_ideas")
    op.drop_column("books", "ai_one_liner")
