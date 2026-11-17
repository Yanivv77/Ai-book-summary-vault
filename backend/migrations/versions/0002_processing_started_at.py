"""books.processing_started_at: when the worker picked the book up (for progress timing)

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-17
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("books", sa.Column("processing_started_at", sa.DateTime(timezone=True)))


def downgrade() -> None:
    op.drop_column("books", "processing_started_at")
