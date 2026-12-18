"""Ingestion endpoints: sources, summaries, formats, retry, cancel and delete."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...api.deps import db_session, policy
from ...db.models import ExtractedContent, IngestionSource
from ...errors import DynamismError, ErrorCode
from ...services.ingestion import service as ingestion
from ...services.ingestion.fetch import check_url
from ...services.ingestion.registry import registry_payload
from ...services.security.policy import Action, PolicyEnforcer
from ...services.tasks.service import get_task
from .serializers import content_to_dict, source_to_dict

router = APIRouter(tags=["ingestion"])


def _content_for(session: Session, source_id: str) -> ExtractedContent | None:
    return session.execute(
        select(ExtractedContent).where(ExtractedContent.source_id == source_id)
    ).scalar_one_or_none()


def _source_detail(session: Session, source: IngestionSource) -> dict[str, object]:
    return source_to_dict(
        source,
        job=ingestion.latest_job_for_source(session, source.id),
        content=_content_for(session, source.id),
    )


@router.get("/ingestion/formats")
def formats() -> dict[str, object]:
    items = registry_payload()
    return {
        "items": items,
        "supported_count": sum(1 for item in items if item["support"] == "full"),
        "metadata_count": sum(1 for item in items if item["support"] == "metadata"),
        "unsupported_count": sum(1 for item in items if item["support"] == "unsupported"),
        "note": "A format is listed as full only when its parser and extraction are implemented and tested.",
    }


@router.get("/tasks/{task_id}/sources")
def list_sources(
    task_id: str,
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    task = get_task(session, task_id)
    enforcer.enforce(Action.TASK_READ, project_id=task.project_id)
    sources = ingestion.list_sources(session, task.id)
    return {
        "items": [
            source_to_dict(
                source,
                job=ingestion.latest_job_for_source(session, source.id),
                content=_content_for(session, source.id),
            )
            for source in sources
        ],
        "summary": ingestion.ingestion_summary(session, task),
    }


@router.get("/tasks/{task_id}/ingestion")
def task_ingestion(
    task_id: str,
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    task = get_task(session, task_id)
    enforcer.enforce(Action.TASK_READ, project_id=task.project_id)
    return ingestion.ingestion_summary(session, task)


@router.get("/sources/{source_id}")
def read_source(
    source_id: str,
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    source = ingestion.get_source(session, source_id)
    get_task(session, source.task_id)
    enforcer.enforce(Action.TASK_READ, project_id=source.project_id)
    return _source_detail(session, source)


@router.get("/sources/{source_id}/content")
def read_source_content(
    source_id: str,
    max_segments: int = Query(default=2000, ge=1, le=10000),
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    source = ingestion.get_source(session, source_id)
    enforcer.enforce(Action.FILE_READ, project_id=source.project_id)
    content = _content_for(session, source.id)
    if content is None:
        raise DynamismError(
            ErrorCode.NOT_FOUND,
            404,
            "No extraction yet",
            "This source has no extracted content. It may be pending or failed.",
        )
    payload = content_to_dict(content, include_text=True)
    payload["segments"] = payload["segments"][:max_segments]
    payload["segment_total"] = len(content.segments)
    return payload


@router.post("/sources/{source_id}/retry")
def retry_source(
    source_id: str,
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    source = ingestion.get_source(session, source_id)
    enforcer.enforce(Action.TASK_START, project_id=source.project_id)
    job = ingestion.retry_source(session, source)
    return {"source_id": source.id, "status": source.ingestion_status, "job_id": job.id}


@router.post("/sources/{source_id}/cancel")
def cancel_source(
    source_id: str,
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    source = ingestion.get_source(session, source_id)
    enforcer.enforce(Action.TASK_CANCEL, project_id=source.project_id)
    source = ingestion.cancel_source(session, source)
    return {"source_id": source.id, "status": source.ingestion_status}


@router.delete("/sources/{source_id}")
def delete_source(
    source_id: str,
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    source = ingestion.get_source(session, source_id)
    enforcer.enforce(Action.TASK_WRITE, project_id=source.project_id)
    result = ingestion.delete_source(session, source)
    return {**result, "status": "deleted"}


class UrlCheck(BaseModel):
    url: str = Field(min_length=1, max_length=2048)


@router.post("/urls/check")
def url_check(
    body: UrlCheck,
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    enforcer.enforce(Action.TASK_WRITE)
    from ...context import get_settings

    try:
        return check_url(body.url, get_settings())
    except DynamismError as exc:
        return {
            "ok": False,
            "code": exc.code.value,
            "detail": exc.detail,
            "submitted_url": body.url,
        }
