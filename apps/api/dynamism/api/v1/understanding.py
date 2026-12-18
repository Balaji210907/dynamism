"""Phase 04 multimodal understanding endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ...api.deps import db_session, policy
from ...db.models import MultimodalObservation
from ...errors import DynamismError, ErrorCode
from ...services.ingestion import service as ingestion
from ...services.security.policy import Action, PolicyEnforcer
from ...services.tasks.service import get_task
from ...services.understanding import service as understanding
from ...services.understanding.capabilities import adapter_payload
from .serializers import observation_to_dict

router = APIRouter(tags=["understanding"])


class UnderstandRequest(BaseModel):
    force: bool = Field(default=False)
    source_ids: list[str] | None = None


@router.get("/multimodal/adapters")
def list_adapters() -> dict[str, object]:
    return adapter_payload()


@router.post("/tasks/{task_id}/understand")
def understand_task(
    task_id: str,
    body: UnderstandRequest | None = None,
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    task = get_task(session, task_id)
    enforcer.enforce(Action.TASK_START, project_id=task.project_id)
    request = body or UnderstandRequest()
    queued = understanding.queue_task_understanding(
        session, task, force=request.force, source_ids=request.source_ids
    )
    return {"task_id": task.id, **queued, "status": "QUEUED" if queued["queued"] else "NO_CHANGE"}


@router.post("/sources/{source_id}/understand")
def understand_source(
    source_id: str,
    body: UnderstandRequest | None = None,
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    source = ingestion.get_source(session, source_id)
    enforcer.enforce(Action.TASK_START, project_id=source.project_id)
    request = body or UnderstandRequest()
    result = understanding.queue_task_understanding(
        session, get_task(session, source.task_id), force=request.force, source_ids=[source.id]
    )
    return {"source_id": source.id, **result, "status": "QUEUED" if result["queued"] else "NO_CHANGE"}


@router.get("/tasks/{task_id}/understanding")
def task_understanding(
    task_id: str,
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    task = get_task(session, task_id)
    enforcer.enforce(Action.TASK_READ, project_id=task.project_id)
    return understanding.understanding_summary(session, task)


@router.get("/tasks/{task_id}/observations")
def list_task_observations(
    task_id: str,
    observation_type: str | None = Query(default=None, max_length=60),
    modality: str | None = Query(default=None, max_length=20),
    source_id: str | None = Query(default=None, max_length=40),
    limit: int = Query(default=500, ge=1, le=1000),
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    task = get_task(session, task_id)
    enforcer.enforce(Action.TASK_READ, project_id=task.project_id)
    rows = understanding.task_observations(
        session,
        task.id,
        observation_type=observation_type,
        modality=modality,
        source_id=source_id,
        limit=limit,
    )
    return {
        "items": [observation_to_dict(row) for row in rows],
        "count": len(rows),
        "summary": understanding.understanding_summary(session, task),
    }


@router.get("/sources/{source_id}/observations")
def list_source_observations(
    source_id: str,
    limit: int = Query(default=500, ge=1, le=1000),
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    source = ingestion.get_source(session, source_id)
    enforcer.enforce(Action.TASK_READ, project_id=source.project_id)
    rows = understanding.source_observations(session, source.id, limit=limit)
    job = understanding.latest_understanding_job(session, source.id)
    return {
        "source_id": source.id,
        "ingestion_status": source.ingestion_status,
        "items": [observation_to_dict(row) for row in rows],
        "count": len(rows),
        "counts": understanding.observation_counts(session, source.id),
        "adapter_id": understanding.adapter_id_for_format((source.detected_format or "").lower()),
        "latest_job": (
            {
                "id": job.id,
                "type": job.type,
                "status": job.status,
                "progress": job.progress,
                "error_code": job.error_code,
                "error_detail": job.error_detail,
                "attempts": job.attempts,
                "created_at": job.created_at.isoformat().replace("+00:00", "Z") if job.created_at else None,
            }
            if job
            else None
        ),
        "adapters": adapter_payload(),
    }


@router.get("/observations/{observation_id}")
def read_observation(
    observation_id: str,
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    row = session.get(MultimodalObservation, observation_id)
    if row is None:
        raise DynamismError(
            ErrorCode.NOT_FOUND, 404, "Observation not found", "The observation does not exist or was deleted."
        )
    enforcer.enforce(Action.TASK_READ, project_id=row.project_id)
    return observation_to_dict(row)
