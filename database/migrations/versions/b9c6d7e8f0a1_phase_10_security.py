"""Phase 10 security, classification, disclosure and gate tables.

Revision ID: b9c6d7e8f0a1
Revises: f6a3b4c5d7e8
Create Date: 2026-12-16
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "b9c6d7e8f0a1"
down_revision: str | None = "f6a3b4c5d7e8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "artifact",
        sa.Column("security_status", sa.String(length=30), nullable=False, server_default="PENDING"),
    )
    op.add_column(
        "artifact",
        sa.Column("security_json", sa.Text(), nullable=False, server_default="{}"),
    )
    op.create_index("ix_artifact_security_status", "artifact", ["security_status"])

    op.create_table(
        "security_finding",
        sa.Column("id", sa.String(length=40), primary_key=True),
        sa.Column("project_id", sa.String(length=40), sa.ForeignKey("project.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("task_id", sa.String(length=40), sa.ForeignKey("task.id", ondelete="CASCADE"), nullable=True),
        sa.Column("resource_type", sa.String(length=40), nullable=False, server_default="artifact"),
        sa.Column("resource_id", sa.String(length=40), nullable=False, server_default=""),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("severity", sa.String(length=20), nullable=False, server_default="medium"),
        sa.Column("location", sa.String(length=200), nullable=False, server_default=""),
        sa.Column("method", sa.String(length=60), nullable=False, server_default=""),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0"),
        sa.Column("classification", sa.String(length=40), nullable=False, server_default="CONFIDENTIAL"),
        sa.Column("action", sa.String(length=20), nullable=False, server_default="REDACT"),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="open"),
        sa.Column("masked_value", sa.String(length=160), nullable=False, server_default=""),
        sa.Column("policy_version", sa.String(length=40), nullable=False, server_default="10.0.0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_security_finding_resource", "security_finding", ["resource_type", "resource_id"])
    op.create_index("ix_security_finding_project_created", "security_finding", ["project_id", "created_at"])
    op.create_index("ix_security_finding_category", "security_finding", ["category"])

    op.create_table(
        "security_gate_result",
        sa.Column("id", sa.String(length=40), primary_key=True),
        sa.Column("project_id", sa.String(length=40), sa.ForeignKey("project.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("task_id", sa.String(length=40), sa.ForeignKey("task.id", ondelete="CASCADE"), nullable=True),
        sa.Column("resource_type", sa.String(length=40), nullable=False, server_default="artifact"),
        sa.Column("resource_id", sa.String(length=40), nullable=False, server_default=""),
        sa.Column("transformation_id", sa.String(length=40), nullable=True),
        sa.Column("audience", sa.String(length=40), nullable=False, server_default="PUBLIC"),
        sa.Column("classification", sa.String(length=40), nullable=False, server_default="INTERNAL"),
        sa.Column("outcome", sa.String(length=20), nullable=False, server_default="INCOMPLETE"),
        sa.Column("release_blocked", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("checks_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("blocking_reasons_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("review_reasons_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("finding_ids_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("inspection_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("verification_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("policy_version", sa.String(length=40), nullable=False, server_default="10.0.0"),
        sa.Column("actor", sa.String(length=60), nullable=False, server_default="prf_local"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_security_gate_resource", "security_gate_result", ["resource_type", "resource_id", "created_at"])
    op.create_index("ix_security_gate_project_created", "security_gate_result", ["project_id", "created_at"])
    op.create_index("ix_security_gate_outcome", "security_gate_result", ["outcome"])

    op.create_table(
        "classification_assignment",
        sa.Column("id", sa.String(length=40), primary_key=True),
        sa.Column("project_id", sa.String(length=40), sa.ForeignKey("project.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("resource_type", sa.String(length=40), nullable=False),
        sa.Column("resource_id", sa.String(length=40), nullable=False, server_default=""),
        sa.Column("classification", sa.String(length=40), nullable=False),
        sa.Column("previous_classification", sa.String(length=40), nullable=False, server_default=""),
        sa.Column("source", sa.String(length=30), nullable=False, server_default="policy"),
        sa.Column("actor", sa.String(length=60), nullable=False, server_default="system"),
        sa.Column("reason", sa.String(length=500), nullable=False, server_default=""),
        sa.Column("policy_version", sa.String(length=40), nullable=False, server_default="10.0.0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_classification_assignment_resource", "classification_assignment", ["resource_type", "resource_id"])
    op.create_index("ix_classification_assignment_project", "classification_assignment", ["project_id", "created_at"])

    op.create_table(
        "disclosure_decision",
        sa.Column("id", sa.String(length=40), primary_key=True),
        sa.Column("project_id", sa.String(length=40), sa.ForeignKey("project.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("task_id", sa.String(length=40), sa.ForeignKey("task.id", ondelete="CASCADE"), nullable=True),
        sa.Column("resource_type", sa.String(length=40), nullable=False, server_default="artifact"),
        sa.Column("resource_id", sa.String(length=40), nullable=False, server_default=""),
        sa.Column("audience", sa.String(length=40), nullable=False, server_default="PUBLIC"),
        sa.Column("classification", sa.String(length=40), nullable=False, server_default="INTERNAL"),
        sa.Column("action", sa.String(length=20), nullable=False, server_default="ALLOW"),
        sa.Column("reason", sa.String(length=500), nullable=False, server_default=""),
        sa.Column("categories_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("policy_version", sa.String(length=40), nullable=False, server_default="10.0.0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_disclosure_decision_resource", "disclosure_decision", ["resource_type", "resource_id"])
    op.create_index("ix_disclosure_decision_project", "disclosure_decision", ["project_id", "created_at"])


def downgrade() -> None:
    op.drop_table("disclosure_decision")
    op.drop_table("classification_assignment")
    op.drop_table("security_gate_result")
    op.drop_table("security_finding")
    op.drop_index("ix_artifact_security_status", table_name="artifact")
    op.drop_column("artifact", "security_json")
    op.drop_column("artifact", "security_status")
