"""phase 05 canonical evidence state

Revision ID: c1b8f30d4a62
Revises: a7d4e21c9b30
Create Date: 2026-12-14 20:40:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c1b8f30d4a62"
down_revision: str | None = "a7d4e21c9b30"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "evidence_record",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("project_id", sa.String(length=40), nullable=False),
        sa.Column("task_id", sa.String(length=40), nullable=False),
        sa.Column("source_id", sa.String(length=40), nullable=False),
        sa.Column("observation_id", sa.String(length=40), nullable=True),
        sa.Column("segment_id", sa.String(length=40), nullable=True),
        sa.Column("source_version", sa.Integer(), nullable=False),
        sa.Column("source_content_hash", sa.String(length=64), nullable=True),
        sa.Column("modality", sa.String(length=20), nullable=False),
        sa.Column("evidence_kind", sa.String(length=30), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("text_hash", sa.String(length=64), nullable=False),
        sa.Column("location_type", sa.String(length=30), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=True),
        sa.Column("slide_number", sa.Integer(), nullable=True),
        sa.Column("sheet_name", sa.String(length=120), nullable=True),
        sa.Column("row_number", sa.Integer(), nullable=True),
        sa.Column("cell_reference", sa.String(length=80), nullable=True),
        sa.Column("section_path", sa.String(length=500), nullable=True),
        sa.Column("timestamp_start_ms", sa.Integer(), nullable=True),
        sa.Column("timestamp_end_ms", sa.Integer(), nullable=True),
        sa.Column("bbox_json", sa.Text(), nullable=False),
        sa.Column("extractor_id", sa.String(length=80), nullable=False),
        sa.Column("adapter_version", sa.String(length=20), nullable=False),
        sa.Column("model_id", sa.String(length=120), nullable=True),
        sa.Column("model_version", sa.String(length=60), nullable=True),
        sa.Column("extraction_confidence", sa.Float(), nullable=True),
        sa.Column("confidence_basis", sa.String(length=40), nullable=False),
        sa.Column("evidence_class", sa.String(length=20), nullable=False),
        sa.Column("uncertainty", sa.Text(), nullable=True),
        sa.Column("classification", sa.String(length=20), nullable=False),
        sa.Column("classification_source", sa.String(length=30), nullable=False),
        sa.Column("lifecycle_status", sa.String(length=20), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("correction_of", sa.String(length=40), nullable=True),
        sa.Column("correction_reason", sa.Text(), nullable=True),
        sa.Column("corrected_by", sa.String(length=60), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["project.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["task_id"], ["task.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_id"], ["ingestion_source.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["observation_id"], ["multimodal_observation.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["segment_id"], ["extracted_segment.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["correction_of"], ["evidence_record.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_evidence_project", "evidence_record", ["project_id"])
    op.create_index("ix_evidence_task_created", "evidence_record", ["task_id", "created_at"])
    op.create_index("ix_evidence_source", "evidence_record", ["source_id"])
    op.create_index("ix_evidence_observation", "evidence_record", ["observation_id"])
    op.create_index("ix_evidence_lifecycle", "evidence_record", ["lifecycle_status"])
    op.create_index("ix_evidence_classification", "evidence_record", ["classification"])

    op.create_table(
        "ces_entity",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("project_id", sa.String(length=40), nullable=False),
        sa.Column("task_id", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=300), nullable=False),
        sa.Column("canonical_name", sa.String(length=300), nullable=False),
        sa.Column("entity_type", sa.String(length=30), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("aliases_json", sa.Text(), nullable=False),
        sa.Column("evidence_id", sa.String(length=40), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("resolution_status", sa.String(length=20), nullable=False),
        sa.Column("resolution_reason", sa.Text(), nullable=False),
        sa.Column("classification", sa.String(length=20), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["project.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["task_id"], ["task.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["evidence_id"], ["evidence_record.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_entity_task", "ces_entity", ["task_id"])
    op.create_index("ix_entity_name", "ces_entity", ["project_id", "name"])

    op.create_table(
        "claim",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("project_id", sa.String(length=40), nullable=False),
        sa.Column("task_id", sa.String(length=40), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("normalised_text", sa.Text(), nullable=False),
        sa.Column("claim_kind", sa.String(length=20), nullable=False),
        sa.Column("origin", sa.String(length=20), nullable=False),
        sa.Column("verification_status", sa.String(length=30), nullable=False),
        sa.Column("human_review_status", sa.String(length=30), nullable=False),
        sa.Column("verification_basis", sa.String(length=40), nullable=False),
        sa.Column("extraction_confidence", sa.Float(), nullable=True),
        sa.Column("relationship_confidence", sa.Float(), nullable=True),
        sa.Column("uncertainty", sa.Text(), nullable=True),
        sa.Column("subject_entity_id", sa.String(length=40), nullable=True),
        sa.Column("time_period", sa.String(length=120), nullable=True),
        sa.Column("classification", sa.String(length=20), nullable=False),
        sa.Column("classification_source", sa.String(length=30), nullable=False),
        sa.Column("source_id", sa.String(length=40), nullable=True),
        sa.Column("observation_id", sa.String(length=40), nullable=True),
        sa.Column("supersedes_claim_id", sa.String(length=40), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["project.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["task_id"], ["task.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["subject_entity_id"], ["ces_entity.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["source_id"], ["ingestion_source.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["observation_id"], ["multimodal_observation.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["supersedes_claim_id"], ["claim.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_claim_project", "claim", ["project_id"])
    op.create_index("ix_claim_task_status", "claim", ["task_id", "verification_status"])
    op.create_index("ix_claim_task_origin", "claim", ["task_id", "origin"])
    op.create_index("ix_claim_observation", "claim", ["observation_id"])
    op.create_index("ix_claim_classification", "claim", ["classification"])

    op.create_table(
        "claim_evidence",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("project_id", sa.String(length=40), nullable=False),
        sa.Column("claim_id", sa.String(length=40), nullable=False),
        sa.Column("evidence_id", sa.String(length=40), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("relationship_type", sa.String(length=20), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("established_by", sa.String(length=60), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_by", sa.String(length=60), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["project.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["claim_id"], ["claim.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["evidence_id"], ["evidence_record.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_claim_evidence_claim", "claim_evidence", ["claim_id", "status"])
    op.create_index("ix_claim_evidence_evidence", "claim_evidence", ["evidence_id"])

    op.create_table(
        "ces_entity_attribute",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("project_id", sa.String(length=40), nullable=False),
        sa.Column("entity_id", sa.String(length=40), nullable=False),
        sa.Column("key", sa.String(length=120), nullable=False),
        sa.Column("value_text", sa.String(length=500), nullable=False),
        sa.Column("value_normalised", sa.String(length=500), nullable=True),
        sa.Column("unit", sa.String(length=20), nullable=True),
        sa.Column("evidence_id", sa.String(length=40), nullable=True),
        sa.Column("valid_from", sa.DateTime(timezone=True), nullable=True),
        sa.Column("valid_to", sa.DateTime(timezone=True), nullable=True),
        sa.Column("classification", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["project.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["entity_id"], ["ces_entity.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["evidence_id"], ["evidence_record.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_attribute_entity", "ces_entity_attribute", ["entity_id", "key"])

    op.create_table(
        "ces_relationship",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("project_id", sa.String(length=40), nullable=False),
        sa.Column("task_id", sa.String(length=40), nullable=False),
        sa.Column("subject_type", sa.String(length=20), nullable=False),
        sa.Column("subject_id", sa.String(length=40), nullable=False),
        sa.Column("predicate", sa.String(length=80), nullable=False),
        sa.Column("object_type", sa.String(length=20), nullable=False),
        sa.Column("object_id", sa.String(length=40), nullable=False),
        sa.Column("evidence_id", sa.String(length=40), nullable=True),
        sa.Column("relationship_type", sa.String(length=20), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["project.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["task_id"], ["task.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["evidence_id"], ["evidence_record.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_relationship_subject", "ces_relationship", ["subject_type", "subject_id"])
    op.create_index("ix_relationship_object", "ces_relationship", ["object_type", "object_id"])
    op.create_index("ix_relationship_task", "ces_relationship", ["task_id"])

    op.create_table(
        "ces_event",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("project_id", sa.String(length=40), nullable=False),
        sa.Column("task_id", sa.String(length=40), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("event_type", sa.String(length=60), nullable=False),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("timezone", sa.String(length=60), nullable=True),
        sa.Column("precision", sa.String(length=20), nullable=False),
        sa.Column("certainty", sa.String(length=20), nullable=False),
        sa.Column("entity_ids_json", sa.Text(), nullable=False),
        sa.Column("evidence_id", sa.String(length=40), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["project.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["task_id"], ["task.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["evidence_id"], ["evidence_record.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ces_event_task_start", "ces_event", ["task_id", "start_at"])

    op.create_table(
        "ces_quantity",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("project_id", sa.String(length=40), nullable=False),
        sa.Column("claim_id", sa.String(length=40), nullable=False),
        sa.Column("evidence_id", sa.String(length=40), nullable=True),
        sa.Column("subject_key", sa.String(length=120), nullable=False),
        sa.Column("raw_text", sa.String(length=120), nullable=False),
        sa.Column("original_value", sa.String(length=60), nullable=False),
        sa.Column("original_unit", sa.String(length=20), nullable=True),
        sa.Column("normalised_value", sa.Float(), nullable=True),
        sa.Column("normalised_unit", sa.String(length=20), nullable=True),
        sa.Column("precision", sa.String(length=20), nullable=False),
        sa.Column("value_status", sa.String(length=20), nullable=False),
        sa.Column("context", sa.Text(), nullable=False),
        sa.Column("classification", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["project.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["claim_id"], ["claim.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["evidence_id"], ["evidence_record.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_quantity_claim", "ces_quantity", ["claim_id"])
    op.create_index("ix_quantity_subject", "ces_quantity", ["project_id", "subject_key"])

    op.create_table(
        "ces_temporal",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("project_id", sa.String(length=40), nullable=False),
        sa.Column("claim_id", sa.String(length=40), nullable=False),
        sa.Column("evidence_id", sa.String(length=40), nullable=True),
        sa.Column("subject_key", sa.String(length=120), nullable=False),
        sa.Column("raw_text", sa.String(length=120), nullable=False),
        sa.Column("normalised", sa.String(length=40), nullable=True),
        sa.Column("precision", sa.String(length=20), nullable=False),
        sa.Column("timezone", sa.String(length=60), nullable=True),
        sa.Column("certainty", sa.String(length=20), nullable=False),
        sa.Column("classification", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["project.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["claim_id"], ["claim.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["evidence_id"], ["evidence_record.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_temporal_claim", "ces_temporal", ["claim_id"])

    op.create_table(
        "ces_contradiction",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("project_id", sa.String(length=40), nullable=False),
        sa.Column("task_id", sa.String(length=40), nullable=False),
        sa.Column("kind", sa.String(length=30), nullable=False),
        sa.Column("subject", sa.String(length=200), nullable=False),
        sa.Column("left_claim_id", sa.String(length=40), nullable=False),
        sa.Column("right_claim_id", sa.String(length=40), nullable=False),
        sa.Column("left_evidence_id", sa.String(length=40), nullable=True),
        sa.Column("right_evidence_id", sa.String(length=40), nullable=True),
        sa.Column("left_value", sa.String(length=120), nullable=False),
        sa.Column("right_value", sa.String(length=120), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("resolution", sa.String(length=40), nullable=False),
        sa.Column("resolution_rationale", sa.Text(), nullable=False),
        sa.Column("resolved_by", sa.String(length=60), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["project.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["task_id"], ["task.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["left_claim_id"], ["claim.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["right_claim_id"], ["claim.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["left_evidence_id"], ["evidence_record.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["right_evidence_id"], ["evidence_record.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_contradiction_task", "ces_contradiction", ["task_id", "status"])
    op.create_index("ix_contradiction_pair", "ces_contradiction", ["left_claim_id", "right_claim_id"])

    op.create_table(
        "ces_revision",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("project_id", sa.String(length=40), nullable=False),
        sa.Column("task_id", sa.String(length=40), nullable=True),
        sa.Column("record_type", sa.String(length=30), nullable=False),
        sa.Column("record_id", sa.String(length=40), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("change_type", sa.String(length=30), nullable=False),
        sa.Column("actor", sa.String(length=60), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("before_json", sa.Text(), nullable=False),
        sa.Column("after_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["project.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["task_id"], ["task.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_revision_record", "ces_revision", ["record_type", "record_id", "created_at"])
    op.create_index("ix_revision_task", "ces_revision", ["task_id", "created_at"])

    op.create_table(
        "ces_snapshot",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("project_id", sa.String(length=40), nullable=False),
        sa.Column("task_id", sa.String(length=40), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("counts_json", sa.Text(), nullable=False),
        sa.Column("built_by", sa.String(length=60), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["project.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["task_id"], ["task.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("task_id", "version", name="uq_snapshot_task_version"),
    )
    op.create_index("ix_snapshot_task", "ces_snapshot", ["task_id", "created_at"])

    # An evidence span is immutable. Lifecycle and version may change; the quoted text
    # and its source link may not. A correction writes a new row (CES-07).
    op.execute(
        "CREATE TRIGGER trg_evidence_span_immutable "
        "BEFORE UPDATE OF text, text_hash, source_id, observation_id, segment_id "
        "ON evidence_record BEGIN SELECT RAISE(ABORT, 'evidence span is immutable'); END"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_evidence_span_immutable")
    op.drop_index("ix_snapshot_task", table_name="ces_snapshot")
    op.drop_table("ces_snapshot")
    op.drop_index("ix_revision_task", table_name="ces_revision")
    op.drop_index("ix_revision_record", table_name="ces_revision")
    op.drop_table("ces_revision")
    op.drop_index("ix_contradiction_pair", table_name="ces_contradiction")
    op.drop_index("ix_contradiction_task", table_name="ces_contradiction")
    op.drop_table("ces_contradiction")
    op.drop_index("ix_temporal_claim", table_name="ces_temporal")
    op.drop_table("ces_temporal")
    op.drop_index("ix_quantity_subject", table_name="ces_quantity")
    op.drop_index("ix_quantity_claim", table_name="ces_quantity")
    op.drop_table("ces_quantity")
    op.drop_index("ix_ces_event_task_start", table_name="ces_event")
    op.drop_table("ces_event")
    op.drop_index("ix_relationship_task", table_name="ces_relationship")
    op.drop_index("ix_relationship_object", table_name="ces_relationship")
    op.drop_index("ix_relationship_subject", table_name="ces_relationship")
    op.drop_table("ces_relationship")
    op.drop_index("ix_attribute_entity", table_name="ces_entity_attribute")
    op.drop_table("ces_entity_attribute")
    op.drop_index("ix_claim_evidence_evidence", table_name="claim_evidence")
    op.drop_index("ix_claim_evidence_claim", table_name="claim_evidence")
    op.drop_table("claim_evidence")
    op.drop_index("ix_claim_classification", table_name="claim")
    op.drop_index("ix_claim_observation", table_name="claim")
    op.drop_index("ix_claim_task_origin", table_name="claim")
    op.drop_index("ix_claim_task_status", table_name="claim")
    op.drop_index("ix_claim_project", table_name="claim")
    op.drop_table("claim")
    op.drop_index("ix_entity_name", table_name="ces_entity")
    op.drop_index("ix_entity_task", table_name="ces_entity")
    op.drop_table("ces_entity")
    op.drop_index("ix_evidence_classification", table_name="evidence_record")
    op.drop_index("ix_evidence_lifecycle", table_name="evidence_record")
    op.drop_index("ix_evidence_observation", table_name="evidence_record")
    op.drop_index("ix_evidence_source", table_name="evidence_record")
    op.drop_index("ix_evidence_task_created", table_name="evidence_record")
    op.drop_index("ix_evidence_project", table_name="evidence_record")
    op.drop_table("evidence_record")
