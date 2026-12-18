"""Durable event log and SSE delivery.

Events are written to SQLite in the same transaction as the state change. The SSE
endpoint tails the table, so ``Last-Event-ID`` replay and cross-process delivery work
without a broker (ADR-032).
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable, Iterator

from sqlalchemy import select
from sqlalchemy.orm import Session

from ...db.models import EventRecord
from ...db.session import transaction
from ...ids import new_ulid


class EventType:
    TASK_CREATED = "task.created"
    TASK_QUEUED = "task.queued"
    TASK_STARTED = "task.started"
    TASK_PROGRESS = "task.progress"
    AGENT_STARTED = "agent.started"
    AGENT_COMPLETED = "agent.completed"
    VERIFICATION_STARTED = "verification.started"
    VERIFICATION_COMPLETED = "verification.completed"
    REVIEW_REQUIRED = "review.required"
    TASK_FAILED = "task.failed"
    TASK_CANCELLED = "task.cancelled"
    TASK_PLANNED = "task.planned"
    TASK_PARTIAL = "task.partial"
    SOURCE_REGISTERED = "source.registered"
    SOURCE_VALIDATING = "source.validating"
    SOURCE_SECURITY_CHECKING = "source.security_checking"
    SOURCE_QUEUED = "source.queued"
    SOURCE_EXTRACTING = "source.extracting"
    SOURCE_NORMALIZING = "source.normalizing"
    SOURCE_COMPLETED = "source.completed"
    SOURCE_COMPLETED_WITH_WARNINGS = "source.completed_with_warnings"
    SOURCE_FAILED = "source.failed"
    SOURCE_CANCELLED = "source.cancelled"
    INGESTION_COMPLETED = "ingestion.completed"
    MULTIMODAL_JOB_CREATED = "multimodal.job.created"
    MULTIMODAL_JOB_STARTED = "multimodal.job.started"
    MULTIMODAL_MODALITY_DETECTED = "multimodal.modality.detected"
    MULTIMODAL_STAGE_STARTED = "multimodal.stage.started"
    MULTIMODAL_STAGE_COMPLETED = "multimodal.stage.completed"
    MULTIMODAL_OBSERVATION_CREATED = "multimodal.observation.created"
    MULTIMODAL_VALIDATION_COMPLETED = "multimodal.validation.completed"
    MULTIMODAL_PARTIALLY_COMPLETED = "multimodal.job.partially_completed"
    MULTIMODAL_COMPLETED = "multimodal.job.completed"
    MULTIMODAL_FAILED = "multimodal.job.failed"
    MULTIMODAL_CANCELLED = "multimodal.job.cancelled"
    EVIDENCE_CREATED = "evidence.created"
    EVIDENCE_LINKED = "evidence.linked"
    CLAIM_CREATED = "claim.created"
    CLAIM_UPDATED = "claim.updated"
    CONTRADICTION_DETECTED = "contradiction.detected"
    CONTRADICTION_REVIEWED = "contradiction.reviewed"
    VERIFICATION_CHANGED = "verification.changed"
    CES_UPDATED = "ces.updated"
    EXPORT_READY = "export.ready"
    CONVERSATION_MESSAGE = "conversation.message"
    WORKFLOW_CREATED = "workflow.created"
    WORKFLOW_PLAN_GENERATED = "workflow.plan.generated"
    WORKFLOW_PLAN_APPROVED = "workflow.plan.approved"
    WORKFLOW_PLAN_REJECTED = "workflow.plan.rejected"
    WORKFLOW_STARTED = "workflow.started"
    WORKFLOW_TASK_READY = "workflow.task.ready"
    WORKFLOW_TASK_STARTED = "workflow.task.started"
    WORKFLOW_TASK_COMPLETED = "workflow.task.completed"
    WORKFLOW_TASK_FAILED = "workflow.task.failed"
    WORKFLOW_TASK_RETRIED = "workflow.task.retried"
    WORKFLOW_TASK_BLOCKED = "workflow.task.blocked"
    WORKFLOW_TASK_SKIPPED = "workflow.task.skipped"
    WORKFLOW_PAUSED = "workflow.paused"
    WORKFLOW_RESUMED = "workflow.resumed"
    WORKFLOW_CANCELLED = "workflow.cancelled"
    WORKFLOW_COMPLETED = "workflow.completed"
    WORKFLOW_PARTIAL = "workflow.partial"
    WORKFLOW_FAILED = "workflow.failed"
    WORKFLOW_BLOCKED = "workflow.blocked"
    TRANSFORMATION_CREATED = "transformation.created"
    TRANSFORMATION_STATUS = "transformation.status"
    TRANSFORMATION_OUTPUT_COMPLETED = "transformation.output.completed"
    TRANSFORMATION_ARTIFACT_CREATED = "transformation.artifact.created"
    TRANSFORMATION_COMPLETED = "transformation.completed"
    SECURITY_GATE_EVALUATED = "security.gate.evaluated"
    SECURITY_FINDING_RECORDED = "security.finding.recorded"
    REVIEW_REQUESTED = "review.requested"
    REVIEW_COMMENT_ADDED = "review.comment.added"
    REVIEW_COMMENT_RESOLVED = "review.comment.resolved"
    REVIEW_VERSION_CREATED = "review.version.created"
    REVIEW_APPROVED = "review.approved"
    REVIEW_REJECTED = "review.rejected"
    REVIEW_REGENERATION_REQUESTED = "review.regeneration.requested"
    APPROVAL_REVOKED = "approval.revoked"
    EXPORT_CREATED = "export.created"
    EXPORT_BLOCKED = "export.blocked"
    EXPORT_DOWNLOADED = "export.downloaded"
    # Stage metrics are deliberately not events; they never join a task transaction.


def emit(
    session: Session,
    event_type: str,
    *,
    task_id: str | None = None,
    conversation_id: str | None = None,
    payload: dict[str, object] | None = None,
) -> EventRecord:
    record = EventRecord(
        event_id=f"evt_{new_ulid()}",
        type=event_type,
        task_id=task_id,
        conversation_id=conversation_id,
        payload_json=json.dumps(payload or {}, ensure_ascii=False, default=str),
    )
    session.add(record)
    session.flush()
    return record


def emit_idempotent(
    session: Session,
    event_type: str,
    *,
    dedupe_key: str,
    task_id: str | None = None,
    conversation_id: str | None = None,
    payload: dict[str, object] | None = None,
) -> EventRecord:
    """Write one event per dedupe key. Repeated delivery returns the existing row."""
    import hashlib

    event_id = "evt_" + hashlib.sha256(dedupe_key.encode("utf-8")).hexdigest()[:24]
    existing = session.execute(
        select(EventRecord).where(EventRecord.event_id == event_id)
    ).scalar_one_or_none()
    if existing is not None:
        return existing
    record = EventRecord(
        event_id=event_id,
        type=event_type,
        task_id=task_id,
        conversation_id=conversation_id,
        payload_json=json.dumps(payload or {}, ensure_ascii=False, default=str),
    )
    session.add(record)
    session.flush()
    return record


def read_events(
    session: Session,
    *,
    after_seq: int = 0,
    task_id: str | None = None,
    conversation_id: str | None = None,
    workflow_id: str | None = None,
    limit: int = 200,
) -> list[EventRecord]:
    stmt = select(EventRecord).where(EventRecord.seq > after_seq)
    if task_id:
        stmt = stmt.where(EventRecord.task_id == task_id)
    if conversation_id:
        stmt = stmt.where(EventRecord.conversation_id == conversation_id)
    if workflow_id:
        stmt = stmt.where(EventRecord.payload_json.like(f'%"workflow_id": "{workflow_id}"%'))
    stmt = stmt.order_by(EventRecord.seq.asc()).limit(limit)
    return list(session.execute(stmt).scalars().all())


def event_to_sse(record: EventRecord) -> str:
    data = {
        "event_id": record.event_id,
        "seq": record.seq,
        "type": record.type,
        "task_id": record.task_id,
        "conversation_id": record.conversation_id,
        **json.loads(record.payload_json or "{}"),
    }
    return f"id: {record.seq}\nevent: {record.type}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def stream_events(
    *,
    task_id: str | None = None,
    conversation_id: str | None = None,
    workflow_id: str | None = None,
    after_seq: int = 0,
    poll_seconds: float = 0.4,
    max_seconds: float | None = 30.0,
    stop_when: Callable[[], bool] | None = None,
) -> Iterator[str]:
    """Yield SSE frames by polling the durable log. Ends after ``max_seconds``."""
    started = time.monotonic()
    cursor = after_seq
    idle_loops = 0
    while True:
        with transaction() as session:
            records = read_events(
                session,
                after_seq=cursor,
                task_id=task_id,
                conversation_id=conversation_id,
                workflow_id=workflow_id,
                limit=100,
            )
            frames = [event_to_sse(r) for r in records]
            terminal_seen = any(
                r.type
                in {
                    EventType.TASK_FAILED,
                    EventType.TASK_CANCELLED,
                    EventType.TASK_PLANNED,
                    EventType.TASK_PARTIAL,
                    EventType.INGESTION_COMPLETED,
                    EventType.WORKFLOW_COMPLETED,
                    EventType.WORKFLOW_PARTIAL,
                    EventType.WORKFLOW_FAILED,
                    EventType.WORKFLOW_BLOCKED,
                    EventType.WORKFLOW_CANCELLED,
                }
                for r in records
            )
            if records:
                cursor = records[-1].seq

        if not frames:
            yield ": keep-alive\n\n"
        else:
            idle_loops = 0
            yield from frames

        if terminal_seen and (stop_when is None or stop_when()):
            yield "event: stream.end\ndata: {}\n\n"
            return

        if max_seconds is not None and time.monotonic() - started > max_seconds:
            yield "event: stream.end\ndata: {}\n\n"
            return

        idle_loops += 1
        time.sleep(poll_seconds)
