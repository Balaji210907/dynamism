"""Controlled tool registry for Phase 07 agents and skills.

A tool is one narrow, read-only application operation. There is no shell, filesystem or
network tool. Arguments are validated against the declared schema; the caller agent and
skill must both allow the tool; the owning project and the evidence read policy are
checked in backend code before any row is read. Every call writes an identifier-only
audit record.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from ...db.models import Task
from ...errors import DynamismError, ErrorCode
from ...ids import new_id
from ..ces import service as ces
from ..security import audit
from ..security.policy import Action, PolicyEnforcer
from .schemas import AgentManifest, ManifestError, SkillManifest, strict_validate


class ToolDenied(DynamismError):
    def __init__(self, detail: str) -> None:
        super().__init__(ErrorCode.TOOL_DENIED, 403, "Tool call denied", detail)


class ToolFailure(DynamismError):
    def __init__(self, detail: str) -> None:
        super().__init__(ErrorCode.AGENT_EXECUTION_FAILED, 502, "Tool failed", detail)


@dataclass(frozen=True)
class ToolDefinition:
    id: str
    description: str
    input_schema: dict[str, Any]
    output_schema: dict[str, Any]
    allowed_callers: tuple[str, ...]
    required_action: Action
    data_scope: str
    read_only: bool = True
    side_effects: str = "none"
    idempotent: bool = True
    timeout_seconds: float = 5.0
    max_calls: int = 10

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "description": self.description,
            "input_schema": self.input_schema,
            "output_schema": self.output_schema,
            "allowed_callers": list(self.allowed_callers),
            "required_permission": self.required_action.value,
            "data_scope": self.data_scope,
            "read_only": self.read_only,
            "side_effects": self.side_effects,
            "idempotent": self.idempotent,
            "timeout_seconds": self.timeout_seconds,
            "max_calls": self.max_calls,
        }


_LIMIT_ARGS = {
    "type": "object",
    "properties": {"limit": {"type": "integer", "minimum": 1, "maximum": 50}},
    "required": [],
    "additionalProperties": False,
}
_EVIDENCE_LIST_OUT = {
    "type": "object",
    "properties": {
        "items": {"type": "array", "items": {"type": "object"}},
        "count": {"type": "integer"},
    },
    "required": ["items", "count"],
    "additionalProperties": False,
}
_CLAIMS_LIST_OUT = {
    "type": "object",
    "properties": {
        "items": {"type": "array", "items": {"type": "object"}},
        "count": {"type": "integer"},
    },
    "required": ["items", "count"],
    "additionalProperties": False,
}

DEFINITIONS = (
    ToolDefinition(
        id="evidence.list",
        description="Read active Canonical Evidence State spans for the current task.",
        input_schema=_LIMIT_ARGS,
        output_schema=_EVIDENCE_LIST_OUT,
        allowed_callers=("*",),
        required_action=Action.EVIDENCE_READ,
        data_scope="current_project.current_task.evidence",
    ),
    ToolDefinition(
        id="claims.list",
        description="Read claims and their verification status for the current task.",
        input_schema=_LIMIT_ARGS,
        output_schema=_CLAIMS_LIST_OUT,
        allowed_callers=("*",),
        required_action=Action.EVIDENCE_READ,
        data_scope="current_project.current_task.claims",
    ),
)


class ToolRegistry:
    def __init__(self, definitions: tuple[ToolDefinition, ...] = DEFINITIONS) -> None:
        self._tools = {definition.id: definition for definition in definitions}

    def get(self, tool_id: str) -> ToolDefinition | None:
        return self._tools.get(tool_id)

    def all(self) -> list[ToolDefinition]:
        return list(self._tools.values())

    def ids(self) -> set[str]:
        return set(self._tools)

    def allowed_for(self, agent: AgentManifest, skill: SkillManifest) -> list[str]:
        return [
            tool_id
            for tool_id in self._tools
            if tool_id in agent.tools and tool_id in skill.permissions.tool_allowlist
        ]

    def invoke(
        self,
        tool_id: str,
        *,
        agent: AgentManifest,
        skill: SkillManifest,
        arguments: dict[str, Any],
        session: Session,
        enforcer: PolicyEnforcer,
        task: Task,
        execution_id: str,
        call_number: int,
        max_calls: int,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        """Run one allowed tool. Returns (result, metadata for the execution record)."""
        tool = self._tools.get(tool_id)
        if tool is None:
            raise ToolDenied(f"Tool {tool_id!r} is not registered.")
        if tool_id not in agent.tools:
            raise ToolDenied(f"Agent {agent.id!r} is not allowed to call {tool_id!r}.")
        if tool_id not in skill.permissions.tool_allowlist:
            raise ToolDenied(f"Skill {skill.id!r} is not allowed to call {tool_id!r}.")
        if "*" not in tool.allowed_callers and agent.id not in tool.allowed_callers:
            raise ToolDenied(f"Tool {tool_id!r} does not allow agent {agent.id!r}.")
        if tool.data_scope.startswith("current_project.current_task.claims") and "claims" not in skill.permissions.data_access:
            raise ToolDenied(f"Skill {skill.id!r} has no claim data access.")
        if tool.data_scope.startswith("current_project.current_task.evidence") and "evidence" not in skill.permissions.data_access:
            raise ToolDenied(f"Skill {skill.id!r} has no evidence data access.")
        if call_number > min(tool.max_calls, max_calls):
            raise ToolDenied(f"Tool call limit reached for {tool_id!r}.")
        try:
            strict_validate(arguments, tool.input_schema)
        except ManifestError as exc:
            raise ToolDenied(f"Invalid arguments for {tool_id!r}: {exc.message}") from exc

        # The task and project come from the authorised execution context, never from
        # model text or caller-supplied arguments. A mismatch is refused.
        if not task.project_id:
            raise ToolDenied("Task has no project scope.")
        enforcer.enforce(tool.required_action, project_id=task.project_id)
        limit = int(arguments.get("limit", 10))

        try:
            if tool_id == "evidence.list":
                rows, _ = ces.evidence_for_task(session, task.id, limit=limit, lifecycle_status="active")
                items = [
                    {
                        "id": row.id,
                        "source_id": row.source_id,
                        "modality": row.modality,
                        "evidence_kind": row.evidence_kind,
                        "text": row.text,
                        "classification": row.classification,
                        "evidence_class": row.evidence_class,
                        "text_hash": row.text_hash,
                        "location": {
                            "location_type": row.location_type,
                            "page_number": row.page_number,
                            "slide_number": row.slide_number,
                            "sheet_name": row.sheet_name,
                            "row_number": row.row_number,
                            "cell_reference": row.cell_reference,
                            "section_path": row.section_path,
                            "timestamp_start_ms": row.timestamp_start_ms,
                            "timestamp_end_ms": row.timestamp_end_ms,
                        },
                    }
                    for row in rows
                    if row.project_id == task.project_id and row.task_id == task.id
                ]
                result = {"items": items, "count": len(items)}
            elif tool_id == "claims.list":
                rows, _ = ces.claims_for_task(session, task.id, limit=limit)
                items = [
                    {
                        "id": row.id,
                        "text": row.text,
                        "claim_kind": row.claim_kind,
                        "origin": row.origin,
                        "verification_status": row.verification_status,
                        "classification": row.classification,
                        "source_id": row.source_id,
                    }
                    for row in rows
                    if row.project_id == task.project_id and row.task_id == task.id
                ]
                result = {"items": items, "count": len(items)}
            else:  # pragma: no cover - only declared tools exist
                raise ToolFailure(f"Tool {tool_id!r} has no handler.")
        except DynamismError:
            raise
        except Exception as exc:  # noqa: BLE001 - tool errors must not leak content
            raise ToolFailure(f"Tool {tool_id!r} failed ({type(exc).__name__}).") from exc

        strict_validate(result, tool.output_schema)
        audit.record(
            session,
            action="tool.invoked",
            resource_type="tool",
            resource_id=tool.id,
            payload={
                "execution_id": execution_id,
                "agent_id": agent.id,
                "skill_id": skill.id,
                "task_id": task.id,
                "result_count": result["count"],
            },
        )
        metadata = {
            "tool_call_id": new_id("tol"),
            "tool_id": tool.id,
            "agent_id": agent.id,
            "skill_id": skill.id,
            "arguments": {"limit": limit},
            "result_count": result["count"],
            "status": "ok",
            "read_only": tool.read_only,
            "idempotent": tool.idempotent,
        }
        return result, metadata
