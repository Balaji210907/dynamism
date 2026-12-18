"""Phase 11 human review, version binding and export records.

Revision ID: d7e8f9a0b1c2
Revises: c2d3e4f5a6b7
Create Date: 2026-12-16
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "d7e8f9a0b1c2"
down_revision: str | None = "c2d3e4f5a6b7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("deliverable_version", sa.Column("parent_version_id", sa.String(length=40), nullable=True))
    op.add_column(
        "deliverable_version",
        sa.Column("change_summary", sa.Text(), nullable=False, server_default=""),
    )
    op.add_column(
        "deliverable_version",
        sa.Column("superseded_by", sa.String(length=40), nullable=True),
    )

    op.add_column(
        "approval_record",
        sa.Column("content_hash_at_approval", sa.String(length=64), nullable=False, server_default=""),
    )
    op.add_column(
        "approval_record",
        sa.Column("approver_role", sa.String(length=40), nullable=False, server_default=""),
    )
    op.add_column(
        "approval_record",
        sa.Column("approver_clearance", sa.String(length=40), nullable=False, server_default=""),
    )
    op.add_column("approval_record", sa.Column("reason", sa.Text(), nullable=False, server_default=""))
    op.add_column(
        "approval_record",
        sa.Column("gates_snapshot_json", sa.Text(), nullable=False, server_default="[]"),
    )
    op.add_column(
        "approval_record",
        sa.Column("policy_version", sa.String(length=40), nullable=False, server_default=""),
    )
    op.add_column("approval_record", sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "approval_record",
        sa.Column("revoked_reason", sa.Text(), nullable=False, server_default=""),
    )

    op.add_column("artifact", sa.Column("content_version_id", sa.String(length=40), nullable=True))
    op.create_index("ix_artifact_content_version", "artifact", ["content_version_id"])
    # Existing Phase 09 artefacts belong to the content version stored on their output.
    op.execute(
        "UPDATE artifact SET content_version_id = ("
        "SELECT content_version_id FROM transformation_output WHERE transformation_output.id = artifact.output_id"
        ")"
    )

    op.add_column(
        "export_job",
        sa.Column("project_id", sa.String(length=40), nullable=True),
    )
    op.add_column(
        "export_job",
        sa.Column("requested_by", sa.String(length=60), nullable=False, server_default="prf_local"),
    )
    op.add_column(
        "export_job",
        sa.Column("version_ids_json", sa.Text(), nullable=False, server_default="[]"),
    )
    op.add_column(
        "export_job",
        sa.Column("artifact_ids_json", sa.Text(), nullable=False, server_default="[]"),
    )
    op.add_column(
        "export_job",
        sa.Column("manifest_json", sa.Text(), nullable=False, server_default="{}"),
    )
    op.add_column("export_job", sa.Column("error_code", sa.String(length=60), nullable=True))
    op.add_column("export_job", sa.Column("error_detail", sa.Text(), nullable=True))
    op.add_column("export_job", sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index("ix_export_job_project_created", "export_job", ["project_id", "created_at"])

    op.create_table(
        "review_comment",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("project_id", sa.String(length=40), nullable=False),
        sa.Column("version_id", sa.String(length=40), nullable=False),
        sa.Column("section_id", sa.String(length=120), nullable=False, server_default=""),
        sa.Column("body", sa.Text(), nullable=False, server_default=""),
        sa.Column("author", sa.String(length=60), nullable=False, server_default="prf_local"),
        sa.Column("author_role", sa.String(length=40), nullable=False, server_default=""),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["project.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["version_id"], ["deliverable_version.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_review_comment_version", "review_comment", ["version_id", "created_at"])
    op.create_index("ix_review_comment_project", "review_comment", ["project_id", "created_at"])

    op.create_table(
        "download_event",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("project_id", sa.String(length=40), nullable=True),
        sa.Column("export_job_id", sa.String(length=40), nullable=False),
        sa.Column("artifact_id", sa.String(length=40), nullable=False, server_default=""),
        sa.Column("actor", sa.String(length=60), nullable=False, server_default="prf_local"),
        sa.Column("filename", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("bytes_sent", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("sha256", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["project.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["export_job_id"], ["export_job.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_download_event_job", "download_event", ["export_job_id", "occurred_at"])
    op.create_index("ix_download_event_project", "download_event", ["project_id", "occurred_at"])


def downgrade() -> None:
    op.drop_index("ix_download_event_project", table_name="download_event")
    op.drop_index("ix_download_event_job", table_name="download_event")
    op.drop_table("download_event")
    op.drop_index("ix_review_comment_project", table_name="review_comment")
    op.drop_index("ix_review_comment_version", table_name="review_comment")
    op.drop_table("review_comment")

    op.drop_index("ix_export_job_project_created", table_name="export_job")
    op.drop_column("export_job", "finished_at")
    op.drop_column("export_job", "error_detail")
    op.drop_column("export_job", "error_code")
    op.drop_column("export_job", "manifest_json")
    op.drop_column("export_job", "artifact_ids_json")
    op.drop_column("export_job", "version_ids_json")
    op.drop_column("export_job", "requested_by")
    op.drop_column("export_job", "project_id")

    op.drop_index("ix_artifact_content_version", table_name="artifact")
    op.drop_column("artifact", "content_version_id")

    op.drop_column("approval_record", "revoked_reason")
    op.drop_column("approval_record", "revoked_at")
    op.drop_column("approval_record", "policy_version")
    op.drop_column("approval_record", "gates_snapshot_json")
    op.drop_column("approval_record", "reason")
    op.drop_column("approval_record", "approver_clearance")
    op.drop_column("approval_record", "approver_role")
    op.drop_column("approval_record", "content_hash_at_approval")

    op.drop_column("deliverable_version", "superseded_by")
    op.drop_column("deliverable_version", "change_summary")
    op.drop_column("deliverable_version", "parent_version_id")
