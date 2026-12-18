"""Phase 11 review, comment and export history records.

Approval binding and version lineage extend the existing Phase 02/09 rows. These two
tables hold reviewer comments and local download events. No table stores raw file bytes.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, utcnow


class ReviewComment(Base):
    __tablename__ = "review_comment"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("project.id", ondelete="RESTRICT"), nullable=False)
    version_id: Mapped[str] = mapped_column(
        ForeignKey("deliverable_version.id", ondelete="CASCADE"), nullable=False
    )
    section_id: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    body: Mapped[str] = mapped_column(Text, nullable=False, default="")
    author: Mapped[str] = mapped_column(String(60), nullable=False, default="prf_local")
    author_role: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    __table_args__ = (
        Index("ix_review_comment_version", "version_id", "created_at"),
        Index("ix_review_comment_project", "project_id", "created_at"),
    )


class DownloadEvent(Base):
    __tablename__ = "download_event"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str | None] = mapped_column(
        ForeignKey("project.id", ondelete="RESTRICT"), nullable=True
    )
    export_job_id: Mapped[str] = mapped_column(
        ForeignKey("export_job.id", ondelete="CASCADE"), nullable=False
    )
    artifact_id: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    actor: Mapped[str] = mapped_column(String(60), nullable=False, default="prf_local")
    filename: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    bytes_sent: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    __table_args__ = (
        Index("ix_download_event_job", "export_job_id", "occurred_at"),
        Index("ix_download_event_project", "project_id", "occurred_at"),
    )


__all__ = ["DownloadEvent", "ReviewComment"]
