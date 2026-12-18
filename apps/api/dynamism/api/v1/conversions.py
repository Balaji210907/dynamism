"""Deterministic file-format conversion API (Operation A of the conversion engine)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ...api.deps import db_session, policy
from ...services.conversion import engine
from ...services.security.policy import Action, PolicyEnforcer

router = APIRouter(tags=["conversions"], prefix="/conversions")


class ConversionCreate(BaseModel):
    project_id: str = Field(min_length=3, max_length=40)
    task_id: str | None = Field(default=None, max_length=40)
    source_id: str | None = Field(default=None, max_length=40)
    sha256: str | None = Field(default=None, min_length=64, max_length=64)
    filename: str | None = Field(default=None, max_length=255)
    text: str | None = Field(default=None, max_length=1_000_000)
    title: str = Field(default="", max_length=300)
    targets: list[str] = Field(min_length=1, max_length=8)


@router.get("/capabilities")
def conversion_capabilities(enforcer: PolicyEnforcer = Depends(policy)) -> dict[str, object]:
    enforcer.enforce(Action.DELIVERABLE_READ)
    return engine.capability_matrix()


@router.post("", status_code=status.HTTP_201_CREATED)
def create_conversion(
    body: ConversionCreate,
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    records = engine.convert(
        session,
        project_id=body.project_id,
        targets=body.targets,
        source_id=body.source_id,
        task_id=body.task_id,
        sha256=body.sha256,
        filename=body.filename,
        text=body.text,
        title=body.title,
        enforcer=enforcer,
    )
    return {
        "items": [engine.record_to_dict(record) for record in records],
        "count": len(records),
        "status": "CONVERTED" if all(record.status == "CONVERTED" for record in records) else "PARTIAL",
        "note": "Deterministic format conversion. No AI model was used. Review before sharing.",
    }


@router.get("")
def list_conversions(
    project_id: str | None = Query(default=None, max_length=40),
    task_id: str | None = Query(default=None, max_length=40),
    limit: int = Query(default=50, ge=1, le=200),
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    records = engine.list_records(
        session, enforcer, project_id=project_id, task_id=task_id, limit=limit
    )
    return {
        "items": [engine.record_to_dict(record) for record in records],
        "count": len(records),
    }


@router.get("/{conversion_id}")
def read_conversion(
    conversion_id: str,
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    record = engine.get_record(session, conversion_id, enforcer)
    return engine.record_to_dict(record)


@router.get("/{conversion_id}/download")
def download_conversion(
    conversion_id: str,
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> Response:
    record = engine.get_record(session, conversion_id, enforcer)
    data = engine.read_record_bytes(record, enforcer, session)
    return Response(
        content=data,
        media_type=record.mime_type,
        headers={
            "Content-Disposition": f'attachment; filename="{record.filename}"',
            "Content-Length": str(len(data)),
        },
    )
