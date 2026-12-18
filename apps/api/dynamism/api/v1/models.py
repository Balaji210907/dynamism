"""Model registry, runtime health and inference observability.

The registry in ``models/registry.yaml`` is authoritative and the gateway owns runtime
state. These endpoints read that state and let an authorised local user enable, disable or
unload a model. They never start a download and never change a runtime endpoint.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from ...api.deps import policy
from ...context import get_settings
from ...services.models.router import InferenceRouter
from ...services.security.policy import Action, PolicyEnforcer

router = APIRouter(tags=["models"], prefix="/models")


class EnabledBody(BaseModel):
    enabled: bool


def _inference() -> InferenceRouter:
    return InferenceRouter(get_settings())


@router.get("")
def models(enforcer: PolicyEnforcer = Depends(policy)) -> dict[str, object]:
    enforcer.enforce(Action.MODEL_READ)
    page = _inference().model_page()
    return {
        **page,
        "registered_count": len(page.get("models") or []),
        "note": (
            "Local inference only. A model is routable only when it is enabled, "
            "licence-reviewed and installed in its runtime."
        ),
    }


@router.get("/capabilities")
def capabilities(enforcer: PolicyEnforcer = Depends(policy)) -> dict[str, object]:
    enforcer.enforce(Action.MODEL_READ)
    page = _inference().model_page()
    capabilities: dict[str, list[str]] = {}
    for item in page.get("models") or []:
        if item.get("state") not in {"AVAILABLE", "BUSY"}:
            continue
        for capability in item.get("capabilities") or []:
            capabilities.setdefault(str(capability), []).append(str(item.get("id")))
    return {
        "available": page.get("available", False),
        "capabilities": capabilities,
        "gateway": page.get("gateway"),
    }


@router.get("/metrics")
def metrics(
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    enforcer.enforce(Action.METRICS_READ)
    return _inference().metrics()


@router.get("/requests")
def requests(
    limit: int = Query(default=25, ge=1, le=200),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    enforcer.enforce(Action.METRICS_READ)
    return _inference().requests(limit)


@router.post("/{model_id}/enabled")
def set_enabled(
    model_id: str,
    body: EnabledBody,
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    enforcer.enforce(Action.MODEL_ADMIN)
    return _inference().set_enabled(model_id, body.enabled)


@router.post("/{model_id}/unload")
def unload(model_id: str, enforcer: PolicyEnforcer = Depends(policy)) -> dict[str, object]:
    enforcer.enforce(Action.MODEL_ADMIN)
    return _inference().unload(model_id)


@router.post("/refresh")
def refresh(enforcer: PolicyEnforcer = Depends(policy)) -> dict[str, object]:
    enforcer.enforce(Action.MODEL_ADMIN)
    return _inference().refresh()
