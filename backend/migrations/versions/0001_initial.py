"""initial schema: books, chapters, tags, passages (pgvector), full-text search

Revision ID: 0001
Revises:
Create Date: 2026-11-17
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "books",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("author", sa.String(300)),
        sa.Column("original_filename", sa.String(300), nullable=False),
        sa.Column("file_format", sa.String(10), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("file_sha256", sa.String(64), nullable=False),
        sa.Column("page_count", sa.Integer()),
        sa.Column("reading_status", sa.String(20), nullable=False),
        sa.Column("rating", sa.Integer()),
        sa.Column("processing_status", sa.String(20), nullable=False),
        sa.Column("processing_error", sa.Text()),
        sa.Column("summary_extractive", sa.Text()),
        sa.Column("ai_summary", sa.Text()),
        sa.Column("key_points", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("ai_key_points", postgresql.JSONB()),
        sa.Column("keywords", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("search_vector", postgresql.TSVECTOR()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("rating IS NULL OR rating BETWEEN 1 AND 5", name="ck_books_rating_range"),
    )
    op.create_index("ix_books_file_sha256", "books", ["file_sha256"])
    op.create_index("ix_books_reading_status", "books", ["reading_status"])
    op.create_index("ix_books_processing_status", "books", ["processing_status"])
    op.create_index("ix_books_created_at", "books", ["created_at"])
    op.create_index("ix_books_search_vector", "books", ["search_vector"], postgresql_using="gin")

    op.create_table(
        "tags",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(50), nullable=False, unique=True),
    )
    op.create_table(
        "book_tags",
        sa.Column("book_id", sa.Uuid(), sa.ForeignKey("books.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("tag_id", sa.Integer(), sa.ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True),
    )

    op.create_table(
        "chapters",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("book_id", sa.Uuid(), sa.ForeignKey("books.id", ondelete="CASCADE"), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("start_page", sa.Integer(), nullable=False),
        sa.Column("end_page", sa.Integer(), nullable=False),
        sa.Column("summary_extractive", sa.Text(), nullable=False),
        sa.Column("ai_summary", sa.Text()),
        sa.Column("keywords", postgresql.JSONB(), nullable=False, server_default="[]"),
    )
    op.create_index("ix_chapters_book_id", "chapters", ["book_id"])

    op.create_table(
        "passages",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("book_id", sa.Uuid(), sa.ForeignKey("books.id", ondelete="CASCADE"), nullable=False),
        sa.Column("page", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("embedding", Vector(384), nullable=False),
    )
    op.create_index("ix_passages_book_id", "passages", ["book_id"])
    op.execute(
        "CREATE INDEX ix_passages_embedding ON passages USING hnsw (embedding vector_cosine_ops)"
    )


def downgrade() -> None:
    op.drop_table("passages")
    op.drop_table("chapters")
    op.drop_table("book_tags")
    op.drop_table("tags")
    op.drop_table("books")
