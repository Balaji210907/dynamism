"""phase 04 multimodal observations

Revision ID: a7d4e21c9b30
Revises: 5f1c9a2b7d10
Create Date: 2026-12-14 18:10:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a7d4e21c9b30"
down_revision: str | None = "5f1c9a2b7d10"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "multimodal_observation",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("project_id", sa.String(length=40), nullable=False),
        sa.Column("task_id", sa.String(length=40), nullable=False),
        sa.Column("source_id", sa.String(length=40), nullable=False),
        sa.Column("job_id", sa.String(length=40), nullable=True),
        sa.Column("schema_version", sa.Integer(), nullable=False),
        sa.Column("modality", sa.String(length=20), nullable=False),
        sa.Column("observation_type", sa.String(length=60), nullable=False),
        sa.Column("label", sa.String(length=300), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("structured_json", sa.Text(), nullable=False),
        sa.Column("locator_json", sa.Text(), nullable=False),
        sa.Column("related_sources_json", sa.Text(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("confidence_basis", sa.String(length=40), nullable=False),
        sa.Column("uncertainty", sa.Text(), nullable=True),
        sa.Column("evidence_class", sa.String(length=20), nullable=False),
        sa.Column("extraction_method", sa.String(length=80), nullable=False),
        sa.Column("adapter_id", sa.String(length=60), nullable=False),
        sa.Column("adapter_version", sa.String(length=20), nullable=False),
        sa.Column("model_id", sa.String(length=120), nullable=True),
        sa.Column("model_version", sa.String(length=60), nullable=True),
        sa.Column("validation_status", sa.String(length=30), nullable=False),
        sa.Column("warnings_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["project.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["task_id"], ["task.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_id"], ["ingestion_source.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_observation_source", "multimodal_observation", ["source_id"])
    op.create_index("ix_observation_task", "multimodal_observation", ["task_id"])
    op.create_index("ix_observation_type", "multimodal_observation", ["observation_type"])
    op.create_index("ix_observation_modality", "multimodal_observation", ["modality"])


def downgrade() -> None:
    op.drop_index("ix_observation_modality", table_name="multimodal_observation")
    op.drop_index("ix_observation_type", table_name="multimodal_observation")
    op.drop_index("ix_observation_task", table_name="multimodal_observation")
    op.drop_index("ix_observation_source", table_name="multimodal_observation")
    op.drop_table("multimodal_observation")
