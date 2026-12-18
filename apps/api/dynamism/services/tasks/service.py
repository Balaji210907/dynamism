"""Projects and tasks: creation, plan preview, lifecycle.

Phase 03 validates inputs, registers one source per input and queues independent
source-ingestion jobs. The plan is deterministic; deliverable generation remains a later
phase and is never fabricated.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from ...db.models import Job, Project, Task, TaskInput
from ...errors import DynamismError, ErrorCode
from ...ids import new_id
from ..events.service import EventType, emit
from ..ingestion import service as ingestion
from ..jobs import service as jobs
from ..security import audit


@dataclass(frozen=True)
class InputSpec:
    kind: str
    text: str | None = None
    text_role: str = "instruction"
    url: str | None = None
    sha256: str | None = None
    filename: str | None = None
    mime_type: str | None = None
    size_bytes: int = 0


PLAN_STAGES = [
    ("validate_inputs", "Validate inputs and policy", "02"),
    ("ingest", "Ingest URLs and files", "03"),
    ("extract", "Extract content per format", "03-04"),
    ("evidence", "Build Canonical Evidence State", "05"),
    ("plan", "Plan specialist agent steps", "08"),
    ("generate", "Generate deliverables", "09"),
    ("verify", "Verify evidence, privacy and quality", "10"),
    ("review", "Human review and approval", "11"),
]


def create_project(
    session: Session, *, name: str, description: str = "", tenant_id: str = "tnt_local"
) -> Project:
    clean = (name or "").strip()
    if not clean:
        raise DynamismError(ErrorCode.VALIDATION_FAILED, 422, "Name required", "A project name is required.")
    project = Project(
        id=new_id("prj"),
        tenant_id=(tenant_id or "tnt_local")[:40],
        name=clean[:200],
        description=(description or "")[:4000],
    )
    session.add(project)
    session.flush()
    audit.record(
        session,
        action="project.created",
        resource_type="project",
        resource_id=project.id,
        payload={"name": project.name},
    )
    return project


def list_projects(session: Session, *, scope: frozenset[str] | None = None) -> list[Project]:
    statement = select(Project).where(Project.deleted_at.is_(None))
    if scope is not None:
        statement = statement.where(Project.id.in_(sorted(scope)))
    return list(session.execute(statement.order_by(Project.created_at.desc())).scalars().all())


def get_project(session: Session, project_id: str) -> Project:
    project = session.get(Project, project_id)
    if project is None or project.deleted_at is not None:
        raise DynamismError(ErrorCode.NOT_FOUND, 404, "Project not found", "No such project.")
    return project


def delete_project(session: Session, project_id: str) -> None:
    project = get_project(session, project_id)
    project.deleted_at = datetime.now(UTC)
    project.status = "archived"
    audit.record(
        session, action="project.deleted", resource_type="project", resource_id=project.id
    )


def build_plan(task: Task) -> list[dict[str, object]]:
    """Deterministic plan preview. Status is 'planned' for every stage: nothing ran yet."""
    plan = []
    for key, label, phase in PLAN_STAGES:
        plan.append(
            {
                "stage": key,
                "label": label,
                "phase": phase,
                "status": "planned",
                "available": phase in {"02", "03"},
            }
        )
    return plan


def create_task(
    session: Session,
    *,
    project_id: str,
    title: str,
    objective: str = "",
    audience: str = "",
    tone: str = "professional",
    language: str = "en",
    detail_level: str = "standard",
    style: str = "neutral",
    output_format: str = "markdown",
    inputs: list[InputSpec] | None = None,
) -> Task:
    get_project(session, project_id)
    clean_title = (title or "").strip()
    if not clean_title:
        raise DynamismError(ErrorCode.VALIDATION_FAILED, 422, "Title required", "A task title is required.")
    specs = inputs or []
    if not specs:
        raise DynamismError(
            ErrorCode.VALIDATION_FAILED,
            422,
            "Input required",
            "A task needs at least one input: a prompt, a URL or a file.",
        )
    from ...context import get_settings

    settings = get_settings()
    if len(specs) > 50:
        raise DynamismError(
            ErrorCode.VALIDATION_FAILED, 422, "Too many inputs", "A task accepts at most 50 inputs."
        )
    file_specs = [spec for spec in specs if spec.kind == "file"]
    url_specs = [spec for spec in specs if spec.kind == "url"]
    if len(file_specs) > settings.max_files_per_task:
        raise DynamismError(
            ErrorCode.VALIDATION_FAILED,
            422,
            "Too many files",
            f"A task accepts at most {settings.max_files_per_task} files.",
        )
    if len(url_specs) > settings.max_urls_per_task:
        raise DynamismError(
            ErrorCode.VALIDATION_FAILED,
            422,
            "Too many URLs",
            f"A task accepts at most {settings.max_urls_per_task} URLs.",
        )
    total_bytes = sum(spec.size_bytes for spec in file_specs)
    if total_bytes > settings.task_total_bytes:
        raise DynamismError(
            ErrorCode.FILE_TOO_LARGE,
            413,
            "Task too large",
            f"Task files total {total_bytes} bytes; the limit is {settings.task_total_mb} MB.",
        )

    task = Task(
        id=new_id("tsk"),
        project_id=project_id,
        title=clean_title[:200],
        objective=(objective or "")[:8000],
        status="DRAFT",
        audience=(audience or "")[:120],
        tone=tone[:60],
        language=language[:40],
        detail_level=detail_level[:40],
        style=style[:60],
        output_format=output_format[:60],
    )
    task.plan_json = json.dumps(build_plan(task))
    session.add(task)
    session.flush()

    for index, spec in enumerate(specs):
        _validate_input(spec)
        session.add(
            TaskInput(
                id=new_id("inp"),
                task_id=task.id,
                kind=spec.kind,
                text_role=spec.text_role if spec.kind == "prompt" else "instruction",
                ordinal=index,
                label=(spec.filename or spec.url or (spec.text or "")[:80] or spec.kind),
                text_content=spec.text,
                url=spec.url,
                filename=spec.filename,
                mime_type=spec.mime_type,
                size_bytes=spec.size_bytes,
                sha256=spec.sha256,
                status="REGISTERED",
            )
        )
    session.flush()
    ingestion.sync_sources(session, task)
    emit(session, EventType.TASK_CREATED, task_id=task.id, payload={"status": task.status})
    audit.record(
        session,
        action="task.created",
        resource_type="task",
        resource_id=task.id,
        payload={"project_id": project_id, "inputs": len(specs)},
    )
    return task


def _validate_input(spec: InputSpec) -> None:
    from ...context import get_settings

    settings = get_settings()
    if spec.kind == "prompt":
        if not (spec.text or "").strip():
            raise DynamismError(ErrorCode.VALIDATION_FAILED, 422, "Prompt empty", "A prompt input cannot be empty.")
        if len(spec.text or "") > settings.max_text_chars:
            raise DynamismError(
                ErrorCode.VALIDATION_FAILED,
                422,
                "Text too long",
                f"Text inputs are limited to {settings.max_text_chars} characters.",
            )
        if spec.text_role not in {"instruction", "source"}:
            raise DynamismError(
                ErrorCode.VALIDATION_FAILED, 422, "Invalid text role", "Text role must be instruction or source."
            )
    elif spec.kind == "url":
        from ..ingestion.fetch import parse_url

        parse_url(spec.url or "", allow_private=settings.url_allow_private_addresses)
    elif spec.kind == "file":
        from ..ingestion.registry import BY_EXTENSION

        suffix = ""
        if spec.filename and "." in spec.filename:
            suffix = "." + spec.filename.rsplit(".", 1)[-1].lower()
        registered = BY_EXTENSION.get(suffix)
        if registered is None:
            raise DynamismError(
                ErrorCode.UNSUPPORTED_FILE_TYPE,
                422,
                "Unsupported file",
                f"Extension {suffix or '(none)'} is not supported.",
            )
        if registered.support == "unsupported":
            raise DynamismError(
                ErrorCode.UNSUPPORTED_FILE_TYPE,
                422,
                "Unsupported file",
                " ".join(registered.limitations),
            )
        from ...context import get_store

        if not spec.sha256 or len(spec.sha256) != 64:
            raise DynamismError(
                ErrorCode.VALIDATION_FAILED, 422, "File not uploaded", "Upload the file before adding it to a task."
            )
        if not get_store().has_blob(spec.sha256):
            raise DynamismError(
                ErrorCode.VALIDATION_FAILED,
                422,
                "File not uploaded",
                "No stored file matches that content hash. Upload the file first.",
            )
    else:
        raise DynamismError(
            ErrorCode.VALIDATION_FAILED, 422, "Unknown input kind", f"Input kind {spec.kind!r} is not supported."
        )


def list_tasks(session: Session, project_id: str | None = None, limit: int = 50) -> list[Task]:
    stmt = select(Task).order_by(Task.created_at.desc()).limit(limit)
    if project_id:
        stmt = stmt.where(Task.project_id == project_id)
    return list(session.execute(stmt).scalars().all())


def get_task(session: Session, task_id: str) -> Task:
    task = session.get(Task, task_id)
    if task is None:
        raise DynamismError(ErrorCode.NOT_FOUND, 404, "Task not found", "No such task.")
    return task


def latest_job(session: Session, task_id: str) -> Job | None:
    return session.execute(
        select(Job).where(Job.task_id == task_id).order_by(Job.created_at.desc()).limit(1)
    ).scalar_one_or_none()


def start_task(session: Session, task_id: str) -> dict[str, object]:
    task = get_task(session, task_id)
    if task.status not in {"DRAFT", "PLANNED", "PARTIAL", "FAILED", "CANCELLED"}:
        raise DynamismError(
            ErrorCode.CONFLICT,
            409,
            "Task cannot start",
            f"A task in state {task.status} cannot be started.",
        )
    result = ingestion.start_ingestion(session, task)
    audit.record(session, action="task.started", resource_type="task", resource_id=task.id)
    return result


def cancel_task(session: Session, task_id: str) -> Task:
    task = get_task(session, task_id)
    if task.status in {"PLANNED", "FAILED", "CANCELLED"}:
        return task
    jobs.cancel_for_task(session, task.id)
    for source in ingestion.list_sources(session, task.id):
        if source.ingestion_status not in ingestion.TERMINAL_STATUSES:
            source.ingestion_status = ingestion.CANCELLED
            source.extraction_status = "CANCELLED"
            emit(
                session,
                EventType.SOURCE_CANCELLED,
                task_id=task.id,
                payload={"source_id": source.id, "status": ingestion.CANCELLED},
            )
    task.status = "CANCELLED"
    task.completed_at = datetime.now(UTC)
    emit(session, EventType.TASK_CANCELLED, task_id=task.id, payload={"status": task.status})
    audit.record(session, action="task.cancelled", resource_type="task", resource_id=task.id)
    return task
