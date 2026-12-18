"""Phase 11 remediation: link regeneration transformations to the reviewed version.

Revision ID: e9f0a1b2c3d4
Revises: d7e8f9a0b1c2
Create Date: 2026-12-16
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "e9f0a1b2c3d4"
down_revision: str | None = "d7e8f9a0b1c2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "transformation_request",
        sa.Column("review_source_version_id", sa.String(length=40), nullable=True),
    )
    op.add_column(
        "transformation_request",
        sa.Column("review_scope_json", sa.Text(), nullable=False, server_default="{}"),
    )


def downgrade() -> None:
    op.drop_column("transformation_request", "review_scope_json")
    op.drop_column("transformation_request", "review_source_version_id")
