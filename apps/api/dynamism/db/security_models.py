"""Phase 10 security records.

Findings store masked values only. Gate rows store decisions and the identifiers of the
findings that produced them, never source text or secrets.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, utcnow


class SecurityFinding(Base):
    __tablename__ = "security_finding"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("project.id", ondelete="RESTRICT"), nullable=False)
    task_id: Mapped[str | None] = mapped_column(
        ForeignKey("task.id", ondelete="CASCADE"), nullable=True
    )
    resource_type: Mapped[str] = mapped_column(String(40), nullable=False, default="artifact")
    resource_id: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")
    location: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    method: Mapped[str] = mapped_column(String(60), nullable=False, default="")
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    classification: Mapped[str] = mapped_column(String(40), nullable=False, default="CONFIDENTIAL")
    action: Mapped[str] = mapped_column(String(20), nullable=False, default="REDACT")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open")
    masked_value: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    policy_version: Mapped[str] = mapped_column(String(40), nullable=False, default="10.0.0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    __table_args__ = (
        Index("ix_security_finding_resource", "resource_type", "resource_id"),
        Index("ix_security_finding_project_created", "project_id", "created_at"),
        Index("ix_security_finding_category", "category"),
    )


class SecurityGateResult(Base):
    __tablename__ = "security_gate_result"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("project.id", ondelete="RESTRICT"), nullable=False)
    task_id: Mapped[str | None] = mapped_column(ForeignKey("task.id", ondelete="CASCADE"), nullable=True)
    resource_type: Mapped[str] = mapped_column(String(40), nullable=False, default="artifact")
    resource_id: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    transformation_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    audience: Mapped[str] = mapped_column(String(40), nullable=False, default="PUBLIC")
    classification: Mapped[str] = mapped_column(String(40), nullable=False, default="INTERNAL")
    outcome: Mapped[str] = mapped_column(String(20), nullable=False, default="INCOMPLETE")
    release_blocked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    checks_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    blocking_reasons_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    review_reasons_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    finding_ids_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    inspection_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    verification_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    policy_version: Mapped[str] = mapped_column(String(40), nullable=False, default="10.0.0")
    actor: Mapped[str] = mapped_column(String(60), nullable=False, default="prf_local")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    __table_args__ = (
        Index("ix_security_gate_resource", "resource_type", "resource_id", "created_at"),
        Index("ix_security_gate_project_created", "project_id", "created_at"),
        Index("ix_security_gate_outcome", "outcome"),
    )


class ClassificationAssignment(Base):
    __tablename__ = "classification_assignment"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str | None] = mapped_column(
        ForeignKey("project.id", ondelete="RESTRICT"), nullable=True
    )
    resource_type: Mapped[str] = mapped_column(String(40), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    classification: Mapped[str] = mapped_column(String(40), nullable=False)
    previous_classification: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    source: Mapped[str] = mapped_column(String(30), nullable=False, default="policy")
    actor: Mapped[str] = mapped_column(String(60), nullable=False, default="system")
    reason: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    policy_version: Mapped[str] = mapped_column(String(40), nullable=False, default="10.0.0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    __table_args__ = (
        Index("ix_classification_assignment_resource", "resource_type", "resource_id"),
        Index("ix_classification_assignment_project", "project_id", "created_at"),
    )


class DisclosureDecisionRecord(Base):
    __tablename__ = "disclosure_decision"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("project.id", ondelete="RESTRICT"), nullable=False)
    task_id: Mapped[str | None] = mapped_column(ForeignKey("task.id", ondelete="CASCADE"), nullable=True)
    resource_type: Mapped[str] = mapped_column(String(40), nullable=False, default="artifact")
    resource_id: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    audience: Mapped[str] = mapped_column(String(40), nullable=False, default="PUBLIC")
    classification: Mapped[str] = mapped_column(String(40), nullable=False, default="INTERNAL")
    action: Mapped[str] = mapped_column(String(20), nullable=False, default="ALLOW")
    reason: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    categories_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    policy_version: Mapped[str] = mapped_column(String(40), nullable=False, default="10.0.0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    __table_args__ = (
        Index("ix_disclosure_decision_resource", "resource_type", "resource_id"),
        Index("ix_disclosure_decision_project", "project_id", "created_at"),
    )


__all__ = [
    "ClassificationAssignment",
    "DisclosureDecisionRecord",
    "SecurityFinding",
    "SecurityGateResult",
]
