"""Workflow lifecycle service: creation, planning persistence, approval and control.

Every function enforces policy and project scope. Planning is untrusted until the
deterministic validator accepts it; approval and execution are gated in the backend.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ...context import get_agent_registry, get_settings
from ...db.models import Conversation, Task, Workflow, WorkflowCheckpoint, WorkflowPlan, WorkflowTask
from ...db.session import transaction
from ...errors import DynamismError, ErrorCode
from ...ids import new_id
from ..events.service import EventType, emit, emit_idempotent
from ..security import audit
from ..security.policy import Action, PolicyEnforcer, local_principal
from .contracts import (
    AWAITING_APPROVAL,
    BLOCKED,
    CANCELLED,
    CANCELLED_TASK,
    CREATED,
    FAILED,
    PAUSED,
    PENDING,
    PLANNING,
    READY,
    RUNNING,
    VALIDATING,
    WORKFLOW_STATES,
    WORKFLOW_TERMINAL,
    allowed_workflow_transition,
)
from .planner import build_plan_payload, plan_workflow

MAX_OBJECTIVE_CHARS = 8000


def _now() -> datetime:
    return datetime.now(UTC)


def _iso(value: datetime | None) -> str | None:
    return value.isoformat().replace("+00:00", "Z") if value else None


def _loads(raw: str | None, fallback: Any) -> Any:
    try:
        return json.loads(raw or "")
    except (TypeError, ValueError):
        return fallback


def _dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


def _clip(value: str | None, limit: int) -> str:
    text = str(value or "").strip()
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _local_enforcer() -> PolicyEnforcer:
    return PolicyEnforcer(local_principal())


def latest_plan(session: Session, workflow_id: str) -> WorkflowPlan | None:
    return session.execute(
        select(WorkflowPlan)
        .where(WorkflowPlan.workflow_id == workflow_id)
        .order_by(WorkflowPlan.version.desc())
        .limit(1)
    ).scalar_one_or_none()


def load_workflow(session: Session, workflow_id: str, enforcer: PolicyEnforcer) -> Workflow:
    workflow = session.get(Workflow, workflow_id)
    if workflow is None:
        raise DynamismError(ErrorCode.NOT_FOUND, 404, "Workflow not found", "No such workflow.")
    enforcer.enforce(Action.WORKFLOW_READ, project_id=workflow.project_id)
    return workflow


def plan_to_dict(plan_row: WorkflowPlan | None) -> dict[str, Any] | None:
    if plan_row is None:
        return None
    payload = _loads(plan_row.plan_json, {})
    payload["validation"] = _loads(plan_row.validation_json, payload.get("validation") or {})
    return payload


def workflow_to_dict(
    session: Session,
    workflow: Workflow,
    *,
    include_tasks: bool = False,
) -> dict[str, Any]:
    tasks = sorted(workflow.tasks, key=lambda item: item.ordinal)
    plan_row = latest_plan(session, workflow.id)
    statuses: dict[str, int] = {}
    for task in tasks:
        statuses[task.status] = statuses.get(task.status, 0) + 1
    payload: dict[str, Any] = {
        "id": workflow.id,
        "workflow_id": workflow.id,
        "project_id": workflow.project_id,
        "task_id": workflow.task_id,
        "conversation_id": workflow.conversation_id,
        "objective": workflow.objective,
        "focus": workflow.focus,
        "constraints": _loads(workflow.constraints_json, {}),
        "status": workflow.status,
        "planner_mode": workflow.planner_mode,
        "planner_is_mock": bool(workflow.planner_is_mock),
        "planner_warnings": _loads(workflow.planner_warnings_json, []),
        "plan_version": workflow.plan_version,
        "approval_required": bool(workflow.approval_required),
        "approval_state": workflow.approval_state,
        "approval_reason": workflow.approval_reason,
        "approved_by": workflow.approved_by,
        "approved_at": _iso(workflow.approved_at),
        "max_parallelism": workflow.max_parallelism,
        "pause_requested": bool(workflow.pause_requested),
        "cancel_requested": bool(workflow.cancel_requested),
        "run_count": workflow.run_count,
        "recovery_warnings": _loads(workflow.recovery_warnings_json, []),
        "error_code": workflow.error_code,
        "error_detail": workflow.error_detail,
        "result_available": bool(workflow.result_json),
        "task_counts": {"total": len(tasks), **statuses},
        "plan": plan_to_dict(plan_row),
        "created_at": _iso(workflow.created_at),
        "updated_at": _iso(workflow.updated_at),
        "started_at": _iso(workflow.started_at),
        "finished_at": _iso(workflow.finished_at),
    }
    if include_tasks:
        payload["tasks"] = [task_to_dict(task) for task in tasks]
    return payload


def task_to_dict(task: WorkflowTask) -> dict[str, Any]:
    return {
        "id": task.id,
        "task_key": task.task_key,
        "ordinal": task.ordinal,
        "title": task.title,
        "purpose": task.purpose,
        "agent_id": task.agent_id,
        "agent_version": task.agent_version,
        "required": bool(task.required),
        "skills": _loads(task.skills_json, []),
        "depends_on": _loads(task.depends_on_json, []),
        "condition": _loads(task.condition_json, {}),
        "input_refs": _loads(task.input_refs_json, []),
        "on_dependency_failure": task.on_dependency_failure,
        "input": _loads(task.input_json, {}),
        "output_contract": _loads(task.output_contract_json, {}),
        "timeout_seconds": task.timeout_seconds,
        "retry_policy": _loads(task.retry_policy_json, {}),
        "status": task.status,
        "attempt": task.attempt,
        "execution_id": task.execution_id,
        "executions": _loads(task.executions_json, []),
        "output_sha256": task.output_sha256,
        "validation": _loads(task.validation_json, {}),
        "warnings": _loads(task.warnings_json, []),
        "error_code": task.error_code,
        "error_detail": task.error_detail,
        "blocked_by": _loads(task.blocked_by_json, []),
        "queued_at": _iso(task.queued_at),
        "started_at": _iso(task.started_at),
        "finished_at": _iso(task.finished_at),
        "duration_ms": round(float(task.duration_ms or 0.0), 2),
        "queue_ms": round(float(task.queue_ms or 0.0), 2),
    }


def checkpoint_to_dict(checkpoint: WorkflowCheckpoint) -> dict[str, Any]:
    state = _loads(checkpoint.state_json, None)
    return {
        "id": checkpoint.id,
        "workflow_id": checkpoint.workflow_id,
        "version": checkpoint.version,
        "reason": checkpoint.reason,
        "state": state if isinstance(state, dict) else None,
        "corrupt": not isinstance(state, dict),
        "created_at": _iso(checkpoint.created_at),
    }


def create_workflow(
    session: Session,
    *,
    project_id: str,
    task_id: str,
    objective: str,
    focus: str | None = None,
    conversation_id: str | None = None,
    require_approval: bool = False,
    max_parallelism: int | None = None,
    idempotency_key: str | None = None,
    extra_constraints: dict[str, Any] | None = None,
    enforcer: PolicyEnforcer,
) -> tuple[Workflow, bool]:
    """Create a CREATED workflow row. Returns (workflow, created). Idempotent by key."""
    settings = get_settings()
    enforcer.enforce(Action.WORKFLOW_WRITE, project_id=project_id)
    enforcer.enforce(Action.AGENT_RUN, project_id=project_id)
    text = (objective or "").strip()
    focus_text = (focus or "").strip()
    if not text:
        raise DynamismError(ErrorCode.VALIDATION_FAILED, 422, "Objective required", "The workflow objective must not be empty.")
    if len(text) > MAX_OBJECTIVE_CHARS:
        raise DynamismError(
            ErrorCode.VALIDATION_FAILED,
            422,
            "Objective too long",
            f"The workflow objective is limited to {MAX_OBJECTIVE_CHARS} characters.",
        )
    if len(focus_text) > 500:
        raise DynamismError(ErrorCode.VALIDATION_FAILED, 422, "Focus too long", "The focus is limited to 500 characters.")
    if idempotency_key:
        existing = session.execute(
            select(Workflow).where(Workflow.idempotency_key == idempotency_key)
        ).scalar_one_or_none()
        if existing is not None:
            if existing.project_id != project_id or existing.task_id != task_id or existing.objective != text:
                raise DynamismError(
                    ErrorCode.WORKFLOW_CONFLICT,
                    409,
                    "Idempotency key reused",
                    "This Idempotency-Key belongs to a different workflow request.",
                )
            enforcer.enforce(Action.WORKFLOW_READ, project_id=existing.project_id)
            return existing, False
    task = session.get(Task, task_id)
    if task is None or task.project_id != project_id:
        raise DynamismError(ErrorCode.NOT_FOUND, 404, "Task not found", "No such task in this project.")
    if conversation_id:
        conversation = session.get(Conversation, conversation_id)
        if conversation is None or conversation.status != "active":
            raise DynamismError(ErrorCode.NOT_FOUND, 404, "Conversation not found", "No such conversation.")
    limit = max(1, int(settings.orchestrator_max_parallel_tasks))
    requested = max_parallelism if max_parallelism is not None else limit
    if requested < 1 or requested > limit:
        raise DynamismError(
            ErrorCode.VALIDATION_FAILED,
            422,
            "Invalid parallelism",
            f"max_parallelism must be between 1 and {limit}.",
        )
    constraints: dict[str, Any] = {
        "require_approval": bool(require_approval),
        "max_parallelism": int(requested),
    }
    if extra_constraints:
        # Backend-owned constraints for a Phase 09 transformation workflow. They are
        # stored for the planner only; untrusted callers cannot set them through the
        # workflow API (WorkflowCreate has no such field).
        constraints.update(extra_constraints)
    workflow = Workflow(
        id=new_id("wf"),
        project_id=project_id,
        task_id=task.id,
        conversation_id=conversation_id,
        objective=text,
        focus=focus_text,
        constraints_json=_dumps(constraints),
        status=CREATED,
        plan_version=0,
        approval_state="NOT_REQUIRED",
        max_parallelism=int(requested),
        result_json=None,
        idempotency_key=idempotency_key,
    )
    session.add(workflow)
    session.flush()
    emit(
        session,
        EventType.WORKFLOW_CREATED,
        task_id=task.id,
        conversation_id=conversation_id,
        payload={
            "workflow_id": workflow.id,
            "project_id": project_id,
            "status": CREATED,
            "objective_chars": len(text),
            "approval_required": bool(require_approval),
        },
    )
    audit.record(
        session,
        action="workflow.created",
        resource_type="workflow",
        resource_id=workflow.id,
        payload={
            "workflow_id": workflow.id,
            "project_id": project_id,
            "task_id": task.id,
            "objective_chars": len(text),
            "max_parallelism": int(requested),
            "idempotent": bool(idempotency_key),
        },
    )
    return workflow, True


def plan_workflow_run(workflow_id: str, *, revision: bool = False) -> Workflow | None:
    """Run the planner and persist the validated plan in its own transactions."""
    with transaction() as session:
        workflow = session.get(Workflow, workflow_id)
        if workflow is None:
            return None
        if revision:
            if workflow.status not in {READY, AWAITING_APPROVAL}:
                raise DynamismError(
                    ErrorCode.WORKFLOW_NOT_READY,
                    409,
                    "Workflow cannot be revised",
                    "Only a workflow that has not started execution can be revised.",
                )
            if any(task.status != PENDING for task in workflow.tasks) or workflow.run_count > 0:
                raise DynamismError(
                    ErrorCode.WORKFLOW_CONFLICT,
                    409,
                    "Workflow already executed",
                    "A workflow cannot be revised after execution started.",
                )
        elif workflow.status != CREATED:
            raise DynamismError(
                ErrorCode.WORKFLOW_NOT_READY,
                409,
                "Workflow is not awaiting planning",
                f"The workflow is {workflow.status}.",
            )
        workflow.status = PLANNING

    result_payload: dict[str, Any] | None = None
    failure: tuple[str, str] | None = None
    try:
        with transaction() as session:
            workflow = session.get(Workflow, workflow_id)
            if workflow is None:
                return None
            settings = get_settings()
            registry = get_agent_registry()
            enforcer = _local_enforcer()
            workflow.status = VALIDATING
            planner_result = plan_workflow(
                session,
                workflow=workflow,
                registry=registry,
                enforcer=enforcer,
                settings=settings,
            )
            version = int(workflow.plan_version or 0) + 1
            tasks_spec = planner_result.tasks
            validation = planner_result.validation
            approval = planner_result.approval
            valid = bool(validation.get("valid"))
            for old in list(workflow.tasks):
                session.delete(old)
            session.flush()
            workflow.plan_version = version
            workflow.planner_mode = planner_result.planner_mode
            workflow.planner_is_mock = bool(planner_result.planner_is_mock)
            workflow.planner_warnings_json = _dumps(planner_result.warnings[:80])
            workflow.result_json = None
            workflow.error_code = None
            workflow.error_detail = None
            workflow.finished_at = None
            workflow.approved_by = None
            workflow.approved_at = None
            if valid:
                for index, spec in enumerate(tasks_spec, start=1):
                    task = WorkflowTask(
                        id=new_id("wft"),
                        workflow_id=workflow.id,
                        task_key=spec["key"],
                        ordinal=int(spec.get("ordinal") or index),
                        title=spec.get("title") or spec["key"],
                        purpose=spec.get("purpose") or "",
                        agent_id=spec["agent_id"],
                        agent_version=spec["agent_version"],
                        required=bool(spec.get("required", True)),
                        skills_json=_dumps(spec.get("skills") or []),
                        depends_on_json=_dumps(spec.get("depends_on") or []),
                        condition_json=_dumps(spec.get("condition") or {}),
                        input_refs_json=_dumps(spec.get("input_refs") or []),
                        on_dependency_failure=str(spec.get("on_dependency_failure") or "block"),
                        input_json=_dumps(spec.get("input") or {}),
                        output_contract_json=_dumps(spec.get("output_contract") or {}),
                        timeout_seconds=int(spec.get("timeout_seconds") or settings.orchestrator_task_timeout_seconds),
                        retry_policy_json=_dumps(spec.get("retry_policy") or {}),
                        status=PENDING,
                        executions_json="[]",
                        validation_json="{}",
                        warnings_json="[]",
                        blocked_by_json="[]",
                    )
                    session.add(task)
                required = bool(approval.get("required"))
                workflow.approval_required = required
                workflow.approval_state = "PENDING" if required else "NOT_REQUIRED"
                workflow.approval_reason = str(approval.get("reason") or "")
                workflow.status = AWAITING_APPROVAL if required else READY
            else:
                errors = validation.get("errors") or []
                first = errors[0] if errors else {"code": "PLAN_VALIDATION_FAILED", "detail": "The plan failed validation."}
                missing = planner_result.missing_capability or any(
                    str(item.get("code")) == "MISSING_CAPABILITY" for item in errors
                )
                code = "MISSING_CAPABILITY" if missing else "PLAN_VALIDATION_FAILED"
                detail = str(first.get("detail") or "The plan failed validation.")
                workflow.approval_required = False
                workflow.approval_state = "NOT_REQUIRED"
                workflow.approval_reason = ""
                workflow.status = BLOCKED if missing else FAILED
                workflow.error_code = code
                workflow.error_detail = _clip(detail, 500)
                workflow.finished_at = _now()
            plan_payload = build_plan_payload(
                version=version,
                objective=workflow.objective,
                focus=workflow.focus,
                planner_mode=planner_result.planner_mode,
                planner_is_mock=bool(planner_result.planner_is_mock),
                tasks=tasks_spec,
                validation=validation,
                approval=approval,
                limitations=planner_result.limitations,
                unsupported_operations=planner_result.unsupported_operations,
                max_parallelism=workflow.max_parallelism,
                settings=settings,
            )
            session.add(
                WorkflowPlan(
                    id=new_id("wfp"),
                    workflow_id=workflow.id,
                    version=version,
                    planner_mode=planner_result.planner_mode,
                    planner_is_mock=bool(planner_result.planner_is_mock),
                    plan_json=_dumps(plan_payload),
                    validation_json=_dumps(validation),
                )
            )
            emit_idempotent(
                session,
                EventType.WORKFLOW_PLAN_GENERATED,
                dedupe_key=f"wf:{workflow.id}:plan:v{version}",
                task_id=workflow.task_id,
                conversation_id=workflow.conversation_id,
                payload={
                    "workflow_id": workflow.id,
                    "project_id": workflow.project_id,
                    "plan_version": version,
                    "status": workflow.status,
                    "valid": valid,
                    "planner_mode": planner_result.planner_mode,
                    "planner_is_mock": bool(planner_result.planner_is_mock),
                    "approval_required": bool(workflow.approval_required),
                    "task_keys": [task["key"] for task in tasks_spec],
                    "parallel_groups": plan_payload["graph"]["parallel_groups"],
                    "errors": validation.get("errors", [])[:10],
                    "warnings": planner_result.warnings[:20],
                },
            )
            if workflow.status in {FAILED, BLOCKED}:
                emit_idempotent(
                    session,
                    EventType.WORKFLOW_FAILED if workflow.status == FAILED else EventType.WORKFLOW_BLOCKED,
                    dedupe_key=f"wf:{workflow.id}:terminal",
                    task_id=workflow.task_id,
                    conversation_id=workflow.conversation_id,
                    payload={
                        "workflow_id": workflow.id,
                        "project_id": workflow.project_id,
                        "status": workflow.status,
                        "error_code": workflow.error_code,
                        "reason": workflow.error_detail,
                    },
                )
            audit.record(
                session,
                action="workflow.plan.generated",
                resource_type="workflow",
                resource_id=workflow.id,
                payload={
                    "workflow_id": workflow.id,
                    "project_id": workflow.project_id,
                    "plan_version": version,
                    "valid": valid,
                    "planner_mode": planner_result.planner_mode,
                    "planner_is_mock": bool(planner_result.planner_is_mock),
                    "approval_required": bool(workflow.approval_required),
                    "task_count": len(tasks_spec),
                    "status": workflow.status,
                    "error_code": workflow.error_code,
                    "revision": bool(revision),
                },
            )
            result_payload = {"workflow": workflow}
    except DynamismError as exc:
        failure = (exc.code.value, exc.detail)
    except Exception as exc:  # noqa: BLE001 - planning failure is persisted honestly
        failure = ("INTERNAL_ERROR", f"Planning failed: {type(exc).__name__}")
    del result_payload

    if failure is not None:
        code, detail = failure
        with transaction() as session:
            workflow = session.get(Workflow, workflow_id)
            if workflow is None:
                return None
            if workflow.status not in WORKFLOW_TERMINAL:
                workflow.status = FAILED
                workflow.error_code = code
                workflow.error_detail = _clip(detail, 500)
                workflow.approval_required = False
                workflow.approval_state = "NOT_REQUIRED"
                workflow.finished_at = _now()
                emit_idempotent(
                    session,
                    EventType.WORKFLOW_FAILED,
                    dedupe_key=f"wf:{workflow.id}:terminal",
                    task_id=workflow.task_id,
                    conversation_id=workflow.conversation_id,
                    payload={
                        "workflow_id": workflow.id,
                        "project_id": workflow.project_id,
                        "status": FAILED,
                        "error_code": code,
                        "reason": workflow.error_detail,
                    },
                )
                audit.record(
                    session,
                    action="workflow.plan.failed",
                    resource_type="workflow",
                    resource_id=workflow.id,
                    payload={"workflow_id": workflow.id, "project_id": workflow.project_id, "error_code": code},
                )

    with transaction() as session:
        workflow = session.get(Workflow, workflow_id)
        if workflow is None:
            return None
        # Lifecycle completion: planning can end AWAITING_APPROVAL or READY.
        if workflow.status == AWAITING_APPROVAL or workflow.status == READY:
            pass
        return workflow


def approve_workflow(session: Session, workflow_id: str, enforcer: PolicyEnforcer, *, actor: str = "prf_local") -> Workflow:
    workflow = session.get(Workflow, workflow_id)
    if workflow is None:
        raise DynamismError(ErrorCode.NOT_FOUND, 404, "Workflow not found", "No such workflow.")
    enforcer.enforce(Action.WORKFLOW_APPROVE, project_id=workflow.project_id)
    if workflow.status != AWAITING_APPROVAL or workflow.approval_state != "PENDING":
        raise DynamismError(
            ErrorCode.APPROVAL_NOT_PENDING,
            409,
            "Approval is not pending",
            f"The workflow is {workflow.status} with approval state {workflow.approval_state}.",
        )
    if not allowed_workflow_transition(workflow.status, READY):
        raise DynamismError(ErrorCode.WORKFLOW_NOT_READY, 409, "Workflow not ready", "The plan cannot be approved now.")
    workflow.approval_state = "APPROVED"
    workflow.approved_by = actor[:60]
    workflow.approved_at = _now()
    workflow.status = READY
    emit_idempotent(
        session,
        EventType.WORKFLOW_PLAN_APPROVED,
        dedupe_key=f"wf:{workflow.id}:approval:v{workflow.plan_version}",
        task_id=workflow.task_id,
        conversation_id=workflow.conversation_id,
        payload={
            "workflow_id": workflow.id,
            "project_id": workflow.project_id,
            "plan_version": workflow.plan_version,
            "status": READY,
            "approval_state": "APPROVED",
            "approved_by": workflow.approved_by,
        },
    )
    audit.record(
        session,
        action="workflow.plan.approved",
        resource_type="workflow",
        resource_id=workflow.id,
        payload={
            "workflow_id": workflow.id,
            "project_id": workflow.project_id,
            "plan_version": workflow.plan_version,
            "approved_by": workflow.approved_by,
            "approval_reason": workflow.approval_reason,
        },
        actor=actor,
    )
    return workflow


def reject_workflow(session: Session, workflow_id: str, enforcer: PolicyEnforcer, *, actor: str = "prf_local") -> Workflow:
    workflow = session.get(Workflow, workflow_id)
    if workflow is None:
        raise DynamismError(ErrorCode.NOT_FOUND, 404, "Workflow not found", "No such workflow.")
    enforcer.enforce(Action.WORKFLOW_APPROVE, project_id=workflow.project_id)
    if workflow.status != AWAITING_APPROVAL or workflow.approval_state != "PENDING":
        raise DynamismError(
            ErrorCode.APPROVAL_NOT_PENDING,
            409,
            "Approval is not pending",
            f"The workflow is {workflow.status} with approval state {workflow.approval_state}.",
        )
    workflow.approval_state = "REJECTED"
    workflow.approved_by = actor[:60]
    workflow.approved_at = _now()
    workflow.status = CANCELLED
    workflow.finished_at = _now()
    for task in workflow.tasks:
        if task.status != CANCELLED_TASK:
            task.status = CANCELLED_TASK
            task.error_code = "PLAN_REJECTED"
            task.error_detail = "The plan was rejected during approval."
            task.finished_at = _now()
    emit_idempotent(
        session,
        EventType.WORKFLOW_PLAN_REJECTED,
        dedupe_key=f"wf:{workflow.id}:rejected:v{workflow.plan_version}",
        task_id=workflow.task_id,
        conversation_id=workflow.conversation_id,
        payload={
            "workflow_id": workflow.id,
            "project_id": workflow.project_id,
            "plan_version": workflow.plan_version,
            "status": CANCELLED,
            "approval_state": "REJECTED",
        },
    )
    audit.record(
        session,
        action="workflow.plan.rejected",
        resource_type="workflow",
        resource_id=workflow.id,
        payload={
            "workflow_id": workflow.id,
            "project_id": workflow.project_id,
            "plan_version": workflow.plan_version,
            "rejected_by": workflow.approved_by,
        },
        actor=actor,
    )
    return workflow


def revise_workflow(
    session: Session,
    workflow_id: str,
    enforcer: PolicyEnforcer,
    *,
    objective: str | None = None,
    focus: str | None = None,
    require_approval: bool | None = None,
) -> Workflow:
    workflow = session.get(Workflow, workflow_id)
    if workflow is None:
        raise DynamismError(ErrorCode.NOT_FOUND, 404, "Workflow not found", "No such workflow.")
    enforcer.enforce(Action.WORKFLOW_WRITE, project_id=workflow.project_id)
    if workflow.status not in {READY, AWAITING_APPROVAL}:
        raise DynamismError(
            ErrorCode.WORKFLOW_NOT_READY,
            409,
            "Workflow cannot be revised",
            "Only a workflow that has not started execution can be revised.",
        )
    if workflow.run_count > 0 or any(task.status != PENDING for task in workflow.tasks):
        raise DynamismError(
            ErrorCode.WORKFLOW_CONFLICT,
            409,
            "Workflow already executed",
            "A workflow cannot be revised after execution started.",
        )
    if objective is not None:
        text = objective.strip()
        if not text:
            raise DynamismError(ErrorCode.VALIDATION_FAILED, 422, "Objective required", "The workflow objective must not be empty.")
        if len(text) > MAX_OBJECTIVE_CHARS:
            raise DynamismError(ErrorCode.VALIDATION_FAILED, 422, "Objective too long", f"The objective is limited to {MAX_OBJECTIVE_CHARS} characters.")
        workflow.objective = text
    if focus is not None:
        if len(focus.strip()) > 500:
            raise DynamismError(ErrorCode.VALIDATION_FAILED, 422, "Focus too long", "The focus is limited to 500 characters.")
        workflow.focus = focus.strip()
    constraints = _loads(workflow.constraints_json, {})
    if not isinstance(constraints, dict):
        constraints = {}
    if require_approval is not None:
        constraints["require_approval"] = bool(require_approval)
    workflow.constraints_json = _dumps(constraints)
    workflow.approval_required = False
    workflow.approval_state = "NOT_REQUIRED"
    workflow.approval_reason = ""
    workflow.approved_by = None
    workflow.approved_at = None
    workflow.result_json = None
    workflow.error_code = None
    workflow.error_detail = None
    return workflow


def prepare_execute(session: Session, workflow_id: str, enforcer: PolicyEnforcer) -> Workflow:
    workflow = session.get(Workflow, workflow_id)
    if workflow is None:
        raise DynamismError(ErrorCode.NOT_FOUND, 404, "Workflow not found", "No such workflow.")
    enforcer.enforce(Action.WORKFLOW_WRITE, project_id=workflow.project_id)
    enforcer.enforce(Action.AGENT_RUN, project_id=workflow.project_id)
    if workflow.approval_required and workflow.approval_state != "APPROVED":
        raise DynamismError(
            ErrorCode.APPROVAL_REQUIRED,
            409,
            "Approval required",
            "The plan requires approval before execution.",
        )
    if workflow.status != READY:
        raise DynamismError(
            ErrorCode.WORKFLOW_NOT_READY,
            409,
            "Workflow not ready",
            f"The workflow is {workflow.status}. It must be READY before execution.",
        )
    if not allowed_workflow_transition(workflow.status, RUNNING):
        raise DynamismError(ErrorCode.WORKFLOW_NOT_READY, 409, "Workflow not ready", "The workflow cannot start.")
    if not workflow.tasks:
        raise DynamismError(ErrorCode.WORKFLOW_NOT_READY, 409, "Workflow not ready", "The workflow has no tasks.")
    workflow.status = RUNNING
    workflow.run_count = int(workflow.run_count or 0) + 1
    workflow.pause_requested = False
    workflow.cancel_requested = False
    workflow.result_json = None
    workflow.error_code = None
    workflow.error_detail = None
    workflow.finished_at = None
    if workflow.started_at is None:
        workflow.started_at = _now()
    emit_idempotent(
        session,
        EventType.WORKFLOW_STARTED,
        dedupe_key=f"wf:{workflow.id}:started:r{workflow.run_count}",
        task_id=workflow.task_id,
        conversation_id=workflow.conversation_id,
        payload={
            "workflow_id": workflow.id,
            "project_id": workflow.project_id,
            "status": RUNNING,
            "plan_version": workflow.plan_version,
            "run_count": workflow.run_count,
            "max_parallelism": workflow.max_parallelism,
        },
    )
    audit.record(
        session,
        action="workflow.started",
        resource_type="workflow",
        resource_id=workflow.id,
        payload={
            "workflow_id": workflow.id,
            "project_id": workflow.project_id,
            "plan_version": workflow.plan_version,
            "run_count": workflow.run_count,
            "max_parallelism": workflow.max_parallelism,
        },
    )
    return workflow


def pause_workflow(session: Session, workflow_id: str, enforcer: PolicyEnforcer) -> Workflow:
    workflow = session.get(Workflow, workflow_id)
    if workflow is None:
        raise DynamismError(ErrorCode.NOT_FOUND, 404, "Workflow not found", "No such workflow.")
    enforcer.enforce(Action.WORKFLOW_WRITE, project_id=workflow.project_id)
    if workflow.status == PAUSED:
        return workflow
    if workflow.status != RUNNING:
        raise DynamismError(
            ErrorCode.WORKFLOW_NOT_READY,
            409,
            "Workflow not running",
            f"Only a running workflow can be paused (current state: {workflow.status}).",
        )
    workflow.pause_requested = True
    audit.record(
        session,
        action="workflow.pause_requested",
        resource_type="workflow",
        resource_id=workflow.id,
        payload={"workflow_id": workflow.id, "project_id": workflow.project_id},
    )
    return workflow


def resume_workflow(session: Session, workflow_id: str, enforcer: PolicyEnforcer) -> Workflow:
    workflow = session.get(Workflow, workflow_id)
    if workflow is None:
        raise DynamismError(ErrorCode.NOT_FOUND, 404, "Workflow not found", "No such workflow.")
    enforcer.enforce(Action.WORKFLOW_WRITE, project_id=workflow.project_id)
    if workflow.status != PAUSED:
        raise DynamismError(
            ErrorCode.WORKFLOW_NOT_READY,
            409,
            "Workflow not paused",
            f"Only a paused workflow can be resumed (current state: {workflow.status}).",
        )
    if not allowed_workflow_transition(workflow.status, RUNNING):
        raise DynamismError(ErrorCode.WORKFLOW_NOT_READY, 409, "Workflow not ready", "The workflow cannot resume.")
    workflow.pause_requested = False
    workflow.status = RUNNING
    emit_idempotent(
        session,
        EventType.WORKFLOW_RESUMED,
        dedupe_key=f"wf:{workflow.id}:resumed:r{workflow.run_count}:v{workflow.plan_version}:c{len(workflow.checkpoints)}",
        task_id=workflow.task_id,
        conversation_id=workflow.conversation_id,
        payload={
            "workflow_id": workflow.id,
            "project_id": workflow.project_id,
            "status": RUNNING,
            "recovery": True,
        },
    )
    audit.record(
        session,
        action="workflow.resumed",
        resource_type="workflow",
        resource_id=workflow.id,
        payload={"workflow_id": workflow.id, "project_id": workflow.project_id},
    )
    return workflow


def cancel_workflow(session: Session, workflow_id: str, enforcer: PolicyEnforcer) -> Workflow:
    workflow = session.get(Workflow, workflow_id)
    if workflow is None:
        raise DynamismError(ErrorCode.NOT_FOUND, 404, "Workflow not found", "No such workflow.")
    enforcer.enforce(Action.WORKFLOW_CANCEL, project_id=workflow.project_id)
    if workflow.status in WORKFLOW_TERMINAL:
        return workflow
    workflow.cancel_requested = True
    workflow.pause_requested = False
    workflow.cancel_requested = True
    if allowed_workflow_transition(workflow.status, "CANCELLING"):
        workflow.status = "CANCELLING"
    return workflow


def result_for(session: Session, workflow_id: str, enforcer: PolicyEnforcer) -> dict[str, Any]:
    workflow = load_workflow(session, workflow_id, enforcer)
    if workflow.status not in WORKFLOW_TERMINAL or not workflow.result_json:
        raise DynamismError(
            ErrorCode.WORKFLOW_NOT_READY,
            409,
            "Result not available",
            f"The workflow is {workflow.status}. A result exists only after a terminal state.",
        )
    payload = _loads(workflow.result_json, None)
    if not isinstance(payload, dict):
        raise DynamismError(ErrorCode.WORKFLOW_NOT_READY, 409, "Result not available", "The stored result is unreadable.")
    return payload


def checkpoints_for(session: Session, workflow_id: str, enforcer: PolicyEnforcer) -> list[WorkflowCheckpoint]:
    load_workflow(session, workflow_id, enforcer)
    return list(
        session.execute(
            select(WorkflowCheckpoint)
            .where(WorkflowCheckpoint.workflow_id == workflow_id)
            .order_by(WorkflowCheckpoint.version.asc())
        )
        .scalars()
        .all()
    )


def list_workflows(
    session: Session,
    enforcer: PolicyEnforcer,
    *,
    project_id: str | None = None,
    task_id: str | None = None,
    status: str | None = None,
    limit: int = 50,
) -> list[Workflow]:
    enforcer.enforce(Action.WORKFLOW_READ)
    statement = select(Workflow).order_by(Workflow.created_at.desc(), Workflow.id.desc())
    scope = enforcer.principal.project_scope
    if scope is not None:
        statement = statement.where(Workflow.project_id.in_(sorted(scope)))
    if project_id:
        enforcer.enforce(Action.WORKFLOW_READ, project_id=project_id)
        statement = statement.where(Workflow.project_id == project_id)
    if task_id:
        task = session.get(Task, task_id)
        if task is None:
            raise DynamismError(ErrorCode.NOT_FOUND, 404, "Task not found", "No such task.")
        enforcer.enforce(Action.WORKFLOW_READ, project_id=task.project_id)
        if project_id and task.project_id != project_id:
            raise DynamismError(ErrorCode.NOT_FOUND, 404, "Task not found", "No such task in this project.")
        statement = statement.where(Workflow.task_id == task_id)
    if status:
        normalized = status.upper()
        if normalized not in WORKFLOW_STATES:
            raise DynamismError(ErrorCode.VALIDATION_FAILED, 422, "Invalid status", "Unknown workflow status filter.")
        statement = statement.where(Workflow.status == normalized)
    return list(session.execute(statement.limit(max(1, min(limit, 200)))).scalars().all())


def require_workflow(session: Session, workflow_id: str, enforcer: PolicyEnforcer) -> Workflow:
    return load_workflow(session, workflow_id, enforcer)
