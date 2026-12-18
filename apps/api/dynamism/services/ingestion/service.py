"""Source lifecycle, per-source ingestion and task-level finalisation."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ...config import Settings
from ...context import get_settings, get_store
from ...db.models import ExtractedContent, ExtractedSegment, IngestionSource, Job, Task, TaskInput
from ...errors import DynamismError, ErrorCode
from ...ids import new_id
from ..events.service import EventType, emit
from ..jobs import service as jobs
from ..security import audit
from ..security.untrusted import scan_instruction_signals as _scan_instruction_signals
from .archive import cleanup_expansion, expand_archive
from .extract import extract_file, limits_from_settings
from .extract_text import decode_bytes, extract_html
from .fetch import safe_fetch
from .registry import BY_EXTENSION, Detection, detect_format
from .types import ExtractionResult, IngestionFailure, Segment

PENDING = "PENDING"
VALIDATING = "VALIDATING"
SECURITY_CHECKING = "SECURITY_CHECKING"
QUEUED = "QUEUED"
EXTRACTING = "EXTRACTING"
NORMALIZING = "NORMALIZING"
COMPLETED = "COMPLETED"
COMPLETED_WITH_WARNINGS = "COMPLETED_WITH_WARNINGS"
FAILED = "FAILED"
CANCELLED = "CANCELLED"
SKIPPED = "SKIPPED"

ACTIVE_STATUSES = {PENDING, VALIDATING, SECURITY_CHECKING, QUEUED, EXTRACTING, NORMALIZING}
SUCCESS_STATUSES = {COMPLETED, COMPLETED_WITH_WARNINGS}
TERMINAL_STATUSES = SUCCESS_STATUSES | {FAILED, CANCELLED, SKIPPED}

_MIME_SUFFIX = {
    "text/html": ".html",
    "application/xhtml+xml": ".html",
    "text/plain": ".txt",
    "text/markdown": ".md",
    "text/csv": ".csv",
    "text/tab-separated-values": ".tsv",
    "application/json": ".json",
    "application/xml": ".xml",
    "text/xml": ".xml",
    "application/yaml": ".yaml",
    "text/yaml": ".yaml",
    "application/pdf": ".pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": ".xlsx",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation": ".pptx",
}

def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


def _metadata(source: IngestionSource) -> dict[str, object]:
    try:
        value = json.loads(source.metadata_json or "{}")
        return value if isinstance(value, dict) else {}
    except ValueError:
        return {}


def get_source(session: Session, source_id: str) -> IngestionSource:
    source = session.get(IngestionSource, source_id)
    if source is None or source.deleted_at is not None:
        raise DynamismError(ErrorCode.NOT_FOUND, 404, "Source not found", "No such ingestion source.")
    return source


def list_sources(session: Session, task_id: str) -> list[IngestionSource]:
    return list(
        session.execute(
            select(IngestionSource)
            .where(IngestionSource.task_id == task_id, IngestionSource.deleted_at.is_(None))
            .order_by(IngestionSource.created_at.asc())
        )
        .scalars()
        .all()
    )


def latest_job_for_source(session: Session, source_id: str) -> Job | None:
    return session.execute(
        select(Job)
        .where(Job.source_id == source_id)
        .order_by(Job.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()


def _source_name_for_input(item: TaskInput) -> tuple[str, str | None]:
    if item.kind == "file":
        return item.filename or item.label or "Uploaded file", None
    if item.kind == "url":
        return (item.url or "URL")[:300], None
    return ("Instruction" if item.text_role == "instruction" else "Pasted text"), item.text_role


def sync_sources(session: Session, task: Task) -> list[IngestionSource]:
    """Create one canonical source row for each task input, exactly once."""
    created: list[IngestionSource] = []
    existing = {
        source.task_input_id: source
        for source in session.execute(
            select(IngestionSource).where(IngestionSource.task_id == task.id)
        )
        .scalars()
        .all()
        if source.task_input_id
    }
    seen_files: dict[str, str] = {}
    for item in task.inputs:
        if item.id in existing:
            source = existing[item.id]
            if item.kind == "file" and item.sha256:
                seen_files.setdefault(item.sha256, source.id)
            continue
        source_name, text_role = _source_name_for_input(item)
        metadata: dict[str, object] = {}
        if item.kind == "text" or item.kind == "prompt":
            text = item.text_content or ""
            content_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
            size = len(text.encode("utf-8"))
        elif item.kind == "url":
            content_hash = None
            size = 0
        else:
            content_hash = item.sha256
            size = item.size_bytes
            if item.sha256 and item.sha256 in seen_files:
                metadata["duplicate_of"] = seen_files[item.sha256]
                metadata["warning"] = "This file is byte-identical to another source in this task."
        storage_reference = None
        if item.kind == "file" and content_hash:
            storage_reference = f"sha256/{content_hash[:2]}/{content_hash[2:4]}/{content_hash}"
        source = IngestionSource(
            id=new_id("src"),
            project_id=task.project_id,
            task_id=task.id,
            task_input_id=item.id,
            source_type="text" if item.kind == "prompt" else item.kind,
            source_name=source_name,
            text_role=text_role,
            original_filename=item.filename,
            normalized_filename=item.filename,
            submitted_url=item.url if item.kind == "url" else None,
            media_type=item.mime_type,
            detected_format=suffix_format(item.filename) if item.kind == "file" else None,
            content_hash=content_hash,
            file_size=size,
            storage_reference=storage_reference,
            ingestion_status=PENDING,
            extraction_status=PENDING,
            security_status=PENDING,
            metadata_json=_json(metadata),
        )
        session.add(source)
        session.flush()
        if item.kind == "file" and item.sha256:
            seen_files[item.sha256] = source.id
        emit(
            session,
            EventType.SOURCE_REGISTERED,
            task_id=task.id,
            payload={
                "source_id": source.id,
                "source_type": source.source_type,
                "name": source.source_name,
                "status": source.ingestion_status,
                "duplicate_of": metadata.get("duplicate_of"),
            },
        )
        created.append(source)
    session.flush()
    return created


def suffix_format(filename: str | None) -> str | None:
    if not filename:
        return None
    from pathlib import Path as _Path

    spec = BY_EXTENSION.get(_Path(filename).suffix.lower())
    return spec.id if spec else None


def queue_source(session: Session, source: IngestionSource, *, priority: int = 60) -> Job:
    source.ingestion_status = QUEUED
    job = jobs.enqueue(
        session,
        "source.ingest",
        task_id=source.task_id,
        source_id=source.id,
        payload={"source_id": source.id},
        priority=priority,
        max_attempts=2,
    )
    emit(
        session,
        EventType.SOURCE_QUEUED,
        task_id=source.task_id,
        payload={"source_id": source.id, "job_id": job.id, "status": QUEUED},
    )
    session.flush()
    return job


def start_ingestion(session: Session, task: Task) -> dict[str, object]:
    settings = get_settings()
    if task.status in {"RUNNING"}:
        raise DynamismError(ErrorCode.CONFLICT, 409, "Already ingesting", "This task is already running.")
    sources = sync_sources(session, task)
    all_sources = list_sources(session, task.id)
    if not all_sources:
        raise DynamismError(ErrorCode.VALIDATION_FAILED, 422, "No sources", "The task has no sources to ingest.")
    file_sources = [source for source in all_sources if source.source_type == "file" and source.task_input_id]
    if len(file_sources) > settings.max_files_per_task:
        raise DynamismError(
            ErrorCode.VALIDATION_FAILED,
            422,
            "Too many files",
            f"A task accepts at most {settings.max_files_per_task} files.",
        )
    total = sum(source.file_size or 0 for source in file_sources)
    if total > settings.task_total_bytes:
        raise DynamismError(
            ErrorCode.FILE_TOO_LARGE,
            413,
            "Task too large",
            f"Task sources total {total} bytes; the limit is {settings.task_total_mb} MB.",
        )
    task.status = "QUEUED"
    task.completed_at = None
    queued = 0
    for source in all_sources:
        if source.ingestion_status in {
            QUEUED,
            VALIDATING,
            SECURITY_CHECKING,
            EXTRACTING,
            NORMALIZING,
        } or source.ingestion_status in SUCCESS_STATUSES:
            continue
        if source.ingestion_status in {FAILED, CANCELLED}:
            source.extraction_status = PENDING
            source.security_status = PENDING
            source.error_code = None
            source.error_detail = None
        queue_source(session, source)
        queued += 1
    if queued == 0:
        finalize_task(session, task.id)
    emit(session, EventType.TASK_STARTED, task_id=task.id, payload={"sources": len(all_sources)})
    emit(session, EventType.TASK_QUEUED, task_id=task.id, payload={"sources": queued, "created": len(sources)})
    audit.record(
        session,
        action="ingestion.started",
        resource_type="task",
        resource_id=task.id,
        payload={"sources": len(all_sources), "queued": queued},
    )
    return {"task_id": task.id, "status": task.status, "queued": queued, "sources": len(all_sources)}


def retry_source(session: Session, source: IngestionSource) -> Job:
    if source.ingestion_status not in {FAILED, CANCELLED, COMPLETED_WITH_WARNINGS}:
        raise DynamismError(
            ErrorCode.CONFLICT,
            409,
            "Source cannot retry",
            f"A source in state {source.ingestion_status} cannot be retried.",
        )
    task = session.get(Task, source.task_id)
    if task is None:
        raise DynamismError(ErrorCode.NOT_FOUND, 404, "Task not found", "The parent task no longer exists.")
    source.ingestion_status = PENDING
    source.extraction_status = PENDING
    source.security_status = PENDING
    source.error_code = None
    source.error_detail = None
    task.status = "QUEUED"
    task.completed_at = None
    job = queue_source(session, source)
    audit.record(
        session,
        action="source.retried",
        resource_type="ingestion_source",
        resource_id=source.id,
        payload={"job_id": job.id},
    )
    return job


def cancel_source(session: Session, source: IngestionSource) -> IngestionSource:
    if source.ingestion_status in TERMINAL_STATUSES:
        # Ingestion already finished, but a queued understanding job may still exist.
        # Cancel that job only; the successful ingestion status must not be rewritten.
        from ..understanding.service import cancel_understanding

        if cancel_understanding(session, source.id):
            audit.record(
                session,
                action="source.understanding.cancelled",
                resource_type="ingestion_source",
                resource_id=source.id,
            )
        return source
    jobs.cancel_for_source(session, source.id)
    source.ingestion_status = CANCELLED
    source.extraction_status = "CANCELLED"
    source.error_code = ErrorCode.INGESTION_CANCELLED.value
    source.error_detail = "The source was cancelled by the user."
    emit(
        session,
        EventType.SOURCE_CANCELLED,
        task_id=source.task_id,
        payload={"source_id": source.id, "status": CANCELLED},
    )
    audit.record(
        session, action="source.cancelled", resource_type="ingestion_source", resource_id=source.id
    )
    finalize_task(session, source.task_id)
    return source


def _is_blob_referenced(session: Session, sha256: str) -> bool:
    source_refs = session.execute(
        select(func.count())
        .select_from(IngestionSource)
        .where(IngestionSource.content_hash == sha256)
    ).scalar_one()
    input_refs = session.execute(
        select(func.count()).select_from(TaskInput).where(TaskInput.sha256 == sha256)
    ).scalar_one()
    return bool(source_refs or input_refs)


def delete_source(session: Session, source: IngestionSource) -> dict[str, object]:
    store = get_store()
    task_id = source.task_id
    ids = [source.id]
    frontier = [source.id]
    while frontier:
        parent_id = frontier.pop()
        for child in session.execute(
            select(IngestionSource).where(IngestionSource.parent_source_id == parent_id)
        ).scalars():
            if child.id not in ids:
                ids.append(child.id)
                frontier.append(child.id)
    removed_blobs = 0
    for source_id in list(ids):
        item = session.get(IngestionSource, source_id)
        if item is None:
            continue
        jobs.cancel_for_source(session, item.id)
        metadata = _metadata(item)
        for artifact_key in ("thumbnail_path", "raw_artifact_path"):
            if store.delete_artifact(str(metadata.get(artifact_key) or "")):
                pass
        content = session.execute(
            select(ExtractedContent).where(ExtractedContent.source_id == item.id)
        ).scalar_one_or_none()
        if content is not None:
            session.delete(content)
            session.flush()
        sha = item.content_hash
        input_id = item.task_input_id
        session.delete(item)
        session.flush()
        if input_id:
            task_input = session.get(TaskInput, input_id)
            if task_input is not None:
                session.delete(task_input)
                session.flush()
        if sha and not _is_blob_referenced(session, sha) and store.delete_blob(sha):
            removed_blobs += 1
    audit.record(
        session,
        action="source.deleted",
        resource_type="task",
        resource_id=task_id,
        payload={"sources": ids, "blobs_removed": removed_blobs},
    )
    finalize_task(session, task_id)
    return {"task_id": task_id, "deleted": ids, "blobs_removed": removed_blobs}


def finalize_task(session: Session, task_id: str) -> str | None:
    task = session.get(Task, task_id)
    if task is None:
        return None
    sources = list_sources(session, task_id)
    if not sources:
        return None
    statuses = [source.ingestion_status for source in sources]
    if any(status in ACTIVE_STATUSES for status in statuses):
        return None
    success = sum(1 for status in statuses if status in SUCCESS_STATUSES)
    failed = sum(1 for status in statuses if status in {FAILED, SKIPPED})
    cancelled = sum(1 for status in statuses if status == CANCELLED)
    if success and not failed and not cancelled:
        next_status = "PLANNED"
    elif success and (failed or cancelled):
        next_status = "PARTIAL"
    elif failed and not success:
        next_status = "FAILED"
    elif cancelled and not success and not failed:
        next_status = "CANCELLED"
    else:
        next_status = "FAILED"
    previous = task.status
    if previous == "CANCELLED":
        next_status = "CANCELLED"
    if previous == next_status and task.completed_at is not None:
        return next_status
    task.status = next_status
    task.completed_at = datetime.now(UTC)
    counts = {
        "total": len(statuses),
        "completed": success,
        "failed": failed,
        "cancelled": cancelled,
        "pending": sum(1 for status in statuses if status in ACTIVE_STATUSES),
    }
    if previous != next_status:
        event_type = {
            "PLANNED": EventType.TASK_PLANNED,
            "PARTIAL": EventType.TASK_PARTIAL,
            "FAILED": EventType.TASK_FAILED,
            "CANCELLED": EventType.TASK_CANCELLED,
        }.get(next_status, EventType.TASK_PROGRESS)
        emit(session, event_type, task_id=task.id, payload={"status": next_status, **counts})
    emit(
        session,
        EventType.INGESTION_COMPLETED,
        task_id=task.id,
        payload={"status": next_status, **counts},
    )
    session.flush()
    return next_status


# ------------------------------------------------------------------ one source run
def _check_alive(session: Session, source: IngestionSource) -> None:
    # Read only the state columns. A full refresh would discard unflushed provenance
    # fields that were set earlier in this transaction.
    row = session.execute(
        select(IngestionSource.deleted_at, IngestionSource.ingestion_status).where(
            IngestionSource.id == source.id
        )
    ).one_or_none()
    if row is None or row.deleted_at is not None:
        raise IngestionFailure(ErrorCode.NOT_FOUND, "The source was deleted.", retryable=False)
    if row.ingestion_status == CANCELLED:
        raise IngestionFailure(ErrorCode.INGESTION_CANCELLED, "The source was cancelled.", retryable=False)
    task_status = session.execute(
        select(Task.status).where(Task.id == source.task_id)
    ).scalar_one_or_none()
    if task_status is None or task_status == "CANCELLED":
        raise IngestionFailure(ErrorCode.INGESTION_CANCELLED, "The parent task was cancelled.", retryable=False)


def _set_status(
    session: Session,
    source: IngestionSource,
    status: str,
    *,
    event: str | None = None,
    progress: int | None = None,
    payload: dict[str, object] | None = None,
) -> None:
    source.ingestion_status = status
    if event:
        body: dict[str, object] = {"source_id": source.id, "status": status, "name": source.source_name}
        if progress is not None:
            body["progress"] = progress
        if payload:
            body.update(payload)
        emit(session, event, task_id=source.task_id, payload=body)
    session.flush()




def _suffix_for_fetch(fetched) -> str:
    """Pick a storage suffix from the bytes first, then the declared type."""
    head = fetched.body.lstrip()[:512].lower()
    if head.startswith(b"<!doctype html") or b"<html" in head[:256]:
        return ".html"
    if head.startswith(b"%pdf"):
        return ".pdf"
    suffix = Path(fetched.filename or "").suffix.lower()
    if suffix in BY_EXTENSION and fetched.content_type not in {"text/plain", "application/octet-stream"}:
        return suffix
    return _MIME_SUFFIX.get(fetched.content_type, suffix or ".html")


def _decode_with_charset(body: bytes, charset: str | None) -> str:
    if charset:
        try:
            return body.decode(charset, errors="replace")
        except LookupError:
            pass
    return decode_bytes(body)


def _content_from_text(text: str, *, role: str, limits) -> ExtractionResult:
    blocks = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
    segments = [
        Segment(text=block[:20000], location_type="paragraph", section_path=None)
        for block in blocks[: limits.max_segments]
    ]
    return ExtractionResult(
        text=text.strip(),
        method="manual-text",
        segments=segments,
        structural={"role": role, "paragraphs": len(segments)},
        metadata={"text_role": role},
        content_type="text/plain",
    )


def _store_extraction(
    session: Session,
    source: IngestionSource,
    result: ExtractionResult,
    *,
    extraction_status: str,
) -> ExtractedContent:
    from ...context import get_store

    store = get_store()
    existing = session.execute(
        select(ExtractedContent).where(ExtractedContent.source_id == source.id)
    ).scalar_one_or_none()
    if existing is not None:
        session.delete(existing)
        session.flush()
    metadata = _metadata(source)
    artifact_refs: dict[str, str] = {}
    for artifact in result.artifacts:
        digest, relative = store.store_artifact(artifact.data, suffix=artifact.suffix)
        if artifact.kind == "thumbnail":
            metadata["thumbnail_path"] = relative
            metadata["thumbnail_sha256"] = digest
        else:
            metadata[f"{artifact.kind}_path"] = relative
        artifact_refs[artifact.kind] = relative
    if artifact_refs:
        session.flush()
    text_hash = hashlib.sha256(result.text.encode("utf-8")).hexdigest()
    content = ExtractedContent(
        id=new_id("exc"),
        source_id=source.id,
        content_type=result.content_type,
        text_content=result.text,
        structural_json=_json(result.structural),
        extraction_method=result.method,
        extraction_version=result.extraction_version,
        content_hash=text_hash,
        char_count=len(result.text),
        word_count=len(result.text.split()),
        warnings_json=_json(result.warnings),
    )
    session.add(content)
    session.flush()
    for ordinal, segment in enumerate(result.segments):
        session.add(
            ExtractedSegment(
                id=new_id("seg"),
                content_id=content.id,
                ordinal=ordinal,
                location_type=segment.location_type,
                page_number=segment.page_number,
                slide_number=segment.slide_number,
                sheet_name=segment.sheet_name,
                row_number=segment.row_number,
                cell_reference=segment.cell_reference,
                section_path=segment.section_path,
                timestamp_start_ms=segment.timestamp_start_ms,
                timestamp_end_ms=segment.timestamp_end_ms,
                text=segment.text,
                meta_json=_json(segment.meta),
            )
        )
    source.extraction_status = extraction_status
    source.metadata_json = _json(metadata)
    session.flush()
    return content


def _apply_text_metadata(source: IngestionSource, result: ExtractionResult) -> None:
    metadata = _metadata(source)
    if result.metadata:
        for key, value in result.metadata.items():
            if key not in {"links"}:
                metadata[key] = value
        if "links" in result.metadata:
            metadata["links"] = result.metadata["links"]
    signals = _scan_instruction_signals(result.text) if source.text_role != "instruction" else []
    if signals:
        metadata["prompt_injection_signals"] = signals
        result.warnings.append(
            "Instruction-like text was found in this source. It is treated as data and never as an instruction."
        )
    source.metadata_json = _json(metadata)


def _create_archive_children(
    session: Session,
    source: IngestionSource,
    settings: Settings,
    limits,
) -> ExtractionResult:
    from ...context import get_store

    store = get_store()
    blob = store.blob_path(source.content_hash or "")
    depth = int(_metadata(source).get("archive_depth", 0) or 0)
    workdir = settings.staging_dir / "archives" / source.id
    workdir.mkdir(parents=True, exist_ok=True)
    expansion = expand_archive(blob, settings=settings, limits=limits, workdir=workdir, depth=depth)
    segments: list[Segment] = []
    lines = [f"Archive: {source.source_name}", f"Entries ingested: {len(expansion.files)}"]
    try:
        for index, entry in enumerate(expansion.files):
            limits.check_time()
            with entry.temp_path.open("rb") as handle:
                stored = store.store_upload(handle, filename=entry.entry_name, declared_mime=entry.mime_type)
            child = IngestionSource(
                id=new_id("src"),
                project_id=source.project_id,
                task_id=source.task_id,
                task_input_id=None,
                parent_source_id=source.id,
                source_type="file",
                source_name=entry.entry_name[:300],
                original_filename=entry.entry_name[:255],
                normalized_filename=stored.safe_filename,
                media_type=stored.mime_type,
                detected_format=stored.format_id,
                content_hash=stored.sha256,
                file_size=stored.size_bytes,
                storage_reference=stored.relative_path,
                ingestion_status=PENDING,
                extraction_status=PENDING,
                security_status=PENDING,
                metadata_json=_json(
                    {
                        "archive_entry": entry.entry_name,
                        "archive_depth": depth + 1,
                        "archive_parent": source.id,
                    }
                ),
            )
            session.add(child)
            session.flush()
            emit(
                session,
                EventType.SOURCE_REGISTERED,
                task_id=source.task_id,
                payload={
                    "source_id": child.id,
                    "source_type": "file",
                    "name": child.source_name,
                    "status": PENDING,
                    "parent_source_id": source.id,
                },
            )
            queue_source(session, child, priority=55)
            segments.append(
                Segment(
                    text=f"{entry.entry_name} ({stored.format_label}, {stored.size_bytes} bytes)",
                    location_type="archive_entry",
                    section_path=entry.entry_name[:500],
                    meta={"index": index, "format": stored.format_id},
                )
            )
            lines.append(f"- {entry.entry_name}: stored as {stored.format_id}")
        for skipped in expansion.skipped:
            segments.append(
                Segment(
                    text=f"Skipped: {skipped['name']} - {skipped['reason']}",
                    location_type="archive_entry",
                    section_path=skipped["name"][:500],
                    meta={"skipped": True},
                )
            )
    finally:
        cleanup_expansion(expansion)
        shutil.rmtree(workdir, ignore_errors=True)
    warnings = list(expansion.warnings)
    if not expansion.files:
        warnings.append("The archive contained no supported files to ingest.")
    if expansion.skipped:
        warnings.append(f"{len(expansion.skipped)} archive entries were skipped. See the archive source summary.")
    return ExtractionResult(
        text="\n".join(lines),
        method="zipfile",
        segments=segments,
        structural={
            "entries": len(expansion.files),
            "skipped": expansion.skipped,
            "uncompressed_bytes": expansion.total_bytes,
        },
        warnings=warnings,
        metadata={"archive_depth": depth},
        content_type="application/x-archive-manifest",
    )


def ingest_source(session: Session, source: IngestionSource) -> dict[str, object]:
    settings = get_settings()
    limits = limits_from_settings(settings)
    store = get_store()
    _check_alive(session, source)

    _set_status(session, source, VALIDATING, event=EventType.SOURCE_VALIDATING, progress=10)
    session.commit()

    # ---- validation and security inspection
    if source.source_type == "file":
        if not source.content_hash:
            raise IngestionFailure(ErrorCode.INVALID_FILE_SIGNATURE, "The source has no content hash.")
        if not store.has_blob(source.content_hash):
            raise IngestionFailure(
                ErrorCode.STORAGE_UNAVAILABLE,
                "The original file is missing from local storage.",
                retryable=False,
            )
        presentation_name = source.original_filename or source.source_name or "file"
        detection: Detection = detect_format(
            store.blob_path(source.content_hash),
            filename=presentation_name,
            declared_mime=source.media_type,
        )
        source.detected_format = detection.format.id
        source.media_type = detection.mime_type
        source.file_size = store.blob_path(source.content_hash).stat().st_size
    elif source.source_type == "url":
        if not source.submitted_url:
            raise IngestionFailure(ErrorCode.URL_INVALID, "The URL source has no address.")
    elif source.source_type == "text":
        if source.file_size > settings.max_text_chars * 4:
            raise IngestionFailure(
                ErrorCode.FILE_TOO_LARGE,
                f"Manual text exceeds the {settings.max_text_chars} character limit.",
            )
    else:
        raise IngestionFailure(ErrorCode.UNSUPPORTED_FILE_TYPE, f"Unknown source type {source.source_type!r}.")

    _check_alive(session, source)
    _set_status(
        session,
        source,
        SECURITY_CHECKING,
        event=EventType.SOURCE_SECURITY_CHECKING,
        progress=20,
    )
    session.commit()

    # ---- retrieval / extraction
    _check_alive(session, source)
    _set_status(session, source, EXTRACTING, event=EventType.SOURCE_EXTRACTING, progress=35)
    session.commit()

    result: ExtractionResult
    temporary: Path | None = None
    try:
        if source.source_type == "text":
            item = session.get(TaskInput, source.task_input_id) if source.task_input_id else None
            text = item.text_content if item else ""
            if not (text or "").strip():
                raise IngestionFailure(ErrorCode.VALIDATION_FAILED, "The text source is empty.")
            result = _content_from_text(text or "", role=source.text_role or "source", limits=limits)
            source.security_status = "PASSED"
        elif source.source_type == "url":
            if not source.submitted_url:
                raise IngestionFailure(ErrorCode.URL_INVALID, "The URL source has no address.")
            fetched = safe_fetch(source.submitted_url, settings)
            filename = f"url{source.id[-8:]}{_suffix_for_fetch(fetched)}"
            stored = store.store_bytes(fetched.body, filename=filename, declared_mime=fetched.content_type)
            source.content_hash = stored.sha256
            source.file_size = stored.size_bytes
            source.storage_reference = stored.relative_path
            source.media_type = fetched.content_type
            source.detected_format = stored.format_id
            source.http_status = fetched.status
            source.resolved_url = fetched.final_url
            source.retrieved_at = fetched.retrieved_at
            source.redirect_chain_json = _json(fetched.redirects)
            source.security_status = "PASSED"
            source.metadata_json = _json(
                {
                    **_metadata(source),
                    "submitted_url": fetched.submitted_url,
                    "retrieved_url": fetched.final_url,
                    "retrieved_at": fetched.retrieved_at.isoformat(),
                    "http_status": fetched.status,
                    "content_type": fetched.content_type,
                    "content_length": fetched.content_length,
                    "redirects": fetched.redirects,
                }
            )
            if stored.format_id == "html":
                result = extract_html(
                    _decode_with_charset(fetched.body, fetched.charset),
                    limits=limits,
                    base_url=fetched.final_url,
                    title_fallback=filename,
                )
            elif stored.format_id == "zip":
                raise IngestionFailure(
                    ErrorCode.UNSUPPORTED_URL_CONTENT,
                    "ZIP archives from URLs are not supported in Phase 03.",
                )
            else:
                result = extract_file(
                    store.blob_path(stored.sha256),
                    format_id=stored.format_id,
                    filename=stored.safe_filename,
                    limits=limits,
                )
            canonical = result.metadata.get("canonical_url") if result.metadata else None
            source.canonical_url = str(canonical)[:2048] if canonical else fetched.final_url
        else:
            if not source.content_hash:
                raise IngestionFailure(ErrorCode.INVALID_FILE_SIGNATURE, "The source has no content hash.")
            blob = store.blob_path(source.content_hash)
            if source.detected_format == "zip":
                result = _create_archive_children(session, source, settings, limits)
            else:
                result = extract_file(
                    blob,
                    format_id=source.detected_format or "",
                    filename=source.original_filename or source.source_name or "file",
                    limits=limits,
                )
            source.security_status = "PASSED"
            if source.detected_format == "zip":
                source.metadata_json = _json(
                    {**_metadata(source), "archive_children": result.structural.get("entries", 0)}
                )
        _check_alive(session, source)
        _set_status(session, source, NORMALIZING, event=EventType.SOURCE_NORMALIZING, progress=80)
        _apply_text_metadata(source, result)
        extraction_status = "PARTIAL" if result.warnings else "SUCCESS"
        _store_extraction(session, source, result, extraction_status=extraction_status)
        finished = COMPLETED_WITH_WARNINGS if result.warnings else COMPLETED
        source.error_code = None
        source.error_detail = None
        _set_status(
            session,
            source,
            finished,
            event=(
                EventType.SOURCE_COMPLETED_WITH_WARNINGS
                if result.warnings
                else EventType.SOURCE_COMPLETED
            ),
            progress=100,
            payload={
                "chars": len(result.text),
                "segments": len(result.segments),
                "warnings": len(result.warnings),
                "format": source.detected_format,
            },
        )
        finalize_task(session, source.task_id)
        audit.record(
            session,
            action="source.ingested",
            resource_type="ingestion_source",
            resource_id=source.id,
            payload={
                "format": source.detected_format,
                "chars": len(result.text),
                "warnings": len(result.warnings),
            },
        )
        return {
            "source_id": source.id,
            "status": finished,
            "chars": len(result.text),
            "segments": len(result.segments),
            "warnings": len(result.warnings),
        }
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def fail_source(
    session: Session,
    source: IngestionSource,
    failure: IngestionFailure,
    *,
    retry_scheduled: bool,
) -> None:
    source.error_code = failure.code.value
    source.error_detail = failure.detail[:1000]
    source.security_status = "REJECTED" if failure.security else source.security_status
    source.extraction_status = "FAILED"
    source.ingestion_status = QUEUED if retry_scheduled else FAILED
    emit(
        session,
        EventType.SOURCE_FAILED,
        task_id=source.task_id,
        payload={
            "source_id": source.id,
            "status": source.ingestion_status,
            "code": failure.code.value,
            "detail": failure.detail[:500],
            "retry_scheduled": retry_scheduled,
        },
    )
    if not retry_scheduled:
        finalize_task(session, source.task_id)
    session.flush()


def ingestion_summary(session: Session, task: Task) -> dict[str, object]:
    sources = list_sources(session, task.id)
    counts = {
        "total": len(sources),
        "completed": sum(1 for s in sources if s.ingestion_status in SUCCESS_STATUSES),
        "failed": sum(1 for s in sources if s.ingestion_status in {FAILED, SKIPPED}),
        "cancelled": sum(1 for s in sources if s.ingestion_status == CANCELLED),
        "pending": sum(1 for s in sources if s.ingestion_status in ACTIVE_STATUSES),
    }
    content_chars = 0
    for source in sources:
        content = session.execute(
            select(ExtractedContent.char_count).where(ExtractedContent.source_id == source.id)
        ).scalar_one_or_none()
        content_chars += int(content or 0)
    formats = sorted({source.detected_format for source in sources if source.detected_format})
    return {
        "task_id": task.id,
        "task_status": task.status,
        "sources": counts,
        "content_chars": content_chars,
        "formats": formats,
        "ready_for_phase_04": bool(sources) and counts["pending"] == 0 and counts["completed"] > 0,
    }
