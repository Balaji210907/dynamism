"""Phase 09 transformation and artefact persistence.

Three tables store the transformation request lifecycle, one output per requested
deliverable, and the rendered artefacts with integrity metadata. Structured content
versions reuse the existing ``deliverable`` / ``deliverable_version`` tables.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..db.base import Base, utcnow


class TransformationRequest(Base):
    __tablename__ = "transformation_request"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("project.id", ondelete="RESTRICT"), nullable=False)
    task_id: Mapped[str] = mapped_column(ForeignKey("task.id", ondelete="CASCADE"), nullable=False)
    conversation_id: Mapped[str | None] = mapped_column(
        ForeignKey("conversation.id", ondelete="SET NULL"), nullable=True
    )
    workflow_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    request_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    config_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    deliverable_ids_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    formats_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="CREATED")
    timeline_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    timings_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    warnings_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    source_refs_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    # Phase 11: regeneration requests attach their new content version to the
    # reviewed deliverable instead of creating a disconnected deliverable.
    review_source_version_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    review_scope_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    error_code: Mapped[str | None] = mapped_column(String(60), nullable=True)
    error_detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(80), nullable=True, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    outputs: Mapped[list[TransformationOutput]] = relationship(
        back_populates="request", cascade="all, delete-orphan", order_by="TransformationOutput.ordinal"
    )

    __table_args__ = (
        Index("ix_transformation_project_created", "project_id", "created_at"),
        Index("ix_transformation_task_created", "task_id", "created_at"),
        Index("ix_transformation_status", "status"),
    )


class TransformationOutput(Base):
    __tablename__ = "transformation_output"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    request_id: Mapped[str] = mapped_column(
        ForeignKey("transformation_request.id", ondelete="CASCADE"), nullable=False
    )
    project_id: Mapped[str] = mapped_column(ForeignKey("project.id", ondelete="RESTRICT"), nullable=False)
    task_id: Mapped[str] = mapped_column(ForeignKey("task.id", ondelete="CASCADE"), nullable=False)
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    deliverable_id: Mapped[str] = mapped_column(String(120), nullable=False)
    deliverable_name: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    deliverable_version: Mapped[str] = mapped_column(String(20), nullable=False, default="")
    workflow_task_key: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    requested_formats_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="PENDING")
    execution_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    content_version_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    content_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    validation_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    warnings_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    error_code: Mapped[str | None] = mapped_column(String(60), nullable=True)
    error_detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    request: Mapped[TransformationRequest] = relationship(back_populates="outputs")
    artifacts: Mapped[list[Artifact]] = relationship(
        back_populates="output", cascade="all, delete-orphan", order_by="Artifact.created_at"
    )

    __table_args__ = (
        UniqueConstraint("request_id", "workflow_task_key", name="uq_transformation_output_task"),
        Index("ix_transformation_output_request", "request_id"),
        Index("ix_transformation_output_deliverable", "deliverable_id"),
    )


class Artifact(Base):
    __tablename__ = "artifact"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("project.id", ondelete="RESTRICT"), nullable=False)
    task_id: Mapped[str] = mapped_column(ForeignKey("task.id", ondelete="CASCADE"), nullable=False)
    request_id: Mapped[str] = mapped_column(
        ForeignKey("transformation_request.id", ondelete="CASCADE"), nullable=False
    )
    output_id: Mapped[str] = mapped_column(
        ForeignKey("transformation_output.id", ondelete="CASCADE"), nullable=False
    )
    workflow_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    deliverable_id: Mapped[str] = mapped_column(String(120), nullable=False)
    deliverable_version: Mapped[str] = mapped_column(String(20), nullable=False, default="")
    format: Mapped[str] = mapped_column(String(20), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(120), nullable=False, default="application/octet-stream")
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    storage_reference: Mapped[str] = mapped_column(String(300), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    renderer_id: Mapped[str] = mapped_column(String(60), nullable=False, default="")
    renderer_version: Mapped[str] = mapped_column(String(20), nullable=False, default="")
    template_id: Mapped[str] = mapped_column(String(60), nullable=False, default="")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    parent_artifact_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    content_version_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    validation_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="GENERATED")
    security_status: Mapped[str] = mapped_column(String(30), nullable=False, default="PENDING")
    security_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    is_mock: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    output: Mapped[TransformationOutput] = relationship(back_populates="artifacts")

    __table_args__ = (
        Index("ix_artifact_project_created", "project_id", "created_at"),
        Index("ix_artifact_request", "request_id"),
        Index("ix_artifact_output", "output_id"),
        Index("ix_artifact_content_version", "content_version_id"),
        UniqueConstraint("request_id", "output_id", "format", "version", name="uq_artifact_version"),
    )
