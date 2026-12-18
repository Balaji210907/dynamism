"""Phase 05 Canonical Evidence State tables.

CES rows are derived from Phase 03 extraction and Phase 04 observations. They are never
edited in place: a human correction creates a new row and every important change writes
a ``CesRevision`` row. Source text stays in the ingestion tables; these tables reference
it and copy only the verbatim span that each record is about.

Registered with the shared ``Base`` by ``dynamism.db.models``.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, utcnow


class EvidenceRecord(Base):
    """A verbatim, located observation that can support or contradict a claim.

    ``text`` is copied from the source or from a Phase 04 observation. The location
    columns keep the way back to the source. ``extraction_confidence`` says how sure
    the extractor is that the span was found and transcribed; it never means the
    statement is true.
    """

    __tablename__ = "evidence_record"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("project.id", ondelete="RESTRICT"), nullable=False)
    task_id: Mapped[str] = mapped_column(ForeignKey("task.id", ondelete="CASCADE"), nullable=False)
    source_id: Mapped[str] = mapped_column(
        ForeignKey("ingestion_source.id", ondelete="CASCADE"), nullable=False
    )
    observation_id: Mapped[str | None] = mapped_column(
        ForeignKey("multimodal_observation.id", ondelete="SET NULL"), nullable=True
    )
    segment_id: Mapped[str | None] = mapped_column(
        ForeignKey("extracted_segment.id", ondelete="SET NULL"), nullable=True
    )
    source_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    source_content_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    modality: Mapped[str] = mapped_column(String(20), nullable=False, default="document")
    evidence_kind: Mapped[str] = mapped_column(String(30), nullable=False, default="QUOTE")
    text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    text_hash: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    location_type: Mapped[str] = mapped_column(String(30), nullable=False, default="span")
    page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    slide_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sheet_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    row_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cell_reference: Mapped[str | None] = mapped_column(String(80), nullable=True)
    section_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    timestamp_start_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    timestamp_end_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bbox_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    extractor_id: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    adapter_version: Mapped[str] = mapped_column(String(20), nullable=False, default="1.0")
    model_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    model_version: Mapped[str | None] = mapped_column(String(60), nullable=True)
    extraction_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    confidence_basis: Mapped[str] = mapped_column(String(40), nullable=False, default="not_applicable")
    evidence_class: Mapped[str] = mapped_column(String(20), nullable=False, default="extracted")
    uncertainty: Mapped[str | None] = mapped_column(Text, nullable=True)
    classification: Mapped[str] = mapped_column(String(20), nullable=False, default="INTERNAL")
    classification_source: Mapped[str] = mapped_column(String(30), nullable=False, default="source")
    lifecycle_status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    correction_of: Mapped[str | None] = mapped_column(
        ForeignKey("evidence_record.id", ondelete="SET NULL"), nullable=True
    )
    correction_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    corrected_by: Mapped[str | None] = mapped_column(String(60), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    __table_args__ = (
        Index("ix_evidence_project", "project_id"),
        Index("ix_evidence_task_created", "task_id", "created_at"),
        Index("ix_evidence_source", "source_id"),
        Index("ix_evidence_observation", "observation_id"),
        Index("ix_evidence_lifecycle", "lifecycle_status"),
        Index("ix_evidence_classification", "classification"),
    )


class Claim(Base):
    """A factual assertion that a deliverable may state.

    ``verification_status`` and ``human_review_status`` are separate on purpose. A high
    extraction confidence never marks a claim verified. Only the deterministic span
    rule or a human reviewer can change the status, and ``verification_basis`` records
    which one did.
    """

    __tablename__ = "claim"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("project.id", ondelete="RESTRICT"), nullable=False)
    task_id: Mapped[str] = mapped_column(ForeignKey("task.id", ondelete="CASCADE"), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    normalised_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    claim_kind: Mapped[str] = mapped_column(String(20), nullable=False, default="FACT")
    origin: Mapped[str] = mapped_column(String(20), nullable=False, default="source_derived")
    verification_status: Mapped[str] = mapped_column(String(30), nullable=False, default="unverified")
    human_review_status: Mapped[str] = mapped_column(String(30), nullable=False, default="not_reviewed")
    verification_basis: Mapped[str] = mapped_column(String(40), nullable=False, default="none")
    extraction_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    relationship_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    uncertainty: Mapped[str | None] = mapped_column(Text, nullable=True)
    subject_entity_id: Mapped[str | None] = mapped_column(
        ForeignKey("ces_entity.id", ondelete="SET NULL"), nullable=True
    )
    time_period: Mapped[str | None] = mapped_column(String(120), nullable=True)
    classification: Mapped[str] = mapped_column(String(20), nullable=False, default="INTERNAL")
    classification_source: Mapped[str] = mapped_column(String(30), nullable=False, default="evidence")
    source_id: Mapped[str | None] = mapped_column(
        ForeignKey("ingestion_source.id", ondelete="SET NULL"), nullable=True
    )
    observation_id: Mapped[str | None] = mapped_column(
        ForeignKey("multimodal_observation.id", ondelete="SET NULL"), nullable=True
    )
    supersedes_claim_id: Mapped[str | None] = mapped_column(
        ForeignKey("claim.id", ondelete="SET NULL"), nullable=True
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    __table_args__ = (
        Index("ix_claim_project", "project_id"),
        Index("ix_claim_task_status", "task_id", "verification_status"),
        Index("ix_claim_task_origin", "task_id", "origin"),
        Index("ix_claim_observation", "observation_id"),
        Index("ix_claim_classification", "classification"),
    )


class ClaimEvidence(Base):
    """A link between a claim and one evidence record, with a role and provenance."""

    __tablename__ = "claim_evidence"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("project.id", ondelete="RESTRICT"), nullable=False)
    claim_id: Mapped[str] = mapped_column(ForeignKey("claim.id", ondelete="CASCADE"), nullable=False)
    evidence_id: Mapped[str] = mapped_column(
        ForeignKey("evidence_record.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="PRIMARY")
    relationship_type: Mapped[str] = mapped_column(String(20), nullable=False, default="direct")
    rationale: Mapped[str] = mapped_column(Text, nullable=False, default="")
    established_by: Mapped[str] = mapped_column(String(60), nullable=False, default="prf_local")
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_by: Mapped[str] = mapped_column(String(60), nullable=False, default="prf_local")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    __table_args__ = (
        Index("ix_claim_evidence_claim", "claim_id", "status"),
        Index("ix_claim_evidence_evidence", "evidence_id"),
    )


class CesEntity(Base):
    """A named thing with retained source evidence. Similar names are never merged silently."""

    __tablename__ = "ces_entity"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("project.id", ondelete="RESTRICT"), nullable=False)
    task_id: Mapped[str] = mapped_column(ForeignKey("task.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    canonical_name: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    entity_type: Mapped[str] = mapped_column(String(30), nullable=False, default="OTHER")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    aliases_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    evidence_id: Mapped[str | None] = mapped_column(
        ForeignKey("evidence_record.id", ondelete="SET NULL"), nullable=True
    )
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    resolution_status: Mapped[str] = mapped_column(String(20), nullable=False, default="proposed")
    resolution_reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    classification: Mapped[str] = mapped_column(String(20), nullable=False, default="INTERNAL")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    __table_args__ = (
        Index("ix_entity_task", "task_id"),
        Index("ix_entity_name", "project_id", "name"),
    )


class CesEntityAttribute(Base):
    __tablename__ = "ces_entity_attribute"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("project.id", ondelete="RESTRICT"), nullable=False)
    entity_id: Mapped[str] = mapped_column(ForeignKey("ces_entity.id", ondelete="CASCADE"), nullable=False)
    key: Mapped[str] = mapped_column(String(120), nullable=False)
    value_text: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    value_normalised: Mapped[str | None] = mapped_column(String(500), nullable=True)
    unit: Mapped[str | None] = mapped_column(String(20), nullable=True)
    evidence_id: Mapped[str | None] = mapped_column(
        ForeignKey("evidence_record.id", ondelete="SET NULL"), nullable=True
    )
    valid_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    valid_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    classification: Mapped[str] = mapped_column(String(20), nullable=False, default="INTERNAL")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    __table_args__ = (Index("ix_attribute_entity", "entity_id", "key"),)


class CesRelationship(Base):
    """A relationship between two CES records, with its own provenance."""

    __tablename__ = "ces_relationship"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("project.id", ondelete="RESTRICT"), nullable=False)
    task_id: Mapped[str] = mapped_column(ForeignKey("task.id", ondelete="CASCADE"), nullable=False)
    subject_type: Mapped[str] = mapped_column(String(20), nullable=False)
    subject_id: Mapped[str] = mapped_column(String(40), nullable=False)
    predicate: Mapped[str] = mapped_column(String(80), nullable=False)
    object_type: Mapped[str] = mapped_column(String(20), nullable=False)
    object_id: Mapped[str] = mapped_column(String(40), nullable=False)
    evidence_id: Mapped[str | None] = mapped_column(
        ForeignKey("evidence_record.id", ondelete="SET NULL"), nullable=True
    )
    relationship_type: Mapped[str] = mapped_column(String(20), nullable=False, default="direct")
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    rationale: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    __table_args__ = (
        Index("ix_relationship_subject", "subject_type", "subject_id"),
        Index("ix_relationship_object", "object_type", "object_id"),
        Index("ix_relationship_task", "task_id"),
    )


class CesEvent(Base):
    """An event on the CES timeline. An inferred or uncertain time stays flagged."""

    __tablename__ = "ces_event"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("project.id", ondelete="RESTRICT"), nullable=False)
    task_id: Mapped[str] = mapped_column(ForeignKey("task.id", ondelete="CASCADE"), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    event_type: Mapped[str] = mapped_column(String(60), nullable=False, default="other")
    start_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    end_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    timezone: Mapped[str | None] = mapped_column(String(60), nullable=True)
    precision: Mapped[str] = mapped_column(String(20), nullable=False, default="unknown")
    certainty: Mapped[str] = mapped_column(String(20), nullable=False, default="uncertain")
    entity_ids_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    evidence_id: Mapped[str | None] = mapped_column(
        ForeignKey("evidence_record.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    __table_args__ = (Index("ix_ces_event_task_start", "task_id", "start_at"),)


class CesQuantity(Base):
    """A number as written, plus a normalised value only when the unit is known."""

    __tablename__ = "ces_quantity"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("project.id", ondelete="RESTRICT"), nullable=False)
    claim_id: Mapped[str] = mapped_column(ForeignKey("claim.id", ondelete="CASCADE"), nullable=False)
    evidence_id: Mapped[str | None] = mapped_column(
        ForeignKey("evidence_record.id", ondelete="SET NULL"), nullable=True
    )
    subject_key: Mapped[str] = mapped_column(String(120), nullable=False, default="value")
    raw_text: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    original_value: Mapped[str] = mapped_column(String(60), nullable=False, default="")
    original_unit: Mapped[str | None] = mapped_column(String(20), nullable=True)
    normalised_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    normalised_unit: Mapped[str | None] = mapped_column(String(20), nullable=True)
    precision: Mapped[str] = mapped_column(String(20), nullable=False, default="exact")
    value_status: Mapped[str] = mapped_column(String(20), nullable=False, default="present")
    context: Mapped[str] = mapped_column(Text, nullable=False, default="")
    classification: Mapped[str] = mapped_column(String(20), nullable=False, default="INTERNAL")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    __table_args__ = (
        Index("ix_quantity_claim", "claim_id"),
        Index("ix_quantity_subject", "project_id", "subject_key"),
    )


class CesTemporal(Base):
    """A date or time as written, plus a normalised value and its precision."""

    __tablename__ = "ces_temporal"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("project.id", ondelete="RESTRICT"), nullable=False)
    claim_id: Mapped[str] = mapped_column(ForeignKey("claim.id", ondelete="CASCADE"), nullable=False)
    evidence_id: Mapped[str | None] = mapped_column(
        ForeignKey("evidence_record.id", ondelete="SET NULL"), nullable=True
    )
    subject_key: Mapped[str] = mapped_column(String(120), nullable=False, default="date")
    raw_text: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    normalised: Mapped[str | None] = mapped_column(String(40), nullable=True)
    precision: Mapped[str] = mapped_column(String(20), nullable=False, default="unknown")
    timezone: Mapped[str | None] = mapped_column(String(60), nullable=True)
    certainty: Mapped[str] = mapped_column(String(20), nullable=False, default="uncertain")
    classification: Mapped[str] = mapped_column(String(20), nullable=False, default="INTERNAL")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    __table_args__ = (Index("ix_temporal_claim", "claim_id"),)


class CesContradiction(Base):
    """A conflict between two claims. Both sides and their evidence are always kept."""

    __tablename__ = "ces_contradiction"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("project.id", ondelete="RESTRICT"), nullable=False)
    task_id: Mapped[str] = mapped_column(ForeignKey("task.id", ondelete="CASCADE"), nullable=False)
    kind: Mapped[str] = mapped_column(String(30), nullable=False, default="VALUE_CONFLICT")
    subject: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    left_claim_id: Mapped[str] = mapped_column(ForeignKey("claim.id", ondelete="CASCADE"), nullable=False)
    right_claim_id: Mapped[str] = mapped_column(ForeignKey("claim.id", ondelete="CASCADE"), nullable=False)
    left_evidence_id: Mapped[str | None] = mapped_column(
        ForeignKey("evidence_record.id", ondelete="SET NULL"), nullable=True
    )
    right_evidence_id: Mapped[str | None] = mapped_column(
        ForeignKey("evidence_record.id", ondelete="SET NULL"), nullable=True
    )
    left_value: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    right_value: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="potential")
    resolution: Mapped[str] = mapped_column(String(40), nullable=False, default="unresolved")
    resolution_rationale: Mapped[str] = mapped_column(Text, nullable=False, default="")
    resolved_by: Mapped[str | None] = mapped_column(String(60), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    __table_args__ = (
        Index("ix_contradiction_task", "task_id", "status"),
        Index("ix_contradiction_pair", "left_claim_id", "right_claim_id"),
    )


class CesRevision(Base):
    """Append-only change history for CES records."""

    __tablename__ = "ces_revision"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("project.id", ondelete="RESTRICT"), nullable=False)
    task_id: Mapped[str | None] = mapped_column(ForeignKey("task.id", ondelete="CASCADE"), nullable=True)
    record_type: Mapped[str] = mapped_column(String(30), nullable=False)
    record_id: Mapped[str] = mapped_column(String(40), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    change_type: Mapped[str] = mapped_column(String(30), nullable=False)
    actor: Mapped[str] = mapped_column(String(60), nullable=False, default="prf_local")
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    before_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    after_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    __table_args__ = (
        Index("ix_revision_record", "record_type", "record_id", "created_at"),
        Index("ix_revision_task", "task_id", "created_at"),
    )


class CesSnapshot(Base):
    """One recorded CES build for a task, so later changes do not rewrite history."""

    __tablename__ = "ces_snapshot"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("project.id", ondelete="RESTRICT"), nullable=False)
    task_id: Mapped[str] = mapped_column(ForeignKey("task.id", ondelete="CASCADE"), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    counts_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    built_by: Mapped[str] = mapped_column(String(60), nullable=False, default="prf_local")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    __table_args__ = (
        Index("ix_snapshot_task", "task_id", "created_at"),
        UniqueConstraint("task_id", "version", name="uq_snapshot_task_version"),
    )


CES_MODELS = (
    EvidenceRecord,
    Claim,
    ClaimEvidence,
    CesEntity,
    CesEntityAttribute,
    CesRelationship,
    CesEvent,
    CesQuantity,
    CesTemporal,
    CesContradiction,
    CesRevision,
    CesSnapshot,
)
