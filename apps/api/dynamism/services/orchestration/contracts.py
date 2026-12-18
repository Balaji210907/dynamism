"""Phase 08 orchestration contracts: lifecycle states, transitions and graph limits.

The AI planner and any model output are untrusted proposals. These deterministic
contracts, the plan validator and the backend permission checks own every transition,
limit and gate.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

# Workflow lifecycle.
CREATED = "CREATED"
PLANNING = "PLANNING"
VALIDATING = "VALIDATING"
AWAITING_APPROVAL = "AWAITING_APPROVAL"
READY = "READY"
RUNNING = "RUNNING"
PAUSED = "PAUSED"
CANCELLING = "CANCELLING"
SUCCEEDED = "SUCCEEDED"
PARTIALLY_SUCCEEDED = "PARTIALLY_SUCCEEDED"
FAILED = "FAILED"
BLOCKED = "BLOCKED"
CANCELLED = "CANCELLED"

WORKFLOW_STATES = (
    CREATED,
    PLANNING,
    VALIDATING,
    AWAITING_APPROVAL,
    READY,
    RUNNING,
    PAUSED,
    CANCELLING,
    SUCCEEDED,
    PARTIALLY_SUCCEEDED,
    FAILED,
    BLOCKED,
    CANCELLED,
)
WORKFLOW_TERMINAL = {SUCCEEDED, PARTIALLY_SUCCEEDED, FAILED, BLOCKED, CANCELLED}
WORKFLOW_TRANSITIONS: dict[str, set[str]] = {
    CREATED: {PLANNING, FAILED, CANCELLED},
    PLANNING: {VALIDATING, FAILED, BLOCKED, CANCELLED},
    VALIDATING: {READY, AWAITING_APPROVAL, FAILED, BLOCKED, CANCELLED},
    AWAITING_APPROVAL: {READY, PLANNING, FAILED, CANCELLED},
    READY: {RUNNING, PLANNING, FAILED, BLOCKED, CANCELLED},
    RUNNING: {PAUSED, CANCELLING, SUCCEEDED, PARTIALLY_SUCCEEDED, FAILED, BLOCKED, CANCELLED},
    PAUSED: {RUNNING, CANCELLING, CANCELLED, FAILED},
    CANCELLING: {CANCELLED, FAILED},
    SUCCEEDED: set(),
    PARTIALLY_SUCCEEDED: set(),
    FAILED: set(),
    BLOCKED: set(),
    CANCELLED: set(),
}

# Task lifecycle.
PENDING = "PENDING"
TASK_READY = "READY"
QUEUED = "QUEUED"
TASK_RUNNING = "RUNNING"
RETRYING = "RETRYING"
TASK_SUCCEEDED = "SUCCEEDED"
SUCCEEDED_WITH_WARNINGS = "SUCCEEDED_WITH_WARNINGS"
TASK_FAILED = "FAILED"
TASK_BLOCKED = "BLOCKED"
SKIPPED = "SKIPPED"
CANCELLED_TASK = "CANCELLED"

TASK_STATES = (
    PENDING,
    TASK_READY,
    QUEUED,
    TASK_RUNNING,
    RETRYING,
    TASK_SUCCEEDED,
    SUCCEEDED_WITH_WARNINGS,
    TASK_FAILED,
    TASK_BLOCKED,
    SKIPPED,
    CANCELLED_TASK,
)
TASK_TERMINAL = {
    TASK_SUCCEEDED,
    SUCCEEDED_WITH_WARNINGS,
    TASK_FAILED,
    TASK_BLOCKED,
    SKIPPED,
    CANCELLED_TASK,
}
TASK_SUCCESS = {TASK_SUCCEEDED, SUCCEEDED_WITH_WARNINGS}
TASK_FAILURE_LIKE = {TASK_FAILED, TASK_BLOCKED, CANCELLED_TASK}
TASK_ACTIVE = {QUEUED, TASK_RUNNING, RETRYING}
TASK_TRANSITIONS: dict[str, set[str]] = {
    PENDING: {TASK_READY, SKIPPED, TASK_BLOCKED, CANCELLED_TASK},
    TASK_READY: {QUEUED, PENDING, SKIPPED, TASK_BLOCKED, CANCELLED_TASK},
    QUEUED: {TASK_RUNNING, PENDING, SKIPPED, TASK_BLOCKED, CANCELLED_TASK},
    TASK_RUNNING: {
        TASK_SUCCEEDED,
        SUCCEEDED_WITH_WARNINGS,
        TASK_FAILED,
        TASK_BLOCKED,
        CANCELLED_TASK,
        RETRYING,
    },
    RETRYING: {TASK_RUNNING, QUEUED, PENDING, TASK_FAILED, TASK_BLOCKED, CANCELLED_TASK},
    TASK_SUCCEEDED: set(),
    SUCCEEDED_WITH_WARNINGS: set(),
    TASK_FAILED: set(),
    TASK_BLOCKED: set(),
    SKIPPED: set(),
    CANCELLED_TASK: set(),
}
# Recovery may reset an interrupted or invalidated task to PENDING, explicitly.
RECOVERY_RESET_FROM = {TASK_RUNNING, QUEUED, RETRYING, TASK_SUCCEEDED, SUCCEEDED_WITH_WARNINGS}

# Failures that may be retried within the server limit. Input, permission, contract,
# capability and security errors are never retried.
RETRYABLE_CODES = frozenset(
    {
        "MODEL_UNAVAILABLE",
        "INFERENCE_TIMEOUT",
        "RATE_LIMITED",
        "INTERNAL_ERROR",
        "TASK_TIMEOUT",
    }
)
NON_RETRYABLE_EXAMPLES = (
    "VALIDATION_FAILED",
    "FORBIDDEN",
    "TOOL_DENIED",
    "AGENT_NOT_READY",
    "SKILL_DISABLED",
    "SCHEMA_VALIDATION_FAILED",
    "CAPABILITY_UNAVAILABLE",
)
APPROVAL_STATES = ("NOT_REQUIRED", "PENDING", "APPROVED", "REJECTED")
CONDITION_STATUSES = tuple(TASK_STATES)


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ModelPlanTask(StrictModel):
    """What the local model may propose: an agent selection and its dependencies."""

    key: str = Field(min_length=1, max_length=24)
    agent_id: str = Field(min_length=3, max_length=120)
    depends_on: list[str] = Field(default_factory=list, max_length=8)


class ModelPlan(StrictModel):
    tasks: list[ModelPlanTask] = Field(min_length=1, max_length=20)


MODEL_PLAN_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "tasks": {
            "type": "array",
            "minItems": 1,
            "maxItems": 8,
            "items": {
                "type": "object",
                "properties": {
                    "key": {"type": "string"},
                    "agent_id": {"type": "string"},
                    "depends_on": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["key", "agent_id", "depends_on"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["tasks"],
    "additionalProperties": False,
}


def allowed_workflow_transition(current: str, target: str) -> bool:
    return target in WORKFLOW_TRANSITIONS.get(current, set())


def allowed_task_transition(current: str, target: str) -> bool:
    return target in TASK_TRANSITIONS.get(current, set())


def allowed_recovery_reset(current: str) -> bool:
    return current in RECOVERY_RESET_FROM


def task_failure_status(execution_status: str) -> str:
    if execution_status == "BLOCKED":
        return TASK_BLOCKED
    if execution_status == "CANCELLED":
        return CANCELLED_TASK
    return TASK_FAILED


def condition_holds(condition: dict[str, Any] | None, statuses: dict[str, str]) -> bool:
    if not condition:
        return True
    when_task = condition.get("when_task")
    allowed = condition.get("status_in") or []
    if not when_task or not isinstance(allowed, list):
        return False
    return statuses.get(str(when_task)) in set(allowed)
