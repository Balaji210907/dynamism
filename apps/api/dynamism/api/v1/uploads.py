"""Secure file staging for ingestion. One complete file per request.

Bytes are streamed, hashed, signature-checked and stored. The response identifies the
detected format and the extraction that will run, without claiming it already ran.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from sqlalchemy.orm import Session

from ...api.deps import db_session, policy
from ...context import get_store
from ...errors import DynamismError, ErrorCode
from ...services.security import audit
from ...services.security.policy import Action, PolicyEnforcer
from ...services.tasks.service import get_project

router = APIRouter(tags=["uploads"], prefix="/uploads")


@router.post("", status_code=status.HTTP_201_CREATED)
def upload(
    file: UploadFile = File(...),
    project_id: str | None = Form(default=None),
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    enforcer.enforce(Action.FILE_WRITE, project_id=project_id)
    if project_id:
        get_project(session, project_id)
    if not file.filename:
        raise DynamismError(ErrorCode.VALIDATION_FAILED, 422, "File name missing", "The upload has no file name.")
    store = get_store()
    stored = store.store_upload(file.file, filename=file.filename, declared_mime=file.content_type)
    audit.record(
        session,
        action="file.stored",
        resource_type="blob",
        resource_id=stored.sha256,
        payload={"size_bytes": stored.size_bytes, "mime_type": stored.mime_type},
    )
    return {
        "sha256": stored.sha256,
        "size_bytes": stored.size_bytes,
        "mime_type": stored.mime_type,
        "filename": stored.safe_filename,
        "relative_path": stored.relative_path,
        "format_id": stored.format_id,
        "format_label": stored.format_label,
        "category": stored.category,
        "support": stored.support,
        "warnings": list(stored.warnings),
        "status": "STORED",
        "note": "Stored and signature-checked. Extraction runs when the task starts.",
    }


@router.get("/limits")
def limits() -> dict[str, object]:
    from ...context import get_settings
    from ...services.ingestion.registry import allowed_extensions

    settings = get_settings()
    return {
        "max_file_mb": settings.max_upload_mb,
        "task_total_mb": settings.task_total_mb,
        "max_files_per_task": settings.max_files_per_task,
        "max_urls_per_task": settings.max_urls_per_task,
        "max_text_chars": settings.max_text_chars,
        "max_url_mb": settings.max_url_mb,
        "workspace_soft_limit_gb": settings.workspace_soft_limit_gb,
        "workspace_hard_limit_gb": settings.workspace_hard_limit_gb,
        "max_archive_entries": settings.max_archive_entries,
        "max_archive_uncompressed_mb": settings.max_archive_uncompressed_mb,
        "allowed_extensions": allowed_extensions(),
    }
