"""phase 03 ingestion

Revision ID: 5f1c9a2b7d10
Revises: 33aa5b7397a9
Create Date: 2026-12-14 14:30:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "5f1c9a2b7d10"
down_revision: str | None = "33aa5b7397a9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("task_input", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("text_role", sa.String(length=20), nullable=False, server_default="instruction")
        )

    op.create_table(
        "ingestion_source",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("project_id", sa.String(length=40), nullable=False),
        sa.Column("task_id", sa.String(length=40), nullable=False),
        sa.Column("task_input_id", sa.String(length=40), nullable=True),
        sa.Column("parent_source_id", sa.String(length=40), nullable=True),
        sa.Column("source_type", sa.String(length=20), nullable=False),
        sa.Column("source_name", sa.String(length=300), nullable=False),
        sa.Column("text_role", sa.String(length=20), nullable=True),
        sa.Column("original_filename", sa.String(length=255), nullable=True),
        sa.Column("normalized_filename", sa.String(length=255), nullable=True),
        sa.Column("submitted_url", sa.String(length=2048), nullable=True),
        sa.Column("resolved_url", sa.String(length=2048), nullable=True),
        sa.Column("canonical_url", sa.String(length=2048), nullable=True),
        sa.Column("media_type", sa.String(length=160), nullable=True),
        sa.Column("detected_format", sa.String(length=40), nullable=True),
        sa.Column("content_hash", sa.String(length=64), nullable=True),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("storage_reference", sa.String(length=300), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ingestion_status", sa.String(length=30), nullable=False),
        sa.Column("extraction_status", sa.String(length=30), nullable=False),
        sa.Column("security_status", sa.String(length=30), nullable=False),
        sa.Column("error_code", sa.String(length=60), nullable=True),
        sa.Column("error_detail", sa.Text(), nullable=True),
        sa.Column("http_status", sa.Integer(), nullable=True),
        sa.Column("redirect_chain_json", sa.Text(), nullable=False),
        sa.Column("metadata_json", sa.Text(), nullable=False),
        sa.Column("schema_version", sa.Integer(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["project.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["task_id"], ["task.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["task_input_id"], ["task_input.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["parent_source_id"], ["ingestion_source.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("task_input_id"),
    )
    with op.batch_alter_table("ingestion_source", schema=None) as batch_op:
        batch_op.create_index("ix_source_task", ["task_id"], unique=False)
        batch_op.create_index("ix_source_project", ["project_id"], unique=False)
        batch_op.create_index("ix_source_status", ["ingestion_status"], unique=False)
        batch_op.create_index("ix_source_hash", ["content_hash"], unique=False)
        batch_op.create_index("ix_source_parent", ["parent_source_id"], unique=False)

    op.create_table(
        "extracted_content",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("source_id", sa.String(length=40), nullable=False),
        sa.Column("content_type", sa.String(length=40), nullable=False),
        sa.Column("text_content", sa.Text(), nullable=False),
        sa.Column("structural_json", sa.Text(), nullable=False),
        sa.Column("extraction_method", sa.String(length=80), nullable=False),
        sa.Column("extraction_version", sa.String(length=20), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("char_count", sa.Integer(), nullable=False),
        sa.Column("word_count", sa.Integer(), nullable=False),
        sa.Column("warnings_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["source_id"], ["ingestion_source.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source_id"),
    )

    op.create_table(
        "extracted_segment",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("content_id", sa.String(length=40), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("location_type", sa.String(length=30), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=True),
        sa.Column("slide_number", sa.Integer(), nullable=True),
        sa.Column("sheet_name", sa.String(length=120), nullable=True),
        sa.Column("row_number", sa.Integer(), nullable=True),
        sa.Column("cell_reference", sa.String(length=80), nullable=True),
        sa.Column("section_path", sa.String(length=500), nullable=True),
        sa.Column("timestamp_start_ms", sa.Integer(), nullable=True),
        sa.Column("timestamp_end_ms", sa.Integer(), nullable=True),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("meta_json", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["content_id"], ["extracted_content.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("extracted_segment", schema=None) as batch_op:
        batch_op.create_index("ix_segment_content_ordinal", ["content_id", "ordinal"], unique=False)

    with op.batch_alter_table("job", schema=None) as batch_op:
        batch_op.add_column(sa.Column("source_id", sa.String(length=40), nullable=True))
        batch_op.create_index("ix_job_source", ["source_id"], unique=False)
        batch_op.create_foreign_key(
            "fk_job_source", "ingestion_source", ["source_id"], ["id"], ondelete="SET NULL"
        )


def downgrade() -> None:
    with op.batch_alter_table("job", schema=None) as batch_op:
        batch_op.drop_constraint("fk_job_source", type_="foreignkey")
        batch_op.drop_index("ix_job_source")
        batch_op.drop_column("source_id")

    with op.batch_alter_table("extracted_segment", schema=None) as batch_op:
        batch_op.drop_index("ix_segment_content_ordinal")
    op.drop_table("extracted_segment")
    op.drop_table("extracted_content")
    with op.batch_alter_table("ingestion_source", schema=None) as batch_op:
        batch_op.drop_index("ix_source_parent")
        batch_op.drop_index("ix_source_hash")
        batch_op.drop_index("ix_source_status")
        batch_op.drop_index("ix_source_project")
        batch_op.drop_index("ix_source_task")
    op.drop_table("ingestion_source")
    with op.batch_alter_table("task_input", schema=None) as batch_op:
        batch_op.drop_column("text_role")
