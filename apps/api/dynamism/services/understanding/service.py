"""Phase 04 orchestration: dispatch adapters, persist observations, link modalities."""

from __future__ import annotations

import json
from collections import Counter
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ...config import Settings
from ...context import get_settings
from ...db.models import ExtractedContent, ExtractedSegment, IngestionSource, Job, MultimodalObservation, Task
from ...ids import new_id
from ..events.service import EventType, emit
from ..jobs import service as jobs
from . import cross_modal, document, image, media, spreadsheet
from .capabilities import adapter_payload
from .types import AdapterResult, SourceBundle, UnderstandingFailure

UNDERSTANDING_JOB = "source.understand"
SCHEMA_VERSION = 1

DOCUMENTS = {"pdf", "docx", "pptx", "txt", "md", "rtf", "html", "epub"}
TABLES = {"xlsx", "csv", "tsv", "json", "xml", "yaml", "yml"}
IMAGES = {"png", "jpg", "jpeg", "webp", "tiff", "bmp"}
AUDIO = {"wav", "mp3", "m4a", "flac", "aac", "ogg"}
VIDEO = {"mp4", "mov", "mkv", "webm", "avi"}
SUCCESSFUL_INGESTION = {"COMPLETED", "COMPLETED_WITH_WARNINGS"}


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


def load_bundle(session: Session, source: IngestionSource) -> SourceBundle:
    content = session.execute(
        select(ExtractedContent).where(ExtractedContent.source_id == source.id)
    ).scalar_one_or_none()
    segments = (
        session.execute(
            select(ExtractedSegment)
            .where(ExtractedSegment.content_id == content.id)
            .order_by(ExtractedSegment.ordinal)
        ).scalars().all()
        if content
        else []
    )
    return SourceBundle(source=source, content=content, segments=list(segments))


def adapter_id_for_format(fmt: str) -> str:
    if fmt in DOCUMENTS:
        return "document.structure"
    if fmt in TABLES:
        return "spreadsheet.profile"
    if fmt in IMAGES:
        return "image.ocr"
    if fmt in AUDIO:
        return "audio.metadata"
    if fmt in VIDEO:
        return "video.frames"
    return "unknown"


def run_adapter(bundle: SourceBundle, settings: Settings) -> AdapterResult:
    fmt = bundle.fmt
    if fmt in DOCUMENTS:
        return document.analyze(bundle, settings)
    if fmt in TABLES:
        return spreadsheet.analyze(bundle, settings)
    if fmt in IMAGES:
        return image.analyze(bundle, settings)
    if fmt in AUDIO:
        return media.analyze_audio(bundle, settings)
    if fmt in VIDEO:
        return media.analyze_video(bundle, settings)
    raise UnderstandingFailure("NO_ADAPTER", f"No understanding adapter is registered for format {fmt!r}.")


def _persist(session: Session, source: IngestionSource, job: Job | None, result: AdapterResult) -> list[MultimodalObservation]:
    rows = []
    for observation in result.observations:
        if not observation.label:
            observation.label = observation.observation_type
        if observation.evidence_class not in {"extracted", "deterministic", "heuristic", "estimated", "model", "unavailable"}:
            raise UnderstandingFailure("INVALID_OBSERVATION", "Observation evidence class is invalid.")
        row = MultimodalObservation(
            id=new_id("obs"),
            project_id=source.project_id,
            task_id=source.task_id,
            source_id=source.id,
            job_id=job.id if job else None,
            schema_version=SCHEMA_VERSION,
            modality=observation.modality,
            observation_type=observation.observation_type,
            label=observation.label[:300],
            text=observation.text or "",
            structured_json=_json(observation.structured),
            locator_json=_json(observation.locator),
            related_sources_json=_json(observation.related_sources),
            confidence=observation.confidence,
            confidence_basis=observation.confidence_basis,
            uncertainty=observation.uncertainty,
            evidence_class=observation.evidence_class,
            extraction_method=observation.extraction_method[:80],
            adapter_id=observation.adapter_id,
            adapter_version=observation.adapter_version,
            model_id=observation.model_id,
            model_version=observation.model_version,
            validation_status=observation.validation_status,
            warnings_json=_json(observation.warnings),
        )
        rows.append(row)
    return rows


