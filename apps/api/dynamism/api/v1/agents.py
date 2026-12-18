"""Agent library, individual execution, execution records, skills and tools.

All routes enforce policy. Agent execution is project- and task-scoped; a read of an
execution or skill checks the owning project. No route exposes an arbitrary tool runner.
"""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, Header, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...api.deps import db_session, policy
from ...context import get_agent_registry, get_settings
from ...db.models import AgentExecution, Task
from ...errors import DynamismError, ErrorCode
from ...ids import new_request_id
from ...services.agents.registry import AgentRegistry
from ...services.agents.runtime import cancel_execution, execute_agent, execution_to_dict
from ...services.models.router import InferenceRouter
from ...services.security import audit
from ...services.security.policy import Action, PolicyEnforcer

router = APIRouter(tags=["agents"])


class ExecuteIn(BaseModel):
    project_id: str = Field(min_length=3, max_length=40)
    task_id: str = Field(min_length=3, max_length=40)
    instruction: str = Field(min_length=1, max_length=8000)
    focus: str | None = Field(default=None, max_length=500)
    skills: list[str] = Field(default_factory=list, max_length=8)
    auto_add_skills: bool = False
    exclude_skills: list[str] = Field(default_factory=list, max_length=20)


class SuggestIn(BaseModel):
    instruction: str = Field(min_length=1, max_length=8000)
    selected_skills: list[str] = Field(default_factory=list, max_length=8)
    exclude_skills: list[str] = Field(default_factory=list, max_length=20)


class SkillEnabledIn(BaseModel):
    enabled: bool


def _network() -> InferenceRouter:
    return InferenceRouter(get_settings())


def _require_agent(registry: AgentRegistry, agent_id: str):
    loaded = registry.get(agent_id)
    if loaded is None:
        raise DynamismError(ErrorCode.NOT_FOUND, 404, "Agent not found", "No such registered agent.")
    return loaded


