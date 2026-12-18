"""Job handlers: independent per-source ingestion and the legacy task plan job.

A source job validates, fetches, inspects, extracts and normalises exactly one source.
Its failures are isolated and recorded; no placeholder content is ever written.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from ...context import get_store
from ...db.models import IngestionSource, Job, Task
from ...errors import DynamismError, ErrorCode
from ..events.service import EventType, emit
from ..metrics.service import timed
from ..tasks.service import build_plan

HANDLERS: dict[str, object] = {}


def handler(job_type: str):
    def register(func):
        HANDLERS[job_type] = func
        return func

    return register


class HandlerError(Exception):
    def __init__(self, code: str, detail: str, retryable: bool = False) -> None:
        super().__init__(detail)
        self.code = code
        self.detail = detail
        self.retryable = retryable


@handler("source.ingest")
def handle_source_ingest(session: Session, job: Job) -> dict[str, object]:
    """Process one source. Independent failures never abort sibling sources."""
    from ..ingestion.service import fail_source, ingest_source
    from ..ingestion.types import IngestionFailure

    payload = json.loads(job.payload_json or "{}")
    source_id = job.source_id or payload.get("source_id")
    source = session.get(IngestionSource, source_id) if source_id else None
    if source is None or source.deleted_at is not None:
        raise HandlerError("SOURCE_NOT_FOUND", "The ingestion source no longer exists.", retryable=False)
    try:
        return ingest_source(session, source)
    except DynamismError as exc:
        failure = IngestionFailure(
            exc.code,
            exc.detail,
            retryable=exc.status in {408, 425, 429, 500, 502, 503, 504},
            security=exc.status in {403, 415},
        )
        retry_scheduled = bool(failure.retryable and job.attempts < job.max_attempts)
        fail_source(session, source, failure, retry_scheduled=retry_scheduled)
        session.commit()
        raise HandlerError(failure.code.value, failure.detail, retryable=failure.retryable) from exc
    except IngestionFailure as exc:
        retry_scheduled = bool(exc.retryable and job.attempts < job.max_attempts)
        fail_source(session, source, exc, retry_scheduled=retry_scheduled)
        session.commit()
        raise HandlerError(exc.code.value, exc.detail, retryable=exc.retryable) from exc
    except Exception as exc:  # noqa: BLE001 - a source failure must stay inside this source
        failure = IngestionFailure(
            ErrorCode.FILE_PARSE_FAILED,
            f"Unexpected {type(exc).__name__} while processing this source.",
            retryable=False,
        )
        fail_source(session, source, failure, retry_scheduled=False)
        session.commit()
        raise HandlerError(failure.code.value, failure.detail, retryable=False) from exc


@handler("source.understand")
def handle_source_understand(session: Session, job: Job) -> dict[str, object]:
    """Run Phase 04 understanding for one source. Old results stay if this fails."""
    from ..understanding.service import understand_source
    from ..understanding.types import UnderstandingFailure

    source = session.get(IngestionSource, job.source_id) if job.source_id else None
    if source is None or source.deleted_at is not None:
        raise HandlerError("SOURCE_NOT_FOUND", "The ingestion source no longer exists.", retryable=False)
    emit(
        session,
        EventType.MULTIMODAL_JOB_STARTED,
        task_id=source.task_id,
        payload={"job_id": job.id, "source_id": source.id, "format": source.detected_format},
    )
    session.flush()
    try:
        result = understand_source(session, source, job=job)
    except UnderstandingFailure as exc:
        if exc.code == "UNDERSTANDING_CANCELLED":
            emit(
                session,
                EventType.MULTIMODAL_CANCELLED,
                task_id=source.task_id,
                payload={"job_id": job.id, "source_id": source.id, "reason": exc.code},
            )
            job.status = "CANCELLED"
            job.finished_at = datetime.now(UTC)
            job.lease_expires_at = None
            session.commit()
            return {"source_id": source.id, "cancelled": True}
        emit(
            session,
            EventType.MULTIMODAL_FAILED,
            task_id=source.task_id,
            payload={"job_id": job.id, "source_id": source.id, "code": exc.code, "detail": exc.detail},
        )
        session.commit()
        raise HandlerError(exc.code, exc.detail, retryable=False) from exc
    except Exception as exc:  # noqa: BLE001 - keep one source failure isolated
        emit(
            session,
            EventType.MULTIMODAL_FAILED,
            task_id=source.task_id,
            payload={"job_id": job.id, "source_id": source.id, "code": "UNDERSTANDING_FAILED"},
        )
        session.commit()
        raise HandlerError(
            "UNDERSTANDING_FAILED",
            f"Unexpected {type(exc).__name__} while understanding this source.",
            retryable=False,
        ) from exc
    emit(
        session,
        EventType.MULTIMODAL_PARTIALLY_COMPLETED if result.get("partial") else EventType.MULTIMODAL_COMPLETED,
        task_id=source.task_id,
        payload={
            "job_id": job.id,
            "source_id": source.id,
            "observations": result.get("observations", 0),
            "cross_modal_links": result.get("cross_modal_links", 0),
        },
    )
    session.commit()
    return result


@handler("task.prepare")
def handle_task_prepare(session: Session, job: Job) -> dict[str, object]:
    task = session.get(Task, job.task_id) if job.task_id else None
    if task is None:
        raise HandlerError("TASK_NOT_FOUND", "The task no longer exists.", retryable=False)
    if task.status == "CANCELLED":
        raise HandlerError("TASK_CANCELLED", "The task was cancelled before it started.", retryable=False)

    task.status = "RUNNING"
    task.started_at = datetime.now(UTC)
    emit(session, EventType.TASK_STARTED, task_id=task.id, payload={"job_id": job.id, "status": task.status})
    session.flush()

    store = get_store()

    with timed("job.task_prepare.validate_inputs", task_id=task.id, job_id=job.id) as stage:
        inputs = task.inputs
        if not inputs:
            raise HandlerError("NO_INPUTS", "The task has no inputs.", retryable=False)
        kinds = {item.kind for item in inputs}
        for item in inputs:
            if item.kind == "file" and (not item.sha256 or not store.has_blob(item.sha256)):
                raise HandlerError(
                    "FILE_MISSING", "A file input refers to a stored blob that is not present.", retryable=False
                )
        stage["input_count"] = len(inputs)
        stage["kinds"] = ",".join(sorted(kinds))

    progress = 35
    job.progress = progress
    emit(
        session,
        EventType.TASK_PROGRESS,
        task_id=task.id,
        payload={"job_id": job.id, "progress": progress, "stage": "validate_inputs"},
    )
    session.flush()

    with timed("job.task_prepare.storage_check", task_id=task.id, job_id=job.id) as stage:
        usage = store.usage_bytes()
        stage["workspace_bytes"] = usage

    progress = 70
    job.progress = progress
    emit(
        session,
        EventType.TASK_PROGRESS,
        task_id=task.id,
        payload={"job_id": job.id, "progress": progress, "stage": "storage_check"},
    )
    session.flush()

    with timed("job.task_prepare.plan", task_id=task.id, job_id=job.id) as stage:
        plan = build_plan(task)
        task.plan_json = json.dumps(plan)
        stage["stage_count"] = len(plan)

    task.status = "PLANNED"
    task.completed_at = datetime.now(UTC)
    job.progress = 100
    emit(session, EventType.TASK_PROGRESS, task_id=task.id, payload={"job_id": job.id, "progress": 100, "stage": "plan"})
    emit(
        session,
        EventType.TASK_PLANNED,
        task_id=task.id,
        payload={
            "status": task.status,
            "plan": plan,
            "note": "Preparation only. Content ingestion and generation start in Phase 03.",
        },
    )
    return {"task_status": task.status, "plan_stages": len(plan)}
