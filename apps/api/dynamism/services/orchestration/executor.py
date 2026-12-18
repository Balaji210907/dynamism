"""In-process workflow coordinator and bounded task workers.

One daemon coordinator thread per running workflow propagates dependencies, submits
ready tasks to a bounded thread pool, applies the process-wide admission gate, watches
pause/cancel/timeout flags, recovers interrupted state and finalises the result. No new
job queue or broker is introduced; task outputs stay in Phase 07 execution rows.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import logging
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ...context import get_agent_registry, get_settings
from ...db.models import (
    AgentExecution,
    Conversation,
    Workflow,
    WorkflowCheckpoint,
    WorkflowPlan,
    WorkflowTask,
)
from ...db.session import session_scope, transaction
from ...errors import DynamismError
from ..agents import runtime as agent_runtime
from ..agents.runtime import execute_agent
from ..agents.schemas import ManifestError, strict_validate
from ..assistant.service import finish_turn
from ..events.service import EventType, emit_idempotent
from ..security import audit
from ..security.policy import PolicyEnforcer, local_principal
from . import admission
from .aggregation import aggregate_workflow
from .contracts import (
    CANCELLED,
    CANCELLED_TASK,
    CANCELLING,
    FAILED,
    PAUSED,
    PENDING,
    QUEUED,
    RETRYABLE_CODES,
    RETRYING,
    RUNNING,
    SKIPPED,
    SUCCEEDED_WITH_WARNINGS,
    TASK_ACTIVE,
    TASK_BLOCKED,
    TASK_FAILED,
    TASK_READY,
    TASK_RUNNING,
    TASK_SUCCEEDED,
    TASK_SUCCESS,
    TASK_TERMINAL,
    WORKFLOW_TERMINAL,
    allowed_workflow_transition,
    task_failure_status,
)
from .graph import dependency_state

log = logging.getLogger("dynamism.orchestration")

_RUNNING: set[str] = set()
_RUNNING_LOCK = threading.Lock()
_CHECKPOINT_LOCK = threading.Lock()
_POLL_SECONDS = 0.03
_RETRY_BACKOFF_SECONDS = 0.05
# Provenance labels that do not reduce task quality; they stay in warnings and results.
INFORMATIONAL_WARNINGS = {"MOCK_RUNTIME_USED"}
BLOCKED_CODES = {
    "AGENT_NOT_READY",
    "AGENT_VERSION_CHANGED",
    "FORBIDDEN",
    "PROJECT_SCOPE_DENIED",
    "TOOL_DENIED",
    "SKILL_DISABLED",
    "SKILL_NOT_FOUND",
    "SKILL_INCOMPATIBLE",
    "CAPABILITY_UNAVAILABLE",
    "MISSING_CAPABILITY",
}


def _now() -> datetime:
    return datetime.now(UTC)


def _iso(value: datetime | None) -> str | None:
    return value.isoformat().replace("+00:00", "Z") if value else None


def _elapsed_ms(later: datetime, earlier: datetime | None) -> float:
    """SQLite returns naive datetimes; compare both sides as UTC."""
    if earlier is None:
        return 0.0
    left = later if later.tzinfo is not None else later.replace(tzinfo=UTC)
    right = earlier if earlier.tzinfo is not None else earlier.replace(tzinfo=UTC)
    return max(0.0, (left - right).total_seconds() * 1000)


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


def _active_runner(workflow_id: str) -> bool:
    with _RUNNING_LOCK:
        return workflow_id in _RUNNING


def _task_spec(task: WorkflowTask) -> dict[str, Any]:
    return {
        "key": task.task_key,
        "depends_on": _loads(task.depends_on_json, []),
        "condition": _loads(task.condition_json, {}),
        "required": bool(task.required),
        "on_dependency_failure": task.on_dependency_failure,
    }


def _write_checkpoint(session: Session, workflow: Workflow, reason: str) -> WorkflowCheckpoint | None:
    """Store a content-free snapshot. Never contains source text or task outputs."""
    with _CHECKPOINT_LOCK:
        highest = session.execute(
            select(func.max(WorkflowCheckpoint.version)).where(
                WorkflowCheckpoint.workflow_id == workflow.id
            )
        ).scalar_one()
        version = int(highest or 0) + 1
        tasks = sorted(workflow.tasks, key=lambda item: item.ordinal)
        state = {
            "workflow_id": workflow.id,
            "project_id": workflow.project_id,
            "task_id": workflow.task_id,
            "status": workflow.status,
            "plan_version": workflow.plan_version,
            "approval_state": workflow.approval_state,
            "run_count": workflow.run_count,
            "captured_at": _now().isoformat(),
            "tasks": [
                {
                    "key": task.task_key,
                    "status": task.status,
                    "attempt": task.attempt,
                    "required": bool(task.required),
                    "execution_id": task.execution_id,
                    "output_sha256": task.output_sha256,
                    "error_code": task.error_code,
                }
                for task in tasks
            ],
            "result_sha256": hashlib.sha256((workflow.result_json or "").encode("utf-8")).hexdigest()
            if workflow.result_json
            else None,
            "note": "Content-free checkpoint: keys, states, references and hashes only.",
        }
        checkpoint = WorkflowCheckpoint(
            id=f"wcp_{workflow.id.split('_', 1)[-1]}_{version:04d}"[:40],
            workflow_id=workflow.id,
            version=version,
            reason=reason,
            state_json=_dumps(state),
            created_at=_now(),
        )
        session.add(checkpoint)
        session.flush()
        return checkpoint


def _execution_valid(
    session: Session,
    *,
    workflow: Workflow,
    task: WorkflowTask,
    execution: AgentExecution | None,
    expected_sha: str | None = None,
) -> tuple[bool, str]:
    """Verify that a stored execution is a real, matching, schema-valid success."""
    if execution is None:
        return False, "EXECUTION_MISSING"
    if execution.project_id != workflow.project_id or execution.task_id != workflow.task_id:
        return False, "EXECUTION_SCOPE_MISMATCH"
    if execution.agent_id != task.agent_id or execution.agent_version != task.agent_version:
        return False, "AGENT_VERSION_CHANGED"
    if execution.status not in {"SUCCEEDED", "PARTIAL"}:
        return False, execution.error_code or "EXECUTION_NOT_SUCCESSFUL"
    if not execution.output_json:
        return False, "OUTPUT_MISSING"
    digest = hashlib.sha256(execution.output_json.encode("utf-8")).hexdigest()
    if execution.output_sha256 and execution.output_sha256 != digest:
        return False, "OUTPUT_HASH_MISMATCH"
    if expected_sha and expected_sha != digest:
        return False, "OUTPUT_HASH_MISMATCH"
    output = _loads(execution.output_json, None)
    if not isinstance(output, dict):
        return False, "OUTPUT_SCHEMA_INVALID"
    registry = get_agent_registry()
    loaded = registry.get(task.agent_id)
    if loaded is None:
        return False, "AGENT_NOT_FOUND"
    try:
        strict_validate(output, loaded.manifest.output_schema)
    except ManifestError:
        return False, "OUTPUT_SCHEMA_INVALID"
    return True, ""


def _record_execution_ref(task: WorkflowTask, execution_id: str, status: str, error_code: str | None) -> None:
    refs = _loads(task.executions_json, [])
    if not isinstance(refs, list):
        refs = []
    if not any(isinstance(item, dict) and item.get("execution_id") == execution_id for item in refs):
        refs.append(
            {
                "execution_id": execution_id,
                "status": status,
                "error_code": error_code,
                "attempt": task.attempt,
                "finished_at": _now().isoformat(),
            }
        )
    task.executions_json = _dumps(refs[-20:])


def _execute_in_thread(
    *,
    workflow_id: str,
    task_key: str,
    agent_id: str,
    project_id: str,
    task_id: str,
    instruction: str,
    focus: str | None,
    idempotency_key: str,
    timeout_seconds: int,
) -> dict[str, Any]:
    """Run one Phase 07 execution in a daemon thread so a wall-clock timeout can fire."""
    outcome: dict[str, Any] = {}

    def target() -> None:
        session = session_scope()
        try:
            execution = execute_agent(
                session,
                get_agent_registry(),
                agent_id=agent_id,
                project_id=project_id,
                task_id=task_id,
                instruction=instruction,
                focus=focus,
                manual_skills=[],
                auto_add=False,
                exclude_skills=[],
                enforcer=_local_enforcer(),
                router=__import__(
                    "dynamism.services.orchestration.providers", fromlist=["router_provider"]
                ).router_provider(),
                request_id=f"wf_{workflow_id[-12:]}_{task_key}"[:64],
                idempotency_key=idempotency_key[:80],
            )
            # execute_agent leaves the final commit to the request session; this worker
            # owns its session, so it must commit the completion record itself.
            session.commit()
            outcome["execution_id"] = execution.id
            outcome["status"] = execution.status
        except DynamismError as exc:
            session.rollback()
            outcome["code"] = exc.code.value
            outcome["detail"] = exc.detail
        except Exception as exc:  # noqa: BLE001 - worker reports any failure honestly
            session.rollback()
            outcome["code"] = "INTERNAL_ERROR"
            outcome["detail"] = type(exc).__name__
        finally:
            session.close()

    thread = threading.Thread(target=target, name=f"wf-exec-{task_key}", daemon=True)
    thread.start()
    thread.join(timeout=max(0.05, float(timeout_seconds)))
    if thread.is_alive():
        execution_id = _find_execution_by_key(idempotency_key)
        if execution_id:
            _mark_execution_timed_out(execution_id)
        return {"timeout": True, "execution_id": execution_id, "code": "TASK_TIMEOUT", "detail": "The task exceeded its time limit."}
    return outcome


def _find_execution_by_key(idempotency_key: str) -> str | None:
    try:
        with transaction() as session:
            row = session.execute(
                select(AgentExecution.id).where(AgentExecution.idempotency_key == idempotency_key[:80])
            ).scalar_one_or_none()
            return row
    except Exception:  # noqa: BLE001 - best effort lookup
        return None


def _mark_execution_timed_out(execution_id: str) -> None:
    try:
        agent_runtime.CANCELS.cancel(execution_id)
        with transaction() as session:
            execution = session.get(AgentExecution, execution_id)
            if execution is None or execution.status in {"SUCCEEDED", "PARTIAL", "FAILED", "BLOCKED", "CANCELLED"}:
                return
            execution.status = "FAILED"
            execution.error_code = "TASK_TIMEOUT"
            execution.error_detail = "The orchestrated task exceeded its wall-clock time limit."
            execution.finished_at = _now()
            audit.record(
                session,
                action="agent.timed_out",
                resource_type="agent_execution",
                resource_id=execution.id,
                payload={"execution_id": execution.id, "project_id": execution.project_id},
            )
    except Exception:  # noqa: BLE001 - timeout marking is best effort
        log.warning("could not mark execution %s as timed out", execution_id, exc_info=True)


def _task_cancelled(session: Session, workflow: Workflow, task: WorkflowTask) -> bool:
    if workflow.cancel_requested or workflow.status == CANCELLING:
        if task.status not in TASK_TERMINAL:
            task.status = CANCELLED_TASK
            task.error_code = "WORKFLOW_CANCELLED"
            task.error_detail = "The workflow was cancelled."
            task.finished_at = _now()
            task.blocked_by_json = "[]"
            emit_idempotent(
                session,
                EventType.WORKFLOW_TASK_FAILED,
                dedupe_key=f"wf:{workflow.id}:task:{task.task_key}:cancelled",
                task_id=workflow.task_id,
                conversation_id=workflow.conversation_id,
                payload={
                    "workflow_id": workflow.id,
                    "task_key": task.task_key,
                    "status": CANCELLED_TASK,
                    "error_code": "WORKFLOW_CANCELLED",
                },
            )
            audit.record(
                session,
                action="workflow.task.cancelled",
                resource_type="workflow_task",
                resource_id=task.id,
                payload={"workflow_id": workflow.id, "project_id": workflow.project_id, "task_key": task.task_key},
            )
        return True
    return False


def _run_task(workflow_id: str, task_key: str) -> None:
    """Worker entry point: bounded admission, retries, timeout, contract re-validation."""
    admitted = False
    try:
        settings = get_settings()
        registry = get_agent_registry()
        with transaction() as session:
            workflow = session.get(Workflow, workflow_id)
            if workflow is None:
                return
            task = next((item for item in workflow.tasks if item.task_key == task_key), None)
            if task is None or task.status in TASK_TERMINAL:
                return
            if _task_cancelled(session, workflow, task):
                return
            if workflow.status != RUNNING:
                return
            queued_at = task.queued_at
            if task.status not in {QUEUED, TASK_READY, PENDING}:
                return
        admission.acquire()
        admitted = True
        started = _now()
        with transaction() as session:
            workflow = session.get(Workflow, workflow_id)
            task = next((item for item in workflow.tasks if item.task_key == task_key), None)
            if workflow is None or task is None or task.status in TASK_TERMINAL:
                return
            if _task_cancelled(session, workflow, task):
                return
            if workflow.status != RUNNING:
                return
            task.status = TASK_RUNNING
            task.started_at = started
            task.finished_at = None
            task.error_code = None
            task.error_detail = None
            task.blocked_by_json = "[]"
            task.queue_ms = _elapsed_ms(started, queued_at)
        # Validate readiness at execution time (an agent or skill may have been disabled
        # between planning and execution).
        loaded = registry.get(task.agent_id)
        pre_code = ""
        pre_detail = ""
        if loaded is None:
            pre_code, pre_detail = "AGENT_NOT_FOUND", "The planned agent is no longer registered."
        elif loaded.manifest.version != task.agent_version:
            pre_code, pre_detail = "AGENT_VERSION_CHANGED", "The agent version changed after planning."
        elif not registry.can_execute(task.agent_id):
            pre_code, pre_detail = "AGENT_NOT_READY", f"Agent {task.agent_id} is {registry.state(task.agent_id)}."
        else:
            for skill_id in [*loaded.manifest.skills.required, *_loads(task.skills_json, [])]:
                if registry.skills.state(skill_id) != "ACTIVE":
                    pre_code, pre_detail = "SKILL_DISABLED", f"Skill {skill_id} is {registry.skills.state(skill_id)}."
                    break
        input_payload = _loads(task.input_json, {})
        instruction = str(input_payload.get("instruction") or "") or workflow.objective
        focus = input_payload.get("focus")
        policy = _loads(task.retry_policy_json, {})
        max_attempts = max(1, min(int(policy.get("max_attempts", settings.orchestrator_max_task_attempts)), int(settings.orchestrator_max_task_attempts)))
        timeout_seconds = max(1, min(int(task.timeout_seconds or settings.orchestrator_task_timeout_seconds), int(settings.orchestrator_task_timeout_seconds)))

        outcome = {"code": pre_code, "detail": pre_detail, "pre_execution": True} if pre_code else {}
        while True:
            if outcome.get("pre_execution"):
                attempt = task.attempt
            else:
                with transaction() as session:
                    workflow = session.get(Workflow, workflow_id)
                    task = next((item for item in workflow.tasks if item.task_key == task_key), None)
                    if task is None or task.status in TASK_TERMINAL:
                        return
                    if _task_cancelled(session, workflow, task):
                        return
                    if workflow.status != RUNNING:
                        return
                    task.status = TASK_RUNNING
                    task.attempt += 1
                    attempt = task.attempt
                idempotency_key = f"wf:{workflow_id}:{task_key}:a{attempt}"
                outcome = _execute_in_thread(
                    workflow_id=workflow_id,
                    task_key=task_key,
                    agent_id=task.agent_id,
                    project_id=workflow.project_id,
                    task_id=workflow.task_id,
                    instruction=instruction,
                    focus=focus if isinstance(focus, str) else None,
                    idempotency_key=idempotency_key,
                    timeout_seconds=timeout_seconds,
                )

            retryable = False
            failure_status = TASK_FAILED
            error_code: str | None = None
            error_detail: str | None = None
            warnings: list[str] = []
            execution: AgentExecution | None = None

            if outcome.get("timeout"):
                error_code = "TASK_TIMEOUT"
                error_detail = "The task exceeded its wall-clock time limit."
                retryable = True
                with transaction() as session:
                    task_row = next((item for item in session.get(Workflow, workflow_id).tasks if item.task_key == task_key), None)
                    if task_row is not None and outcome.get("execution_id"):
                        _record_execution_ref(task_row, str(outcome["execution_id"]), "FAILED", error_code)
            elif outcome.get("pre_execution") or "execution_id" not in outcome and "status" not in outcome:
                error_code = str(outcome.get("code") or "INTERNAL_ERROR")
                error_detail = str(outcome.get("detail") or "The task could not be executed.")
                retryable = error_code in RETRYABLE_CODES and error_code != "TASK_TIMEOUT" and attempt < max_attempts
                if error_code in BLOCKED_CODES:
                    failure_status = TASK_BLOCKED
            else:
                execution_id = str(outcome.get("execution_id") or "")
                with transaction() as session:
                    execution = session.get(AgentExecution, execution_id) if execution_id else None
                    workflow = session.get(Workflow, workflow_id)
                    task_row = next((item for item in workflow.tasks if item.task_key == task_key), None)
                    if task_row is None:
                        return
                    if _task_cancelled(session, workflow, task_row):
                        return
                    if task_row.status in TASK_TERMINAL:
                        return
                    _record_execution_ref(task_row, execution_id, str(outcome.get("status") or "FAILED"), execution.error_code if execution else outcome.get("code"))
                    if execution is None:
                        error_code = str(outcome.get("code") or "EXECUTION_MISSING")
                        error_detail = str(outcome.get("detail") or "No execution record was created.")
                        retryable = error_code in RETRYABLE_CODES
                    elif execution.status in {"SUCCEEDED", "PARTIAL"}:
                        valid, reason_code = _execution_valid(session, workflow=workflow, task=task_row, execution=execution)
                        if valid:
                            output = _loads(execution.output_json, {})
                            validation = _loads(execution.validation_json, {})
                            execution_warnings = _loads(execution.warnings_json, [])
                            if isinstance(execution_warnings, list):
                                warnings.extend(str(item) for item in execution_warnings if item)
                            contract = _loads(task_row.output_contract_json, {})
                            citations = validation.get("citations") if isinstance(validation, dict) else []
                            if contract.get("require_citations") and not citations:
                                warnings.append("NO_VALIDATED_CITATIONS")
                            significant = [item for item in warnings if item not in INFORMATIONAL_WARNINGS]
                            succeeded_status = TASK_SUCCEEDED
                            if execution.status == "PARTIAL":
                                succeeded_status = SUCCEEDED_WITH_WARNINGS
                                if "EXECUTION_PARTIAL" not in warnings:
                                    warnings.append("EXECUTION_PARTIAL")
                            elif significant:
                                succeeded_status = SUCCEEDED_WITH_WARNINGS
                            task_row.status = succeeded_status
                            task_row.execution_id = execution.id
                            task_row.validation_json = execution.validation_json or "{}"
                            task_row.output_sha256 = hashlib.sha256((execution.output_json or "").encode("utf-8")).hexdigest()
                            task_row.warnings_json = _dumps(list(dict.fromkeys(warnings))[:40])
                            task_row.error_code = None
                            task_row.error_detail = None
                            task_row.blocked_by_json = "[]"
                            finished = _now()
                            task_row.finished_at = finished
                            task_row.duration_ms = _elapsed_ms(finished, task_row.started_at or started)
                            emit_idempotent(
                                session,
                                EventType.WORKFLOW_TASK_COMPLETED,
                                dedupe_key=f"wf:{workflow.id}:task:{task_key}:completed:a{attempt}",
                                task_id=workflow.task_id,
                                conversation_id=workflow.conversation_id,
                                payload={
                                    "workflow_id": workflow.id,
                                    "task_key": task_key,
                                    "agent_id": task_row.agent_id,
                                    "status": succeeded_status,
                                    "execution_id": execution.id,
                                    "output_sha256": task_row.output_sha256,
                                    "attempts": attempt,
                                    "duration_ms": round(task_row.duration_ms, 2),
                                    "queue_ms": round(task_row.queue_ms, 2),
                                    "error_code": None,
                                },
                            )
                            audit.record(
                                session,
                                action="workflow.task.completed",
                                resource_type="workflow_task",
                                resource_id=task_row.id,
                                payload={
                                    "workflow_id": workflow.id,
                                    "project_id": workflow.project_id,
                                    "task_key": task_key,
                                    "agent_id": task_row.agent_id,
                                    "agent_version": task_row.agent_version,
                                    "execution_id": execution.id,
                                    "status": succeeded_status,
                                    "attempts": attempt,
                                    "duration_ms": round(task_row.duration_ms, 2),
                                },
                            )
                            _append_validation_summary(task_row, output)
                            _write_checkpoint(session, workflow, "task_completed")
                            return
                        error_code = reason_code or "OUTPUT_CONTRACT_FAILED"
                        error_detail = f"The stored result failed contract validation ({error_code})."
                        failure_status = TASK_FAILED
                        retryable = False
                    else:
                        error_code = execution.error_code or "TASK_FAILED"
                        error_detail = execution.error_detail or "The agent execution did not succeed."
                        # Retryable runtime errors (for example a temporarily unreachable
                        # local model) are retried even when the agent runtime marked the
                        # execution BLOCKED. Permanent blocks are never retried.
                        retryable = error_code in RETRYABLE_CODES
                        block_code = error_code in BLOCKED_CODES or (
                            execution.status == "BLOCKED" and not retryable
                        )
                        failure_status = TASK_BLOCKED if block_code else task_failure_status(execution.status)
                        if retryable:
                            failure_status = TASK_FAILED

            # Failure path (retry or finalise).
            with transaction() as session:
                workflow = session.get(Workflow, workflow_id)
                task_row = next((item for item in workflow.tasks if item.task_key == task_key), None)
                if task_row is None or task_row.status in TASK_TERMINAL:
                    return
                if _task_cancelled(session, workflow, task_row):
                    return
                if workflow.status != RUNNING:
                    return
                if retryable and attempt < max_attempts:
                    task_row.status = RETRYING
                    task_row.error_code = error_code
                    task_row.error_detail = _clip(error_detail, 500)
                    emit_idempotent(
                        session,
                        EventType.WORKFLOW_TASK_RETRIED,
                        dedupe_key=f"wf:{workflow.id}:task:{task_key}:retried:a{attempt}",
                        task_id=workflow.task_id,
                        conversation_id=workflow.conversation_id,
                        payload={
                            "workflow_id": workflow.id,
                            "task_key": task_key,
                            "attempt": attempt,
                            "max_attempts": max_attempts,
                            "error_code": error_code,
                        },
                    )
                    audit.record(
                        session,
                        action="workflow.task.retried",
                        resource_type="workflow_task",
                        resource_id=task_row.id,
                        payload={
                            "workflow_id": workflow.id,
                            "project_id": workflow.project_id,
                            "task_key": task_key,
                            "attempt": attempt,
                            "error_code": error_code,
                        },
                    )
                    retry_after = True
                else:
                    retry_after = False
                    if failure_status not in {TASK_BLOCKED, CANCELLED_TASK}:
                        failure_status = TASK_FAILED
                    task_row.status = failure_status
                    task_row.error_code = error_code
                    task_row.error_detail = _clip(error_detail, 500)
                    task_row.warnings_json = _dumps(list(dict.fromkeys(warnings))[:40])
                    finished = _now()
                    task_row.finished_at = finished
                    task_row.duration_ms = _elapsed_ms(finished, task_row.started_at or started)
                    event_type = (
                        EventType.WORKFLOW_TASK_BLOCKED if failure_status == TASK_BLOCKED else EventType.WORKFLOW_TASK_FAILED
                    )
                    emit_idempotent(
                        session,
                        event_type,
                        dedupe_key=f"wf:{workflow.id}:task:{task_key}:failed:a{attempt}",
                        task_id=workflow.task_id,
                        conversation_id=workflow.conversation_id,
                        payload={
                            "workflow_id": workflow.id,
                            "task_key": task_key,
                            "status": failure_status,
                            "error_code": error_code,
                            "attempts": attempt,
                            "duration_ms": round(task_row.duration_ms, 2),
                        },
                    )
                    audit.record(
                        session,
                        action="workflow.task.failed",
                        resource_type="workflow_task",
                        resource_id=task_row.id,
                        payload={
                            "workflow_id": workflow.id,
                            "project_id": workflow.project_id,
                            "task_key": task_key,
                            "agent_id": task_row.agent_id,
                            "status": failure_status,
                            "error_code": error_code,
                            "attempts": attempt,
                        },
                    )
                    _write_checkpoint(session, workflow, "task_failed")
                    return
            if retry_after:
                time.sleep(_RETRY_BACKOFF_SECONDS * attempt)
                with transaction() as session:
                    workflow = session.get(Workflow, workflow_id)
                    task_row = next((item for item in workflow.tasks if item.task_key == task_key), None)
                    if task_row is None or task_row.status in TASK_TERMINAL:
                        return
                    if _task_cancelled(session, workflow, task_row):
                        return
                    if workflow.status != RUNNING:
                        return
                outcome = {}
                continue
            return
    except Exception:  # noqa: BLE001 - a worker crash must not kill the coordinator silently
        log.exception("workflow task worker failed: workflow=%s task=%s", workflow_id, task_key)
        try:
            with transaction() as session:
                workflow = session.get(Workflow, workflow_id)
                if workflow is not None:
                    task = next((item for item in workflow.tasks if item.task_key == task_key), None)
                    if task is not None and task.status not in TASK_TERMINAL:
                        task.status = TASK_FAILED
                        task.error_code = "INTERNAL_ERROR"
                        task.error_detail = "The task worker stopped unexpectedly."
                        task.finished_at = _now()
                        emit_idempotent(
                            session,
                            EventType.WORKFLOW_TASK_FAILED,
                            dedupe_key=f"wf:{workflow.id}:task:{task_key}:worker-crash",
                            task_id=workflow.task_id,
                            conversation_id=workflow.conversation_id,
                            payload={
                                "workflow_id": workflow.id,
                                "task_key": task_key,
                                "status": TASK_FAILED,
                                "error_code": "INTERNAL_ERROR",
                            },
                        )
        except Exception:  # noqa: BLE001
            log.exception("could not record worker crash")
    finally:
        if admitted:
            admission.release()


def _append_validation_summary(task: WorkflowTask, output: dict[str, Any]) -> None:
    """Keep a small contract summary on the task row (no raw prompt or source copy)."""
    validation = _loads(task.validation_json, {})
    if not isinstance(validation, dict):
        validation = {}
    validation["output_keys"] = sorted(output.keys())[:30]
    validation["contract_revalidated"] = True
    task.validation_json = _dumps(validation)


def _apply_cancel(workflow_id: str) -> None:
    """Cancel pending tasks immediately and request cancellation of active executions."""
    try:
        with transaction() as session:
            workflow = session.get(Workflow, workflow_id)
            if workflow is None or workflow.status in WORKFLOW_TERMINAL:
                return
            workflow.cancel_requested = True
            workflow.pause_requested = False
            if allowed_workflow_transition(workflow.status, CANCELLING):
                workflow.status = CANCELLING
            tasks = sorted(workflow.tasks, key=lambda item: item.ordinal)
            for task in tasks:
                if task.status not in TASK_TERMINAL:
                    execution_id = task.execution_id
                    if execution_id is None:
                        key_prefix = f"wf:{workflow.id}:{task.task_key}:a{task.attempt}"
                        execution_id = session.execute(
                            select(AgentExecution.id).where(AgentExecution.idempotency_key == key_prefix[:80])
                        ).scalar_one_or_none()
                    if execution_id:
                        agent_runtime.CANCELS.cancel(execution_id)
                    task.status = CANCELLED_TASK
                    task.error_code = "WORKFLOW_CANCELLED"
                    task.error_detail = "The workflow was cancelled."
                    task.finished_at = _now()
                    task.blocked_by_json = "[]"
                    emit_idempotent(
                        session,
                        EventType.WORKFLOW_TASK_FAILED,
                        dedupe_key=f"wf:{workflow.id}:task:{task.task_key}:cancelled",
                        task_id=workflow.task_id,
                        conversation_id=workflow.conversation_id,
                        payload={
                            "workflow_id": workflow.id,
                            "task_key": task.task_key,
                            "status": CANCELLED_TASK,
                            "error_code": "WORKFLOW_CANCELLED",
                        },
                    )
            emit_idempotent(
                session,
                EventType.WORKFLOW_CANCELLED,
                dedupe_key=f"wf:{workflow.id}:cancel-requested",
                task_id=workflow.task_id,
                conversation_id=workflow.conversation_id,
                payload={"workflow_id": workflow.id, "project_id": workflow.project_id, "status": CANCELLING},
            )
            audit.record(
                session,
                action="workflow.cancel_requested",
                resource_type="workflow",
                resource_id=workflow.id,
                payload={"workflow_id": workflow.id, "project_id": workflow.project_id, "task_id": workflow.task_id},
            )
    except Exception:  # noqa: BLE001
        log.exception("could not apply cancel for workflow %s", workflow_id)


def prepare_run(workflow_id: str) -> bool:
    """Reconcile interrupted state before a run/resume. Returns True when runnable."""
    with transaction() as session:
        workflow = session.get(Workflow, workflow_id)
        if workflow is None or workflow.status in WORKFLOW_TERMINAL:
            return False
        if workflow.status != RUNNING:
            return False
        warnings: list[str] = []
        existing_warnings = _loads(workflow.recovery_warnings_json, [])
        if isinstance(existing_warnings, list):
            warnings.extend(str(item) for item in existing_warnings)
        tasks = sorted(workflow.tasks, key=lambda item: item.ordinal)
        for task in tasks:
            if task.status in TASK_SUCCESS:
                execution = session.get(AgentExecution, task.execution_id) if task.execution_id else None
                valid, _reason = _execution_valid(
                    session, workflow=workflow, task=task, execution=execution, expected_sha=task.output_sha256
                )
                if not valid:
                    _reset_task(task)
                    warnings.append(f"RECOVERY_INVALID_RESULT_RESET:{task.task_key}")
            elif task.status in TASK_ACTIVE:
                adopted = False
                idempotency_key = f"wf:{workflow.id}:{task.task_key}:a{max(1, task.attempt)}"[:80]
                execution = session.execute(
                    select(AgentExecution).where(AgentExecution.idempotency_key == idempotency_key)
                ).scalar_one_or_none()
                if execution is not None:
                    valid, _reason = _execution_valid(session, workflow=workflow, task=task, execution=execution)
                    if valid:
                        task.status = TASK_SUCCEEDED if execution.status == "SUCCEEDED" else SUCCEEDED_WITH_WARNINGS
                        task.execution_id = execution.id
                        task.output_sha256 = hashlib.sha256((execution.output_json or "").encode("utf-8")).hexdigest()
                        task.validation_json = execution.validation_json or "{}"
                        task.finished_at = _now()
                        task.error_code = None
                        task.error_detail = None
                        _record_execution_ref(task, execution.id, execution.status, None)
                        warnings.append(f"RECOVERY_REUSED_EXECUTION:{task.task_key}")
                        adopted = True
                if not adopted:
                    _reset_task(task)
                    warnings.append(f"RECOVERY_INTERRUPTED_TASK_RESET:{task.task_key}")
        # Checkpoint inspection: corrupt or foreign snapshots are ignored with a warning.
        latest = session.execute(
            select(WorkflowCheckpoint)
            .where(WorkflowCheckpoint.workflow_id == workflow.id)
            .order_by(WorkflowCheckpoint.version.desc())
            .limit(1)
        ).scalar_one_or_none()
        if latest is not None:
            state = _loads(latest.state_json, None)
            if not isinstance(state, dict) or not isinstance(state.get("tasks"), list):
                warnings.append("CHECKPOINT_CORRUPT_IGNORED")
            elif state.get("workflow_id") != workflow.id or state.get("project_id") != workflow.project_id:
                warnings.append("CHECKPOINT_SCOPE_MISMATCH_IGNORED")
        unique = list(dict.fromkeys(warnings))
        changed = unique != existing_warnings
        workflow.recovery_warnings_json = _dumps(unique[:80])
        if changed and unique:
            audit.record(
                session,
                action="workflow.recovered",
                resource_type="workflow",
                resource_id=workflow.id,
                payload={
                    "workflow_id": workflow.id,
                    "project_id": workflow.project_id,
                    "warnings": unique[:20],
                },
            )
            emit_idempotent(
                session,
                EventType.WORKFLOW_RESUMED,
                dedupe_key=f"wf:{workflow.id}:recovered:{len(unique)}",
                task_id=workflow.task_id,
                conversation_id=workflow.conversation_id,
                payload={
                    "workflow_id": workflow.id,
                    "project_id": workflow.project_id,
                    "status": workflow.status,
                    "recovery_warnings": unique[:20],
                },
            )
        return True


def _reset_task(task: WorkflowTask) -> None:
    task.status = PENDING
    task.execution_id = None
    task.output_sha256 = None
    task.error_code = None
    task.error_detail = None
    task.warnings_json = "[]"
    task.blocked_by_json = "[]"
    task.finished_at = None
    task.started_at = None
    task.queued_at = None
    task.queue_ms = 0.0
    task.duration_ms = 0.0
    task.validation_json = "{}"


TERMINAL_EVENT = {
    "SUCCEEDED": EventType.WORKFLOW_COMPLETED,
    "PARTIALLY_SUCCEEDED": EventType.WORKFLOW_PARTIAL,
    "FAILED": EventType.WORKFLOW_FAILED,
    "BLOCKED": EventType.WORKFLOW_BLOCKED,
    "CANCELLED": EventType.WORKFLOW_CANCELLED,
}


def _terminal_chat_summary(workflow: Workflow, result: dict[str, Any]) -> str:
    status = str(result.get("workflow_status") or workflow.status)
    reason = str(result.get("reason") or "")
    completeness = result.get("completeness") or {}
    lines = [f"Workflow {workflow.id} finished: {status}.", reason]
    mandatory_total = int(completeness.get("mandatory_total") or 0)
    mandatory_ok = int(completeness.get("mandatory_succeeded") or 0) + int(completeness.get("mandatory_with_warnings") or 0)
    if mandatory_total:
        lines.append(f"Mandatory tasks complete: {mandatory_ok}/{mandatory_total}.")
    optional_total = int(completeness.get("optional_total") or 0)
    if optional_total:
        lines.append(
            f"Optional tasks complete: {int(completeness.get('optional_succeeded') or 0) + int(completeness.get('optional_with_warnings') or 0)}/{optional_total}."
        )
    unresolved = int(result.get("unresolved_conflicts") or 0)
    if unresolved:
        lines.append(f"Unresolved conflicts: {unresolved}. Both sides are preserved in the result.")
    networks = [str(item) for item in (result.get("warnings") or [])][:4]
    if networks:
        lines.append("Warnings: " + "; ".join(networks))
    if workflow.error_code:
        lines.append(f"Error: {workflow.error_code} — {workflow.error_detail or 'no detail'}")
    lines.append("Internal validated analysis only; no deliverable file is generated. Open Workflows to review tasks and evidence.")
    return "\n".join(line for line in lines if line)


def _finalize_workflow(workflow_id: str) -> dict[str, Any] | None:
    """Compute the honest final status, persist result and checkpoint, emit events, notify chat."""
    chat_payload: dict[str, Any] | None = None
    with transaction() as session:
        workflow = session.get(Workflow, workflow_id)
        if workflow is None:
            return None
        if workflow.status in WORKFLOW_TERMINAL:
            return _loads(workflow.result_json, None)
        tasks = sorted(workflow.tasks, key=lambda item: item.ordinal)
        if workflow.cancel_requested and workflow.status not in WORKFLOW_TERMINAL:
            workflow.status = CANCELLING if allowed_workflow_transition(workflow.status, CANCELLING) else workflow.status
        result = aggregate_workflow(session, workflow, tasks)
        status = str(result["workflow_status"])
        reason = str(result["reason"])
        if workflow.cancel_requested:
            status, reason = CANCELLED, "The workflow was cancelled."
        assert status in WORKFLOW_TERMINAL
        plan_row = session.execute(
            select(WorkflowPlan).where(WorkflowPlan.workflow_id == workflow.id).order_by(WorkflowPlan.version.desc()).limit(1)
        ).scalar_one_or_none()
        plan_payload = _loads(plan_row.plan_json, {}) if plan_row is not None else {}
        limitations = list(dict.fromkeys([*(plan_payload.get("limitations") or []), *(result.get("limitations") or [])]))[:80]
        result["limitations"] = limitations
        result["unsupported_operations"] = plan_payload.get("unsupported_operations") or []
        result["planner"] = {
            "mode": workflow.planner_mode,
            "is_mock": bool(workflow.planner_is_mock),
            "warnings": _loads(workflow.planner_warnings_json, []),
        }
        result["recovery_warnings"] = _loads(workflow.recovery_warnings_json, [])
        result["workflow_id"] = workflow.id
        result["project_id"] = workflow.project_id
        result["task_id"] = workflow.task_id
        finished = _now()
        workflow.finished_at = finished
        workflow.result_json = _dumps(result)
        workflow.status = status
        result["workflow_status"] = status
        result["reason"] = reason
        if workflow.status in {FAILED, "BLOCKED"} and not workflow.error_code:
            workflow.error_code = "TASK_FAILED" if workflow.status == FAILED else "DEPENDENCY_FAILED"
            workflow.error_detail = reason
        waits = [
            _elapsed_ms(task.finished_at, task.started_at)
            for task in tasks
            if task.finished_at and task.started_at
        ]
        result["timing"] = {
            "started_at": _iso(workflow.started_at),
            "finished_at": _iso(workflow.finished_at),
            "duration_ms": round(sum(waits), 2),
            "max_parallelism": workflow.max_parallelism,
            "run_count": workflow.run_count,
        }
        workflow.result_json = _dumps(result)
        event_type = TERMINAL_EVENT.get(workflow.status, EventType.WORKFLOW_COMPLETED)
        emit_idempotent(
            session,
            event_type,
            dedupe_key=f"wf:{workflow.id}:terminal",
            task_id=workflow.task_id,
            conversation_id=workflow.conversation_id,
            payload={
                "workflow_id": workflow.id,
                "project_id": workflow.project_id,
                "status": workflow.status,
                "reason": reason,
                "counts": result.get("counts"),
                "completeness": result.get("completeness"),
            },
        )
        audit.record(
            session,
            action=f"workflow.{workflow.status.lower()}",
            resource_type="workflow",
            resource_id=workflow.id,
            payload={
                "workflow_id": workflow.id,
                "project_id": workflow.project_id,
                "task_id": workflow.task_id,
                "status": workflow.status,
                "plan_version": workflow.plan_version,
                "task_states": {task.task_key: task.status for task in tasks},
                "conflicts": int(result.get("unresolved_conflicts") or 0),
                "planner_mode": workflow.planner_mode,
                "planner_is_mock": bool(workflow.planner_is_mock),
            },
        )
        _write_checkpoint(session, workflow, "terminal")
        is_mock = bool(workflow.planner_is_mock)
        if not is_mock:
            for task in tasks:
                if task.execution_id:
                    execution = session.get(AgentExecution, task.execution_id)
                    if execution is not None:
                        calls = _loads(execution.model_calls_json, [])
                        if isinstance(calls, list) and any(isinstance(call, dict) and call.get("is_mock") for call in calls):
                            is_mock = True
                            break
        if workflow.conversation_id:
            conversation = session.get(Conversation, workflow.conversation_id)
            if conversation is not None and conversation.status == "active":
                message = finish_turn(
                    session,
                    conversation_id=workflow.conversation_id,
                    content=_terminal_chat_summary(workflow, result),
                    provider="workflow",
                    is_mock=is_mock,
                    suggested_actions=[{"type": "navigate", "route_id": "workflows.list", "path": "/workflows"}],
                )
                chat_payload = {
                    "message_id": message.id,
                    "conversation_id": workflow.conversation_id,
                    "is_mock": is_mock,
                }
    del chat_payload
    return result


def _run_workflow(workflow_id: str) -> None:
    executor: ThreadPoolExecutor | None = None
    try:
        if not prepare_run(workflow_id):
            return
        with transaction() as session:
            workflow = session.get(Workflow, workflow_id)
            if workflow is None:
                return
            max_workers = max(1, int(workflow.max_parallelism))
        executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix=f"wf-{workflow_id[-6:]}")
        futures: dict[str, Future[None]] = {}
        while True:
            with transaction() as session:
                workflow = session.get(Workflow, workflow_id)
                if workflow is None:
                    return
                if workflow.status in WORKFLOW_TERMINAL:
                    return
                tasks = sorted(workflow.tasks, key=lambda item: item.ordinal)
                workflow_status = workflow.status
                cancel_requested = bool(workflow.cancel_requested)
                pause_requested = bool(workflow.pause_requested)
                max_parallelism = max(1, int(workflow.max_parallelism))
                task_snapshots = [
                    {
                        "key": task.task_key,
                        "status": task.status,
                        "required": bool(task.required),
                        "already_active": task.task_key in futures,
                    }
                    for task in tasks
                ]
            if cancel_requested:
                _apply_cancel(workflow_id)
                _finalize_workflow(workflow_id)
                return
            for key, future in list(futures.items()):
                if future.done():
                    try:
                        future.result()
                    except Exception:  # noqa: BLE001 - worker already logged the cause
                        log.warning("task future raised for workflow %s key %s", workflow_id, key, exc_info=True)
                    futures.pop(key, None)
            status_by_key = {item["key"]: item["status"] for item in task_snapshots}
            active_tasks = any(item["status"] in TASK_ACTIVE for item in task_snapshots)
            if pause_requested and not futures and not active_tasks:
                with transaction() as session:
                    workflow = session.get(Workflow, workflow_id)
                    if workflow is not None and allowed_workflow_transition(workflow.status, PAUSED):
                        workflow.pause_requested = False
                        workflow.status = PAUSED
                        emit_idempotent(
                            session,
                            EventType.WORKFLOW_PAUSED,
                            dedupe_key=f"wf:{workflow.id}:paused:r{workflow.run_count}",
                            task_id=workflow.task_id,
                            conversation_id=workflow.conversation_id,
                            payload={"workflow_id": workflow.id, "project_id": workflow.project_id, "status": PAUSED},
                        )
                        audit.record(
                            session,
                            action="workflow.paused",
                            resource_type="workflow",
                            resource_id=workflow.id,
                            payload={"workflow_id": workflow.id, "project_id": workflow.project_id, "status": PAUSED},
                        )
                        _write_checkpoint(session, workflow, "pause")
                return
            progressed = False
            if not pause_requested and workflow_status == RUNNING:
                slots = max_parallelism - len(futures)
                required_by_key = {item["key"]: item["required"] for item in task_snapshots}
                for item in task_snapshots:
                    if slots <= 0:
                        break
                    key = item["key"]
                    if item["status"] not in {PENDING, TASK_READY} or key in futures:
                        continue
                    with transaction() as session:
                        workflow = session.get(Workflow, workflow_id)
                        if workflow is None or workflow.status != RUNNING:
                            break
                        task = next((row for row in workflow.tasks if row.task_key == key), None)
                        if task is None or task.status not in {PENDING, TASK_READY}:
                            continue
                        spec = _task_spec(task)
                        # Condition check once every dependency is terminal.
                        deps = list(spec.get("depends_on") or [])
                        if all(dep in status_by_key and status_by_key[dep] in TASK_TERMINAL for dep in deps):
                            condition = spec.get("condition") or {}
                            if condition:
                                when_task = str(condition.get("when_task") or "")
                                allowed = set(condition.get("status_in") or [])
                                if status_by_key.get(when_task) not in allowed:
                                    task.status = SKIPPED
                                    task.error_code = "CONDITION_NOT_MET"
                                    task.error_detail = "The task condition was not met."
                                    task.finished_at = _now()
                                    task.blocked_by_json = _dumps([when_task] if when_task else [])
                                    emit_idempotent(
                                        session,
                                        EventType.WORKFLOW_TASK_SKIPPED,
                                        dedupe_key=f"wf:{workflow.id}:task:{key}:skipped:condition",
                                        task_id=workflow.task_id,
                                        conversation_id=workflow.conversation_id,
                                        payload={
                                            "workflow_id": workflow.id,
                                            "task_key": key,
                                            "status": SKIPPED,
                                            "error_code": "CONDITION_NOT_MET",
                                        },
                                    )
                                    audit.record(
                                        session,
                                        action="workflow.task.skipped",
                                        resource_type="workflow_task",
                                        resource_id=task.id,
                                        payload={
                                            "workflow_id": workflow.id,
                                            "project_id": workflow.project_id,
                                            "task_key": key,
                                            "reason": "CONDITION_NOT_MET",
                                        },
                                    )
                                    _write_checkpoint(session, workflow, "task_skipped")
                                    status_by_key[key] = SKIPPED
                                    progressed = True
                                    continue
                        state, failing = dependency_state(spec, status_by_key, required_by_key)
                        if state == "wait":
                            continue
                        if state in {"blocked", "skipped"}:
                            task.status = TASK_BLOCKED if state == "blocked" else SKIPPED
                            code = "DEPENDENCY_FAILED" if state == "blocked" else "DEPENDENCY_SKIPPED"
                            task.error_code = code
                            task.error_detail = "A dependency did not complete successfully."
                            task.blocked_by_json = _dumps(failing)
                            task.finished_at = _now()
                            emit_idempotent(
                                session,
                                EventType.WORKFLOW_TASK_BLOCKED if state == "blocked" else EventType.WORKFLOW_TASK_SKIPPED,
                                dedupe_key=f"wf:{workflow.id}:task:{key}:{state}",
                                task_id=workflow.task_id,
                                conversation_id=workflow.conversation_id,
                                payload={
                                    "workflow_id": workflow.id,
                                    "task_key": key,
                                    "status": task.status,
                                    "error_code": code,
                                    "blocked_by": failing,
                                },
                            )
                            audit.record(
                                session,
                                action="workflow.task.blocked" if state == "blocked" else "workflow.task.skipped",
                                resource_type="workflow_task",
                                resource_id=task.id,
                                payload={
                                    "workflow_id": workflow.id,
                                    "project_id": workflow.project_id,
                                    "task_key": key,
                                    "error_code": code,
                                    "blocked_by": failing,
                                },
                            )
                            _write_checkpoint(session, workflow, f"task_{state}")
                            status_by_key[key] = task.status
                            progressed = True
                            continue
                        # Ready: mark READY then QUEUED inside the same transaction.
                        if task.status == PENDING:
                            task.status = TASK_READY
                            emit_idempotent(
                                session,
                                EventType.WORKFLOW_TASK_READY,
                                dedupe_key=f"wf:{workflow.id}:task:{key}:ready:v{workflow.plan_version}:a{task.attempt + 1}",
                                task_id=workflow.task_id,
                                conversation_id=workflow.conversation_id,
                                payload={"workflow_id": workflow.id, "task_key": key, "status": TASK_READY},
                            )
                        task.status = QUEUED
                        task.queued_at = _now()
                        task.finished_at = None
                        task.error_code = None
                        task.error_detail = None
                        task.blocked_by_json = "[]"
                        emit_idempotent(
                            session,
                            EventType.TASK_QUEUED,
                            dedupe_key=f"wf:{workflow.id}:task:{key}:queued:v{workflow.plan_version}:a{task.attempt + 1}",
                            task_id=workflow.task_id,
                            conversation_id=workflow.conversation_id,
                            payload={"workflow_id": workflow.id, "task_key": key, "status": QUEUED},
                        )
                        audit.record(
                            session,
                            action="workflow.task.queued",
                            resource_type="workflow_task",
                            resource_id=task.id,
                            payload={
                                "workflow_id": workflow.id,
                                "project_id": workflow.project_id,
                                "task_key": key,
                                "agent_id": task.agent_id,
                            },
                        )
                    assert executor is not None
                    futures[key] = executor.submit(_run_task, workflow_id, key)
                    status_by_key[key] = QUEUED
                    slots -= 1
                    progressed = True
            if all(item["status"] in TASK_TERMINAL for item in task_snapshots):
                _finalize_workflow(workflow_id)
                return
            if not futures and not progressed and workflow_status == RUNNING and not pause_requested:
                # Defensive deadlock guard: nothing is running and nothing can become ready.
                with transaction() as session:
                    workflow = session.get(Workflow, workflow_id)
                    if workflow is not None:
                        stuck = False
                        for task in workflow.tasks:
                            if task.status not in TASK_TERMINAL:
                                task.status = TASK_BLOCKED
                                task.error_code = "DEPENDENCY_FAILED"
                                task.error_detail = "No runnable task remained in the dependency graph."
                                task.finished_at = _now()
                                stuck = True
                        if stuck:
                            emit_idempotent(
                                session,
                                EventType.WORKFLOW_TASK_BLOCKED,
                                dedupe_key=f"wf:{workflow.id}:deadlock",
                                task_id=workflow.task_id,
                                conversation_id=workflow.conversation_id,
                                payload={"workflow_id": workflow.id, "status": "BLOCKED", "error_code": "DEPENDENCY_FAILED"},
                            )
                            audit.record(
                                session,
                                action="workflow.deadlock_blocked",
                                resource_type="workflow",
                                resource_id=workflow.id,
                                payload={"workflow_id": workflow.id, "project_id": workflow.project_id},
                            )
                _finalize_workflow(workflow_id)
                return
            time.sleep(_POLL_SECONDS)
    except Exception:  # noqa: BLE001 - coordinator failure must leave an honest terminal state
        log.exception("workflow coordinator failed: %s", workflow_id)
        try:
            with transaction() as session:
                workflow = session.get(Workflow, workflow_id)
                if workflow is not None and workflow.status not in WORKFLOW_TERMINAL:
                    for task in workflow.tasks:
                        if task.status not in TASK_TERMINAL:
                            task.status = CANCELLED_TASK if workflow.cancel_requested else TASK_FAILED
                            task.error_code = "INTERNAL_ERROR"
                            task.error_detail = "The workflow coordinator stopped unexpectedly."
                            task.finished_at = _now()
                    if workflow.cancel_requested:
                        workflow.status = CANCELLING
                    workflow.error_code = "INTERNAL_ERROR"
                    workflow.error_detail = "The workflow coordinator stopped unexpectedly."
            _finalize_workflow(workflow_id)
        except Exception:  # noqa: BLE001
            log.exception("could not finalize failed workflow %s", workflow_id)
    finally:
        if executor is not None:
            with contextlib.suppress(Exception):
                executor.shutdown(wait=False, cancel_futures=True)
        with _RUNNING_LOCK:
            _RUNNING.discard(workflow_id)


def recover_running_workflows() -> list[str]:
    """Resume workflows left RUNNING or CANCELLING by a previous process."""
    with transaction() as session:
        workflow_ids = list(
            session.execute(
                select(Workflow.id)
                .where(Workflow.status.in_([RUNNING, CANCELLING]))
                .order_by(Workflow.created_at.asc())
            )
            .scalars()
            .all()
        )
    resumed: list[str] = []
    for workflow_id in workflow_ids:
        if start_workflow_execution(workflow_id):
            resumed.append(workflow_id)
    return resumed


def start_workflow_execution(workflow_id: str) -> bool:
    """Start one coordinator thread if none is active for this workflow."""
    with _RUNNING_LOCK:
        if workflow_id in _RUNNING:
            return False
        _RUNNING.add(workflow_id)
    thread = threading.Thread(target=_run_workflow, args=(workflow_id,), name=f"wf-coord-{workflow_id[-8:]}", daemon=True)
    thread.start()
    return True


def cancel_without_runner(workflow_id: str) -> bool:
    """Finalize a cancel for a workflow that has no live coordinator (paused/created)."""
    _apply_cancel(workflow_id)
    _finalize_workflow(workflow_id)
    return True


def active_runners() -> list[str]:
    with _RUNNING_LOCK:
        return sorted(_RUNNING)


def is_running(workflow_id: str) -> bool:
    with _RUNNING_LOCK:
        return workflow_id in _RUNNING