def _ensure_active(session: Session, source: IngestionSource, job: Job | None) -> None:
    """Stop cleanly when the source or its understanding job was cancelled."""
    row = session.execute(
        select(IngestionSource.ingestion_status, IngestionSource.deleted_at).where(
            IngestionSource.id == source.id
        )
    ).one_or_none()
    if row is None or row.deleted_at is not None:
        raise UnderstandingFailure("SOURCE_NOT_FOUND", "The source was deleted during understanding.")
    if row.ingestion_status == "CANCELLED":
        raise UnderstandingFailure("UNDERSTANDING_CANCELLED", "The source was cancelled.")
    task_status = session.execute(select(Task.status).where(Task.id == source.task_id)).scalar_one_or_none()
    if task_status is None or task_status == "CANCELLED":
        raise UnderstandingFailure("UNDERSTANDING_CANCELLED", "The parent task was cancelled.")
    if job is not None:
        job_status = session.execute(select(Job.status).where(Job.id == job.id)).scalar_one_or_none()
        if job_status == "CANCELLED":
            raise UnderstandingFailure("UNDERSTANDING_CANCELLED", "The understanding job was cancelled.")


def rebuild_cross_modal(session: Session, task: Task, *, job: Job | None = None) -> int:
    session.execute(
        select(MultimodalObservation).where(MultimodalObservation.task_id == task.id)
    )
    session.query(MultimodalObservation).filter(
        MultimodalObservation.task_id == task.id,
        MultimodalObservation.modality == "cross_modal",
    ).delete(synchronize_session=False)
    session.flush()
    observations = list(
        session.execute(
            select(MultimodalObservation)
            .where(MultimodalObservation.task_id == task.id)
            .order_by(MultimodalObservation.created_at)
            .limit(5000)
        ).scalars()
    )
    source_names = {
        source.id: source.source_name
        for source in session.execute(
            select(IngestionSource).where(IngestionSource.task_id == task.id)
        ).scalars()
    }
    links = cross_modal.analyze(task.id, task.project_id, observations, source_names)
    for observation in links:
        primary = observation.related_sources[0]
        source = session.get(IngestionSource, primary)
        if source is None:
            continue
        row = MultimodalObservation(
            id=new_id("obs"),
            project_id=task.project_id,
            task_id=task.id,
            source_id=source.id,
            job_id=job.id if job else None,
            schema_version=SCHEMA_VERSION,
            modality=observation.modality,
            observation_type=observation.observation_type,
            label=observation.label[:300],
            text=observation.text,
            structured_json=_json(observation.structured),
            locator_json=_json(observation.locator),
            related_sources_json=_json(observation.related_sources),
            confidence=None,
            confidence_basis="not_applicable",
            uncertainty=observation.uncertainty,
            evidence_class=observation.evidence_class,
            extraction_method=observation.extraction_method,
            adapter_id=observation.adapter_id,
            adapter_version=observation.adapter_version,
            validation_status=observation.validation_status,
            warnings_json="[]",
        )
        session.add(row)
    session.flush()
    return len(links)


