"""Project endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, Query, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...api.deps import db_session, policy
from ...db.models import IdempotencyKey, Project
from ...services.security import audit
from ...services.security.policy import DEFAULT_TENANT, Action, PolicyEnforcer
from ...services.tasks.service import create_project, delete_project, get_project, list_projects
from .serializers import project_to_dict

router = APIRouter(tags=["projects"], prefix="/projects")


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=4000)


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=4000)


@router.get("")
def list_all(
    limit: int = Query(default=50, ge=1, le=200),
    cursor: str | None = None,
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    enforcer.enforce(Action.PROJECT_READ)
    projects = list_projects(session, scope=enforcer.principal.project_scope)
    if cursor:
        projects = [project for project in projects if project.id < cursor]
    page = projects[:limit]
    return {
        "items": [project_to_dict(project) for project in page],
        "next_cursor": page[-1].id if len(projects) > limit else None,
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create(
    body: ProjectCreate,
    response: Response,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    enforcer.enforce(Action.PROJECT_WRITE)
    if idempotency_key:
        existing = session.get(IdempotencyKey, idempotency_key)
        if existing:
            project = session.get(Project, existing.resource_id)
            if project and enforcer.can(Action.PROJECT_READ, project.id):
                response.status_code = status.HTTP_200_OK
                return project_to_dict(project)
    project = create_project(
        session,
        name=body.name,
        description=body.description,
        tenant_id=enforcer.principal.tenant_id or DEFAULT_TENANT,
    )
    if idempotency_key:
        session.add(IdempotencyKey(key=idempotency_key, scope="project.create", resource_id=project.id))
    return project_to_dict(project)


@router.get("/{project_id}")
def read(
    project_id: str,
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    enforcer.enforce(Action.PROJECT_READ, project_id=project_id)
    return project_to_dict(get_project(session, project_id))


@router.patch("/{project_id}")
def update(
    project_id: str,
    body: ProjectUpdate,
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    enforcer.enforce(Action.PROJECT_WRITE, project_id=project_id)
    project = get_project(session, project_id)
    if body.name is not None:
        project.name = body.name.strip()[:200]
    if body.description is not None:
        project.description = body.description[:4000]
    audit.record(
        session,
        action="project.updated",
        resource_type="project",
        resource_id=project.id,
        payload={"fields": [key for key, value in body.model_dump().items() if value is not None]},
    )
    session.flush()
    return project_to_dict(project)


@router.delete("/{project_id}")
def remove(
    project_id: str,
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    enforcer.enforce(Action.PROJECT_DELETE, project_id=project_id)
    delete_project(session, project_id)
    return {"id": project_id, "status": "archived"}


@router.get("/{project_id}/tasks")
def project_tasks(
    project_id: str,
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    from ...db.models import Task

    enforcer.enforce(Action.TASK_READ, project_id=project_id)
    get_project(session, project_id)
    tasks = session.execute(select(Task).where(Task.project_id == project_id).order_by(Task.created_at.desc())).scalars().all()
    from .serializers import task_to_dict

    return {"items": [task_to_dict(task) for task in tasks]}
