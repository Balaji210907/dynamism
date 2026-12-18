"""Phase 08 orchestration persistence: workflows, versioned plans, tasks and checkpoints.

Only the minimum durable state is stored here. Task outputs stay in Phase 07
``agent_execution`` rows; workflow task rows keep the execution reference and output hash.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..db.base import Base, utcnow


class Workflow(Base):
    __tablename__ = "workflow"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("project.id", ondelete="RESTRICT"), nullable=False)
    task_id: Mapped[str] = mapped_column(ForeignKey("task.id", ondelete="CASCADE"), nullable=False)
    conversation_id: Mapped[str | None] = mapped_column(
        ForeignKey("conversation.id", ondelete="SET NULL"), nullable=True
    )
    objective: Mapped[str] = mapped_column(Text, nullable=False, default="")
    focus: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    constraints_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="CREATED")
    planner_mode: Mapped[str] = mapped_column(String(20), nullable=False, default="")
    planner_is_mock: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    planner_warnings_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    plan_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    approval_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    approval_state: Mapped[str] = mapped_column(String(20), nullable=False, default="NOT_REQUIRED")
    approval_reason: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    approved_by: Mapped[str | None] = mapped_column(String(60), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    max_parallelism: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    pause_requested: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    cancel_requested: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    run_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    recovery_warnings_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    result_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(80), nullable=True, unique=True)
    error_code: Mapped[str | None] = mapped_column(String(60), nullable=True)
    error_detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    tasks: Mapped[list[WorkflowTask]] = relationship(
        back_populates="workflow", cascade="all, delete-orphan", order_by="WorkflowTask.ordinal"
    )
    plans: Mapped[list[WorkflowPlan]] = relationship(
        back_populates="workflow", cascade="all, delete-orphan", order_by="WorkflowPlan.version"
    )
    checkpoints: Mapped[list[WorkflowCheckpoint]] = relationship(
        back_populates="workflow", cascade="all, delete-orphan", order_by="WorkflowCheckpoint.version"
    )

    __table_args__ = (
        Index("ix_workflow_project_created", "project_id", "created_at"),
        Index("ix_workflow_task_created", "task_id", "created_at"),
        Index("ix_workflow_status", "status"),
    )


class WorkflowPlan(Base):
    __tablename__ = "workflow_plan"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    workflow_id: Mapped[str] = mapped_column(
        ForeignKey("workflow.id", ondelete="CASCADE"), nullable=False
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    planner_mode: Mapped[str] = mapped_column(String(20), nullable=False, default="")
    planner_is_mock: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    plan_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    validation_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    workflow: Mapped[Workflow] = relationship(back_populates="plans")

    __table_args__ = (
        UniqueConstraint("workflow_id", "version", name="uq_workflow_plan_version"),
        Index("ix_workflow_plan_workflow", "workflow_id"),
    )


class WorkflowTask(Base):
    __tablename__ = "workflow_task"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    workflow_id: Mapped[str] = mapped_column(
        ForeignKey("workflow.id", ondelete="CASCADE"), nullable=False
    )
    task_key: Mapped[str] = mapped_column(String(40), nullable=False)
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    title: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    purpose: Mapped[str] = mapped_column(Text, nullable=False, default="")
    agent_id: Mapped[str] = mapped_column(String(120), nullable=False)
    agent_version: Mapped[str] = mapped_column(String(20), nullable=False)
    required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    skills_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    depends_on_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    condition_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    input_refs_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    on_dependency_failure: Mapped[str] = mapped_column(String(20), nullable=False, default="block")
    input_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    output_contract_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    timeout_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=120)
    retry_policy_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="PENDING")
    attempt: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    execution_id: Mapped[str | None] = mapped_column(
        ForeignKey("agent_execution.id", ondelete="SET NULL"), nullable=True
    )
    executions_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    output_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    validation_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    warnings_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    error_code: Mapped[str | None] = mapped_column(String(60), nullable=True)
    error_detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    blocked_by_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    queued_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    queue_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    workflow: Mapped[Workflow] = relationship(back_populates="tasks")

    __table_args__ = (
        UniqueConstraint("workflow_id", "task_key", name="uq_workflow_task_key"),
        Index("ix_workflow_task_workflow_status", "workflow_id", "status"),
        Index("ix_workflow_task_execution", "execution_id"),
    )


class WorkflowCheckpoint(Base):
    __tablename__ = "workflow_checkpoint"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    workflow_id: Mapped[str] = mapped_column(
        ForeignKey("workflow.id", ondelete="CASCADE"), nullable=False
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    reason: Mapped[str] = mapped_column(String(60), nullable=False, default="")
    state_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    workflow: Mapped[Workflow] = relationship(back_populates="checkpoints")

    __table_args__ = (
        UniqueConstraint("workflow_id", "version", name="uq_workflow_checkpoint_version"),
        Index("ix_workflow_checkpoint_workflow", "workflow_id"),
    )
