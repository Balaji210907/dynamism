"""Phase 09 deliverable transformation and artefact tables.

Revision ID: f6a3b4c5d7e8
Revises: e5f2a3b4c6d7
Create Date: 2026-12-15
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision: str = "f6a3b4c5d7e8"
down_revision: str | None = "e5f2a3b4c6d7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "transformation_request",
        sa.Column("id", sa.String(length=40), primary_key=True),
        sa.Column("project_id", sa.String(length=40), sa.ForeignKey("project.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("task_id", sa.String(length=40), sa.ForeignKey("task.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "conversation_id",
            sa.String(length=40),
            sa.ForeignKey("conversation.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("workflow_id", sa.String(length=40), nullable=True),
        sa.Column("request_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("config_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("deliverable_ids_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("formats_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="CREATED"),
        sa.Column("timeline_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("timings_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("warnings_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("source_refs_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("error_code", sa.String(length=60), nullable=True),
        sa.Column("error_detail", sa.Text(), nullable=True),
        sa.Column("idempotency_key", sa.String(length=80), nullable=True, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_transformation_project_created", "transformation_request", ["project_id", "created_at"])
    op.create_index("ix_transformation_task_created", "transformation_request", ["task_id", "created_at"])
    op.create_index("ix_transformation_status", "transformation_request", ["status"])

    op.create_table(
        "transformation_output",
        sa.Column("id", sa.String(length=40), primary_key=True),
        sa.Column(
            "request_id",
            sa.String(length=40),
            sa.ForeignKey("transformation_request.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("project_id", sa.String(length=40), sa.ForeignKey("project.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("task_id", sa.String(length=40), sa.ForeignKey("task.id", ondelete="CASCADE"), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("deliverable_id", sa.String(length=120), nullable=False),
        sa.Column("deliverable_name", sa.String(length=200), nullable=False, server_default=""),
        sa.Column("deliverable_version", sa.String(length=20), nullable=False, server_default=""),
        sa.Column("workflow_task_key", sa.String(length=40), nullable=False, server_default=""),
        sa.Column("requested_formats_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="PENDING"),
        sa.Column("execution_id", sa.String(length=40), nullable=True),
        sa.Column("content_version_id", sa.String(length=40), nullable=True),
        sa.Column("content_sha256", sa.String(length=64), nullable=True),
        sa.Column("validation_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("warnings_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("error_code", sa.String(length=60), nullable=True),
        sa.Column("error_detail", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("request_id", "workflow_task_key", name="uq_transformation_output_task"),
    )
    op.create_index("ix_transformation_output_request", "transformation_output", ["request_id"])
    op.create_index("ix_transformation_output_deliverable", "transformation_output", ["deliverable_id"])

    op.create_table(
        "artifact",
        sa.Column("id", sa.String(length=40), primary_key=True),
        sa.Column("project_id", sa.String(length=40), sa.ForeignKey("project.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("task_id", sa.String(length=40), sa.ForeignKey("task.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "request_id",
            sa.String(length=40),
            sa.ForeignKey("transformation_request.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "output_id",
            sa.String(length=40),
            sa.ForeignKey("transformation_output.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("workflow_id", sa.String(length=40), nullable=True),
        sa.Column("deliverable_id", sa.String(length=120), nullable=False),
        sa.Column("deliverable_version", sa.String(length=20), nullable=False, server_default=""),
        sa.Column("format", sa.String(length=20), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("mime_type", sa.String(length=120), nullable=False, server_default="application/octet-stream"),
        sa.Column("content_sha256", sa.String(length=64), nullable=False),
        sa.Column("storage_reference", sa.String(length=300), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("renderer_id", sa.String(length=60), nullable=False, server_default=""),
        sa.Column("renderer_version", sa.String(length=20), nullable=False, server_default=""),
        sa.Column("template_id", sa.String(length=60), nullable=False, server_default=""),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("parent_artifact_id", sa.String(length=40), nullable=True),
        sa.Column("validation_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="GENERATED"),
        sa.Column("is_mock", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("request_id", "output_id", "format", "version", name="uq_artifact_version"),
    )
    op.create_index("ix_artifact_project_created", "artifact", ["project_id", "created_at"])
    op.create_index("ix_artifact_request", "artifact", ["request_id"])
    op.create_index("ix_artifact_output", "artifact", ["output_id"])


def downgrade() -> None:
    op.drop_index("ix_artifact_output", table_name="artifact")
    op.drop_index("ix_artifact_request", table_name="artifact")
    op.drop_index("ix_artifact_project_created", table_name="artifact")
    op.drop_table("artifact")
    op.drop_index("ix_transformation_output_deliverable", table_name="transformation_output")
    op.drop_index("ix_transformation_output_request", table_name="transformation_output")
    op.drop_table("transformation_output")
    op.drop_index("ix_transformation_status", table_name="transformation_request")
    op.drop_index("ix_transformation_task_created", table_name="transformation_request")
    op.drop_index("ix_transformation_project_created", table_name="transformation_request")
    op.drop_table("transformation_request")
