"""Chapter main points; embeddings move to bge-base-en-v1.5 (768 dimensions)

chapters.key_points: the chapter's selected sentences as a list (extracted main points).
chapters.ai_key_points: the AI rewrite's 3-5 main points per chapter.
passages.embedding: vector(384) -> vector(768). Old 384-dim vectors cannot be converted,
so existing passages are dropped; re-analyse a book to rebuild them.

Revision ID: 0004
Revises: 0003
Create Date: 2026-11-18
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def _set_embedding_dim(dim: int) -> None:
    op.execute("DROP INDEX IF EXISTS ix_passages_embedding")
    op.execute("DELETE FROM passages")
    op.alter_column("passages", "embedding", type_=Vector(dim), existing_nullable=False)
    op.execute("CREATE INDEX ix_passages_embedding ON passages USING hnsw (embedding vector_cosine_ops)")


def upgrade() -> None:
    op.add_column(
        "chapters", sa.Column("key_points", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'"))
    )
    op.add_column("chapters", sa.Column("ai_key_points", postgresql.JSONB()))
    _set_embedding_dim(768)


def downgrade() -> None:
    _set_embedding_dim(384)
    op.drop_column("chapters", "ai_key_points")
    op.drop_column("chapters", "key_points")
