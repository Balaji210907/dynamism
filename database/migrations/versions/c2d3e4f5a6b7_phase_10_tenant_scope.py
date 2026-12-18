"""Phase 10 tenant boundary on projects.

Revision ID: c2d3e4f5a6b7
Revises: b9c6d7e8f0a1
Create Date: 2026-12-16
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "c2d3e4f5a6b7"
down_revision: str | None = "b9c6d7e8f0a1"
branch_labels = None
depends_on = None

DEFAULT_TENANT = "tnt_local"


def upgrade() -> None:
    op.add_column(
        "project",
        sa.Column("tenant_id", sa.String(length=40), nullable=False, server_default=DEFAULT_TENANT),
    )
    op.create_index("ix_project_tenant_id", "project", ["tenant_id"])


def downgrade() -> None:
    op.drop_index("ix_project_tenant_id", table_name="project")
    op.drop_column("project", "tenant_id")
