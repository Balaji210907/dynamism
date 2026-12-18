"""Performance metric endpoints (local, content-free)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ...api.deps import db_session, policy
from ...services.metrics.service import request_summary, stage_summary
from ...services.security.policy import Action, PolicyEnforcer

router = APIRouter(tags=["metrics"], prefix="/metrics")


@router.get("/summary")
def summary(
    hours: int = Query(default=24, ge=1, le=720),
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    enforcer.enforce(Action.METRICS_READ)
    stages = stage_summary(session, hours=hours)
    return {
        "requests": request_summary(session, hours=hours),
        "stages": stages["stages"],
        "window_hours": stages["window_hours"],
        "note": "Local aggregates only. Percentiles are computed over the selected window.",
    }
