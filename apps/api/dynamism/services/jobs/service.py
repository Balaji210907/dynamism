"""SQLite-backed job queue.

No broker (ADR-008). A worker claims a job with a conditional UPDATE, so two workers
cannot run the same job. Leases expire, so a crashed worker does not strand a job.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ...db.models import Job
from ...ids import new_id

TERMINAL_STATES = {"SUCCEEDED", "FAILED", "CANCELLED"}


class JobCancelled(Exception):
    pass


def enqueue(
    session: Session,
    job_type: str,
    *,
    task_id: str | None = None,
    source_id: str | None = None,
    payload: dict[str, object] | None = None,
    priority: int = 100,
    max_attempts: int = 2,
    delay_seconds: int = 0,
) -> Job:
    job = Job(
        id=new_id("job"),
        type=job_type,
        status="QUEUED",
        task_id=task_id,
        source_id=source_id,
        priority=priority,
        payload_json=json.dumps(payload or {}, ensure_ascii=False),
        max_attempts=max_attempts,
        available_at=datetime.now(UTC) + timedelta(seconds=delay_seconds),
    )
    session.add(job)
    session.flush()
    return job


def claim_next(session: Session, worker_id: str, *, lease_seconds: int = 120) -> Job | None:
    now = datetime.now(UTC)
    candidates = session.execute(
        select(Job.id)
        .where(Job.status == "QUEUED", Job.available_at <= now)
        .order_by(Job.priority.asc(), Job.created_at.asc())
        .limit(5)
    ).scalars()
    for job_id in candidates:
        result = session.execute(
            update(Job)
            .where(Job.id == job_id, Job.status == "QUEUED")
            .values(
                status="RUNNING",
                worker_id=worker_id,
                started_at=now,
                lease_expires_at=now + timedelta(seconds=lease_seconds),
                attempts=Job.attempts + 1,
            )
        )
        if result.rowcount == 1:
            session.commit()
            return session.get(Job, job_id)
    session.rollback()
    return None


def recover_expired_leases(session: Session) -> int:
    now = datetime.now(UTC)
    rows = (
        session.execute(select(Job).where(Job.status == "RUNNING", Job.lease_expires_at < now))
        .scalars()
        .all()
    )
    for job in rows:
        if job.attempts >= job.max_attempts:
            job.status = "FAILED"
            job.error_code = "LEASE_EXPIRED"
            job.error_detail = "The worker lease expired and no attempts remain."
            job.finished_at = now
        else:
            job.status = "QUEUED"
            job.available_at = now
        job.lease_expires_at = None
        job.worker_id = None
    session.flush()
    return len(rows)


def succeed(session: Session, job: Job, result: dict[str, object] | None = None) -> None:
    job.status = "SUCCEEDED"
    job.progress = 100
    job.result_json = json.dumps(result or {}, ensure_ascii=False)
    job.finished_at = datetime.now(UTC)
    job.lease_expires_at = None


def fail(session: Session, job: Job, *, code: str, detail: str, retryable: bool = True) -> None:
    job.error_code = code
    job.error_detail = detail[:500]
    job.lease_expires_at = None
    if retryable and job.attempts < job.max_attempts:
        job.status = "QUEUED"
        job.available_at = datetime.now(UTC) + timedelta(seconds=5 * job.attempts)
    else:
        job.status = "FAILED"
        job.finished_at = datetime.now(UTC)


def cancel(session: Session, job_id: str) -> bool:
    job = session.get(Job, job_id)
    if job is None or job.status in TERMINAL_STATES:
        return False
    job.status = "CANCELLED"
    job.finished_at = datetime.now(UTC)
    job.lease_expires_at = None
    return True


def cancel_for_source(session: Session, source_id: str) -> int:
    count = 0
    rows = (
        session.execute(
            select(Job).where(Job.source_id == source_id, Job.status.in_(["QUEUED", "RUNNING"]))
        )
        .scalars()
        .all()
    )
    for job in rows:
        job.status = "CANCELLED"
        job.finished_at = datetime.now(UTC)
        job.lease_expires_at = None
        count += 1
    return count


def cancel_for_task(session: Session, task_id: str) -> int:
    count = 0
    rows = (
        session.execute(select(Job).where(Job.task_id == task_id, Job.status.in_(["QUEUED", "RUNNING"])))
        .scalars()
        .all()
    )
    for job in rows:
        job.status = "CANCELLED"
        job.finished_at = datetime.now(UTC)
        job.lease_expires_at = None
        count += 1
    return count