def understand_source(session: Session, source: IngestionSource, job: Job | None = None) -> dict[str, Any]:
    if source.ingestion_status not in SUCCESSFUL_INGESTION:
        raise UnderstandingFailure(
            "SOURCE_NOT_READY",
            f"Source ingestion status is {source.ingestion_status}; understanding needs a completed source.",
        )
    _ensure_active(session, source, job)
    bundle = load_bundle(session, source)
    if bundle.content is None:
        raise UnderstandingFailure("NO_EXTRACTED_CONTENT", "This source has no extracted content to understand.")

    if job:
        job.progress = 30
        emit(
            session,
            EventType.MULTIMODAL_MODALITY_DETECTED,
            task_id=source.task_id,
            payload={"source_id": source.id, "job_id": job.id, "modality": adapter_id_for_format(bundle.fmt), "format": bundle.fmt},
        )
        session.flush()

    settings = get_settings()
    result = run_adapter(bundle, settings)
    _ensure_active(session, source, job)

    session.query(MultimodalObservation).filter(
        MultimodalObservation.source_id == source.id,
        MultimodalObservation.modality != "cross_modal",
    ).delete(synchronize_session=False)
    session.flush()
    rows = _persist(session, source, job, result)
    session.add_all(rows)
    session.flush()

    task = session.get(Task, source.task_id)
    links = rebuild_cross_modal(session, task, job=job) if task else 0
    if job:
        job.progress = 95
        emit(
            session,
            EventType.MULTIMODAL_OBSERVATION_CREATED,
            task_id=source.task_id,
            payload={
                "source_id": source.id,
                "job_id": job.id,
                "observations": len(rows),
                "cross_modal_links": links,
                "partial": result.partial,
            },
        )
        emit(
            session,
            EventType.MULTIMODAL_VALIDATION_COMPLETED,
            task_id=source.task_id,
            payload={"source_id": source.id, "job_id": job.id, "validation_status": "unvalidated"},
        )
    session.commit()

    return {
        "source_id": source.id,
        "modality": adapter_id_for_format(bundle.fmt),
        "format": bundle.fmt,
        "observations": len(rows),
        "cross_modal_links": links,
        "partial": result.partial,
        "warnings": result.warnings,
        "method": result.method,
    }


def queue_task_understanding(
    session: Session, task: Task, *, force: bool = False, source_ids: list[str] | None = None
) -> dict[str, Any]:
    sources = list(
        session.execute(
            select(IngestionSource)
            .where(
                IngestionSource.task_id == task.id,
                IngestionSource.deleted_at.is_(None),
                (IngestionSource.text_role.is_(None)) | (IngestionSource.text_role != "instruction"),
            )
            .order_by(IngestionSource.created_at)
        ).scalars()
    )
    if source_ids:
        wanted = set(source_ids)
        sources = [source for source in sources if source.id in wanted]
    queued = 0
    skipped = 0
    not_ready = 0
    already_has_results = 0
    for source in sources:
        if source.ingestion_status not in SUCCESSFUL_INGESTION:
            not_ready += 1
            continue
        active = session.execute(
            select(Job).where(Job.source_id == source.id, Job.status.in_(["QUEUED", "RUNNING"]), Job.type == UNDERSTANDING_JOB)
        ).scalar_one_or_none()
        if active:
            skipped += 1
            continue
        if not force:
            existing = session.execute(
                select(func.count()).select_from(MultimodalObservation).where(MultimodalObservation.source_id == source.id)
            ).scalar_one()
            if existing:
                already_has_results += 1
                continue
        job = jobs.enqueue(
            session,
            UNDERSTANDING_JOB,
            task_id=task.id,
            source_id=source.id,
            payload={"source_id": source.id, "force": force},
            priority=80,
            max_attempts=2,
        )
        emit(
            session,
            EventType.MULTIMODAL_JOB_CREATED,
            task_id=task.id,
            payload={"job_id": job.id, "source_id": source.id, "force": force},
        )
        queued += 1
    session.commit()
    return {
        "queued": queued,
        "skipped_active": skipped,
        "skipped_existing": already_has_results,
        "not_ready": not_ready,
        "sources": len(sources),
    }


def cancel_understanding(session: Session, source_id: str) -> int:
    """Cancel queued or running understanding jobs for one source."""
    rows = list(
        session.execute(
            select(Job).where(
                Job.source_id == source_id,
                Job.type == UNDERSTANDING_JOB,
                Job.status.in_(["QUEUED", "RUNNING"]),
            )
        ).scalars()
    )
    for job in rows:
        job.status = "CANCELLED"
        job.finished_at = datetime.now(UTC)
        job.lease_expires_at = None
        emit(
            session,
            EventType.MULTIMODAL_CANCELLED,
            task_id=job.task_id,
            payload={"job_id": job.id, "source_id": source_id, "reason": "user_cancelled"},
        )
    session.flush()
    return len(rows)


