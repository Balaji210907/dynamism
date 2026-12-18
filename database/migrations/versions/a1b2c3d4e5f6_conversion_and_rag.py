"""Deterministic file conversion records and local RAG chunks.

Revision ID: a1b2c3d4e5f6
Revises: e9f0a1b2c3d4
Create Date: 2026-12-16
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "a1b2c3d4e5f6"
down_revision: str | None = "e9f0a1b2c3d4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "conversion_record",
        sa.Column("id", sa.String(length=40), primary_key=True),
        sa.Column("project_id", sa.String(length=40), sa.ForeignKey("project.id"), nullable=False),
        sa.Column("task_id", sa.String(length=40), nullable=True),
        sa.Column("source_id", sa.String(length=40), nullable=True),
        sa.Column("source_name", sa.String(length=300), nullable=False, server_default=""),
        sa.Column("source_format", sa.String(length=40), nullable=False, server_default=""),
        sa.Column("target_format", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False, server_default=""),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="CONVERTED"),
        sa.Column("filename", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("mime_type", sa.String(length=160), nullable=False, server_default="application/octet-stream"),
        sa.Column("size_bytes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("sha256", sa.String(length=64), nullable=True),
        sa.Column("renderer_id", sa.String(length=60), nullable=False, server_default=""),
        sa.Column("validation_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("warnings_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("metadata_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_conversion_project_created", "conversion_record", ["project_id", "created_at"])
    op.create_index("ix_conversion_source", "conversion_record", ["source_id"])
    op.create_table(
        "rag_chunk",
        sa.Column("id", sa.String(length=40), primary_key=True),
        sa.Column("project_id", sa.String(length=40), sa.ForeignKey("project.id", ondelete="CASCADE"), nullable=True),
        sa.Column("task_id", sa.String(length=40), sa.ForeignKey("task.id", ondelete="CASCADE"), nullable=True),
        sa.Column("source_id", sa.String(length=40), sa.ForeignKey("ingestion_source.id", ondelete="CASCADE"), nullable=True),
        sa.Column("scope", sa.String(length=20), nullable=False, server_default="source"),
        sa.Column("chunk_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("text", sa.Text(), nullable=False, server_default=""),
        sa.Column("locator_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("embedding_json", sa.Text(), nullable=True),
        sa.Column("embedding_model", sa.String(length=120), nullable=True),
        sa.Column("content_hash", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_rag_project_scope", "rag_chunk", ["project_id", "scope"])
    op.create_index("ix_rag_task", "rag_chunk", ["task_id"])
    op.create_index("ix_rag_source", "rag_chunk", ["source_id"])


def downgrade() -> None:
    op.drop_index("ix_rag_source", table_name="rag_chunk")
    op.drop_index("ix_rag_task", table_name="rag_chunk")
    op.drop_index("ix_rag_project_scope", table_name="rag_chunk")
    op.drop_table("rag_chunk")
    op.drop_index("ix_conversion_source", table_name="conversion_record")
    op.drop_index("ix_conversion_project_created", table_name="conversion_record")
    op.drop_table("conversion_record")
