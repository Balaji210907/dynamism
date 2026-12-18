"""phase 07 agent executions

Revision ID: d4e9f1a2b3c4
Revises: c1b8f30d4a62
Create Date: 2026-12-15 10:00:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d4e9f1a2b3c4"
down_revision: str | None = "c1b8f30d4a62"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "agent_execution",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("agent_id", sa.String(length=120), nullable=False),
        sa.Column("agent_version", sa.String(length=20), nullable=False),
        sa.Column("family", sa.String(length=30), nullable=False),
        sa.Column("project_id", sa.String(length=40), nullable=False),
        sa.Column("task_id", sa.String(length=40), nullable=False),
        sa.Column("request_id", sa.String(length=64), nullable=False),
        sa.Column("idempotency_key", sa.String(length=80), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("input_json", sa.Text(), nullable=False),
        sa.Column("output_json", sa.Text(), nullable=True),
        sa.Column("output_sha256", sa.String(length=64), nullable=True),
        sa.Column("skills_json", sa.Text(), nullable=False),
        sa.Column("tool_calls_json", sa.Text(), nullable=False),
        sa.Column("model_calls_json", sa.Text(), nullable=False),
        sa.Column("validation_json", sa.Text(), nullable=False),
        sa.Column("warnings_json", sa.Text(), nullable=False),
        sa.Column("context_json", sa.Text(), nullable=False),
        sa.Column("error_code", sa.String(length=60), nullable=True),
        sa.Column("error_detail", sa.Text(), nullable=True),
        sa.Column("duration_ms", sa.Float(), nullable=False),
        sa.Column("context_ms", sa.Float(), nullable=False),
        sa.Column("tool_ms", sa.Float(), nullable=False),
        sa.Column("skill_ms", sa.Float(), nullable=False),
        sa.Column("model_ms", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["project_id"], ["project.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["task_id"], ["task.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key"),
    )
    op.create_index("ix_agent_execution_project_created", "agent_execution", ["project_id", "created_at"])
    op.create_index("ix_agent_execution_task_created", "agent_execution", ["task_id", "created_at"])
    op.create_index("ix_agent_execution_agent_created", "agent_execution", ["agent_id", "created_at"])
    op.create_index("ix_agent_execution_status", "agent_execution", ["status"])


def downgrade() -> None:
    op.drop_index("ix_agent_execution_status", table_name="agent_execution")
    op.drop_index("ix_agent_execution_agent_created", table_name="agent_execution")
    op.drop_index("ix_agent_execution_task_created", table_name="agent_execution")
    op.drop_index("ix_agent_execution_project_created", table_name="agent_execution")
    op.drop_table("agent_execution")