def latest_understanding_job(session: Session, source_id: str) -> Job | None:
    return session.execute(
        select(Job)
        .where(Job.source_id == source_id, Job.type == UNDERSTANDING_JOB)
        .order_by(Job.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()


def source_observations(session: Session, source_id: str, limit: int = 500) -> list[MultimodalObservation]:
    return list(
        session.execute(
            select(MultimodalObservation)
            .where(MultimodalObservation.source_id == source_id)
            .order_by(MultimodalObservation.created_at, MultimodalObservation.observation_type)
            .limit(limit)
        ).scalars()
    )


def task_observations(
    session: Session,
    task_id: str,
    *,
    observation_type: str | None = None,
    modality: str | None = None,
    source_id: str | None = None,
    limit: int = 500,
) -> list[MultimodalObservation]:
    query = select(MultimodalObservation).where(MultimodalObservation.task_id == task_id)
    if observation_type:
        query = query.where(MultimodalObservation.observation_type == observation_type)
    if modality:
        query = query.where(MultimodalObservation.modality == modality)
    if source_id:
        query = query.where(MultimodalObservation.source_id == source_id)
    return list(
        session.execute(
            query.order_by(MultimodalObservation.created_at, MultimodalObservation.observation_type).limit(limit)
        ).scalars()
    )


def understanding_summary(session: Session, task: Task) -> dict[str, Any]:
    observations = list(
        session.execute(
            select(MultimodalObservation).where(MultimodalObservation.task_id == task.id).limit(5000)
        ).scalars()
    )
    sources = list(
        session.execute(
            select(IngestionSource).where(IngestionSource.task_id == task.id, IngestionSource.deleted_at.is_(None))
        ).scalars()
    )
    source_ids = {obs.source_id for obs in observations}
    jobs_rows = list(
        session.execute(
            select(Job).where(Job.task_id == task.id, Job.type == UNDERSTANDING_JOB).order_by(Job.created_at)
        ).scalars()
    )
    latest = jobs_rows[-1] if jobs_rows else None
    return {
        "task_id": task.id,
        "observation_count": len(observations),
        "sources_total": len(sources),
        "sources_with_observations": len(source_ids),
        "by_modality": dict(Counter(obs.modality for obs in observations)),
        "by_evidence_class": dict(Counter(obs.evidence_class for obs in observations)),
        "by_type": dict(Counter(obs.observation_type for obs in observations)),
        "unavailable_count": sum(1 for obs in observations if obs.evidence_class == "unavailable"),
        "candidate_count": sum(1 for obs in observations if obs.validation_status == "candidate"),
        "jobs": {
            "total": len(jobs_rows),
            "queued": sum(1 for job in jobs_rows if job.status == "QUEUED"),
            "running": sum(1 for job in jobs_rows if job.status == "RUNNING"),
            "succeeded": sum(1 for job in jobs_rows if job.status == "SUCCEEDED"),
            "failed": sum(1 for job in jobs_rows if job.status == "FAILED"),
            "latest": {
                "id": latest.id,
                "status": latest.status,
                "progress": latest.progress,
                "error_code": latest.error_code,
                "error_detail": latest.error_detail,
            }
            if latest
            else None,
        },
        "adapters": adapter_payload(),
        "note": "Observations are candidates and extracts. Phase 05 owns canonical evidence and verification.",
    }


def observation_counts(session: Session, source_id: str) -> dict[str, Any]:
    rows = session.execute(
        select(MultimodalObservation.observation_type, func.count())
        .where(MultimodalObservation.source_id == source_id)
        .group_by(MultimodalObservation.observation_type)
    ).all()
    return {"total": sum(count for _type, count in rows), "by_type": {kind: count for kind, count in rows}}


def touch_job(job: Job) -> None:
    job.progress = max(job.progress, 10)
    job.heartbeat_at = datetime.now(UTC)