@router.get("/agents")
def list_agents(
    family: str | None = Query(default=None, max_length=30),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    enforcer.enforce(Action.AGENT_READ)
    registry = get_agent_registry()
    items = [registry.to_dict(item) for item in registry.all()]
    if family:
        items = [item for item in items if item["family"] == family]
    return {
        "items": items,
        "count": len(items),
        "note": "Only READY agents can execute. Every agent uses the local Model Router.",
    }


@router.get("/agents/{agent_id}")
def read_agent(
    agent_id: str,
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    enforcer.enforce(Action.AGENT_READ)
    registry = get_agent_registry()
    loaded = _require_agent(registry, agent_id)
    payload = registry.to_dict(loaded)
    payload["skill_details"] = [
        {
            "id": skill_id,
            "state": registry.skills.state(skill_id),
            "name": registry.skills.get(skill_id).manifest.name if registry.skills.get(skill_id) else skill_id,
        }
        for skill_id in [*loaded.manifest.skills.required, *loaded.manifest.skills.optional]
    ]
    payload["tool_details"] = [
        definition.to_dict() for definition in registry.tools.all() if definition.id in loaded.manifest.tools
    ]
    return payload


@router.post("/agents/{agent_id}/skill-suggestions")
def skill_suggestions(
    agent_id: str,
    body: SuggestIn,
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    enforcer.enforce(Action.AGENT_READ)
    registry = get_agent_registry()
    loaded = _require_agent(registry, agent_id)
    suggestions = registry.suggest_skills(
        loaded.manifest,
        body.instruction,
        exclude=set(body.exclude_skills) | set(body.selected_skills),
        selected=set(body.selected_skills),
    )
    return {
        "items": suggestions,
        "note": "Suggestions are not activated unless you select them or enable auto-add.",
    }


@router.post("/agents/{agent_id}/executions")
def create_execution(
    agent_id: str,
    body: ExecuteIn,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key", max_length=80),
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
    request_id: str = Depends(lambda: new_request_id()),
) -> dict[str, object]:
    registry = get_agent_registry()
    execution = execute_agent(
        session,
        registry,
        agent_id=agent_id,
        project_id=body.project_id,
        task_id=body.task_id,
        instruction=body.instruction,
        focus=body.focus,
        manual_skills=body.skills,
        auto_add=body.auto_add_skills,
        exclude_skills=body.exclude_skills,
        enforcer=enforcer,
        router=_network(),
        request_id=request_id,
        idempotency_key=idempotency_key,
    )
    return execution_to_dict(execution)


@router.get("/agent-executions")
def list_executions(
    project_id: str | None = Query(default=None, max_length=40),
    task_id: str | None = Query(default=None, max_length=40),
    agent_id: str | None = Query(default=None, max_length=120),
    limit: int = Query(default=25, ge=1, le=100),
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    enforcer.enforce(Action.AGENT_READ)
    statement = select(AgentExecution).order_by(AgentExecution.created_at.desc(), AgentExecution.id.desc())
    scope = enforcer.principal.project_scope
    if scope is not None:
        statement = statement.where(AgentExecution.project_id.in_(sorted(scope)))
    if project_id:
        enforcer.enforce(Action.AGENT_READ, project_id=project_id)
        statement = statement.where(AgentExecution.project_id == project_id)
    if task_id:
        task = session.get(Task, task_id)
        if task is None:
            raise DynamismError(ErrorCode.NOT_FOUND, 404, "Task not found", "No such task.")
        enforcer.enforce(Action.AGENT_READ, project_id=task.project_id)
        if project_id and task.project_id != project_id:
            raise DynamismError(ErrorCode.NOT_FOUND, 404, "Task not found", "No such task in this project.")
        statement = statement.where(AgentExecution.task_id == task_id)
    if agent_id:
        statement = statement.where(AgentExecution.agent_id == agent_id)
    rows = list(session.execute(statement.limit(limit)).scalars())
    return {
        "items": [execution_to_dict(row) for row in rows],
        "count": len(rows),
        "note": "Execution rows keep metadata and validated output only, never prompts or source copies.",
    }


@router.get("/agent-executions/{execution_id}")
def read_execution(
    execution_id: str,
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    execution = session.get(AgentExecution, execution_id)
    if execution is None:
        raise DynamismError(ErrorCode.NOT_FOUND, 404, "Execution not found", "No such agent execution.")
    enforcer.enforce(Action.AGENT_READ, project_id=execution.project_id)
    return execution_to_dict(execution)


@router.post("/agent-executions/{execution_id}/cancel")
def cancel(
    execution_id: str,
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    execution = cancel_execution(session, execution_id, enforcer=enforcer)
    return execution_to_dict(execution)


def _skill_usage(session: Session) -> dict[str, dict[str, object]]:
    usage: dict[str, dict[str, object]] = {}
    rows = session.execute(select(AgentExecution.skills_json)).scalars().all()
    for raw in rows:
        try:
            skills = json.loads(raw or "[]")
        except ValueError:
            continue
        for item in skills if isinstance(skills, list) else []:
            skill_id = item.get("id") if isinstance(item, dict) else None
            if not skill_id:
                continue
            entry = usage.setdefault(str(skill_id), {"executions": 0, "versions": []})
            entry["executions"] = int(entry["executions"]) + 1
            version = str(item.get("version") or "")
            if version and version not in entry["versions"]:
                entry["versions"].append(version)  # type: ignore[union-attr]
    return usage


@router.get("/skills")
def list_skills(
    category: str | None = Query(default=None, max_length=60),
    state: str | None = Query(default=None, max_length=30),
    q: str | None = Query(default=None, max_length=120),
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    enforcer.enforce(Action.SKILL_READ)
    registry = get_agent_registry()
    usage = _skill_usage(session)
    items = [registry.skills.to_dict(item, usage=usage.get(item.manifest.id)) for item in registry.skills.all()]
    if category:
        items = [item for item in items if item["category"] == category]
    if state:
        items = [item for item in items if item["status"] == state.upper()]
    if q:
        needle = q.casefold()
        items = [
            item
            for item in items
            if needle in item["name"].casefold()
            or needle in item["description"].casefold()
            or needle in item["id"].casefold()
            or any(needle in alias.casefold() for alias in item["aliases"])
        ]
    return {
        "items": items,
        "count": len(items),
        "note": "Only ACTIVE skills can execute. External skills stay quarantined in Phase 07.",
    }


@router.get("/skills/{skill_id}")
def read_skill(
    skill_id: str,
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    enforcer.enforce(Action.SKILL_READ)
    registry = get_agent_registry()
    loaded = registry.skills.get(skill_id)
    if loaded is None:
        raise DynamismError(ErrorCode.NOT_FOUND, 404, "Skill not found", "No such registered skill.")
    usage = _skill_usage(session).get(skill_id)
    payload = registry.skills.to_dict(loaded, usage=usage)
    payload["compatible_agent_details"] = [
        {"id": agent.manifest.id, "name": agent.manifest.name, "state": registry.state(agent.manifest.id)}
        for agent in registry.all()
        if registry.compatible(agent.manifest, loaded.manifest)[0]
    ]
    return payload


@router.post("/skills/{skill_id}/enabled")
def set_skill_enabled(
    skill_id: str,
    body: SkillEnabledIn,
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    enforcer.enforce(Action.SKILL_ADMIN)
    registry = get_agent_registry()
    state = registry.skills.set_enabled(skill_id, body.enabled)
    audit.record(
        session,
        action="skill.enabled" if body.enabled else "skill.disabled",
        resource_type="skill",
        resource_id=skill_id,
        payload={"enabled": body.enabled, "state": state},
    )
    loaded = registry.skills.get(skill_id)
    assert loaded is not None
    return {"skill": registry.skills.to_dict(loaded, usage=_skill_usage(session).get(skill_id))}


@router.get("/tools")
def list_tools(enforcer: PolicyEnforcer = Depends(policy)) -> dict[str, object]:
    """Inspect the closed read-only tool registry. There is no arbitrary invoke route."""
    enforcer.enforce(Action.AGENT_READ)
    registry = get_agent_registry()
    items = [tool.to_dict() for tool in registry.tools.all()]
    return {"items": items, "count": len(items)}


__all__ = ["router"]
