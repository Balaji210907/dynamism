"""Deterministic result aggregation, provenance and conflict reporting.

Outputs stay in the Phase 07 execution rows. The aggregate keeps references to those
rows, the validated citations and a normalised finding list. It never picks a winner
between conflicting results: both statements, both agents and their evidence links stay
visible.
"""

from __future__ import annotations

import json
import re
from typing import Any

from sqlalchemy.orm import Session

from ...db.models import AgentExecution, WorkflowTask
from .contracts import (
    BLOCKED,
    CANCELLED,
    CANCELLED_TASK,
    FAILED,
    PARTIALLY_SUCCEEDED,
    SKIPPED,
    SUCCEEDED,
    SUCCEEDED_WITH_WARNINGS,
    TASK_STATES,
    TASK_SUCCEEDED,
    TASK_SUCCESS,
)
from .contracts import TASK_BLOCKED as TASK_BLOCKED_CONST
from .contracts import TASK_FAILED as TASK_FAILED_CONST

STOP_WORDS = {
    "the",
    "was",
    "were",
    "is",
    "are",
    "in",
    "on",
    "of",
    "and",
    "to",
    "a",
    "an",
    "for",
    "by",
    "at",
    "with",
    "that",
    "this",
    "as",
    "from",
    "has",
    "have",
    "had",
    "be",
    "been",
    "it",
    "its",
}
NEGATIONS = {"not", "no", "never", "none", "cannot", "can't", "isn't", "wasn't", "did", "without", "neither"}
NUMBER = re.compile(r"\b\d+(?:\.\d+)?%?\b")
WORD = re.compile(r"[a-z0-9]+")
MAX_STATEMENT_CHARS = 1200
MAX_FINDINGS = 250
MAX_CONFLICTS = 50


def _safe_json(raw: str | None, fallback: Any) -> Any:
    try:
        return json.loads(raw or "")
    except (TypeError, ValueError):
        return fallback


def _clip(value: Any, limit: int) -> str:
    text = str(value or "").strip()
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _tokens(text: str) -> set[str]:
    return {word for word in WORD.findall(text.casefold()) if len(word) > 1 and word not in STOP_WORDS}


def _numbers(text: str) -> set[str]:
    return set(NUMBER.findall(text))


def _norm_statement(text: str) -> str:
    return re.sub(r"[^a-z0-9 ]", " ", text.casefold()).strip()


def execution_for(session: Session, task: WorkflowTask) -> AgentExecution | None:
    if not task.execution_id:
        return None
    execution = session.get(AgentExecution, task.execution_id)
    if execution is None or execution.project_id != task.workflow.project_id:
        return None
    return execution


def output_for_execution(execution: AgentExecution | None) -> dict[str, Any] | None:
    if execution is None or not execution.output_json:
        return None
    parsed = _safe_json(execution.output_json, None)
    return parsed if isinstance(parsed, dict) else None


def citations_for_execution(execution: AgentExecution | None) -> list[dict[str, Any]]:
    if execution is None:
        return []
    validation = _safe_json(execution.validation_json, {})
    rows = validation.get("citations") if isinstance(validation, dict) else []
    result: list[dict[str, Any]] = []
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict) or not row.get("evidence_id"):
            continue
        result.append(
            {
                "evidence_id": str(row.get("evidence_id")),
                "source_id": str(row.get("source_id") or ""),
                "location": row.get("location") or {},
                "text_hash": str(row.get("text_hash") or ""),
                "classification": str(row.get("classification") or "INTERNAL"),
            }
        )
    return result


def _finding_record(
    *,
    task: WorkflowTask,
    execution: AgentExecution,
    statement: str,
    kind: str,
    evidence_ids: list[str],
    citations_by_id: dict[str, dict[str, Any]],
    source_kind: str,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    identifiers = [str(item) for item in evidence_ids if str(item) in citations_by_id][:20]
    support = (
        "source"
        if kind in {"direct_observation", "source_derived_claim"}
        else "governance"
        if kind == "governance_finding"
        else "unsupported"
        if kind == "unsupported"
        else "inference"
    )
    record: dict[str, Any] = {
        "task_key": task.task_key,
        "agent_id": execution.agent_id,
        "agent_version": execution.agent_version,
        "execution_id": execution.id,
        "source_kind": source_kind,
        "statement": _clip(statement, MAX_STATEMENT_CHARS),
        "kind": kind,
        "support": support,
        "evidence_ids": identifiers,
        "citations": [citations_by_id[item] for item in identifiers],
    }
    if extra:
        record.update(extra)
    return record


def _extract_task_findings(
    task: WorkflowTask,
    execution: AgentExecution,
    output: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    citations = citations_for_execution(execution)
    citations_by_id = {item["evidence_id"]: item for item in citations}
    findings: list[dict[str, Any]] = []
    summaries: list[dict[str, Any]] = []
    limitations: list[str] = []
    if isinstance(output.get("summary"), str) and output["summary"].strip():
        summaries.append(
            {
                "task_key": task.task_key,
                "agent_id": execution.agent_id,
                "execution_id": execution.id,
                "kind": "summary",
                "text": _clip(output["summary"], 1200),
            }
        )
    if isinstance(output.get("overall"), str) and output["overall"].strip():
        summaries.append(
            {
                "task_key": task.task_key,
                "agent_id": execution.agent_id,
                "execution_id": execution.id,
                "kind": "overall",
                "text": _clip(output["overall"], 1200),
            }
        )
    for key, kind_field in (("limitations", "limitation"), ("gaps", "gap"), ("open_questions", "open_question")):
        for item in output.get(key) or []:
            if isinstance(item, str) and item.strip():
                limitations.append(f"{task.task_key} ({kind_field}): {_clip(item, 400)}")

    def add_finding(
        statement: Any,
        kind: Any,
        evidence_ids: Any,
        source_kind: str,
        extra: dict[str, Any] | None = None,
    ) -> None:
        if len(findings) >= 100:
            return
        text = _clip(statement, MAX_STATEMENT_CHARS)
        if not text:
            return
        raw_ids = evidence_ids if isinstance(evidence_ids, list) else []
        findings.append(
            _finding_record(
                task=task,
                execution=execution,
                statement=text,
                kind=str(kind or "source_derived_claim")[:40],
                evidence_ids=[str(item) for item in raw_ids][:20],
                citations_by_id=citations_by_id,
                source_kind=source_kind,
                extra=extra,
            )
        )

    for item in output.get("findings") or []:
        if not isinstance(item, dict):
            continue
        if "statement" in item:
            add_finding(item.get("statement"), item.get("kind"), item.get("evidence_ids"), "finding")
        elif "code" in item or "detail" in item:
            extra = {
                "code": str(item.get("code") or "OTHER")[:40],
                "severity": str(item.get("severity") or "info")[:20],
                "target": str(item.get("target") or "")[:120],
            }
            add_finding(
                item.get("detail"),
                "governance_finding",
                item.get("evidence_ids"),
                "governance_finding",
                extra,
            )
    for item in output.get("key_points") or []:
        if isinstance(item, dict):
            add_finding(item.get("point"), item.get("kind"), item.get("evidence_ids"), "key_point")
    for item in output.get("claims") or []:
        if isinstance(item, dict):
            add_finding(item.get("statement"), item.get("kind"), item.get("evidence_ids"), "claim")
    return findings, summaries, limitations


def _conflict(
    first: dict[str, Any],
    second: dict[str, Any],
    *,
    conflict_type: str,
    reason: str,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    evidence_a = set(first.get("evidence_ids") or [])
    evidence_b = set(second.get("evidence_ids") or [])
    union = sorted(evidence_a | evidence_b)
    overlap = sorted(evidence_a & evidence_b)
    record: dict[str, Any] = {
        "type": conflict_type,
        "reason": reason,
        "resolution": "unresolved",
        "task_keys": [first.get("task_key"), second.get("task_key")],
        "execution_ids": [first.get("execution_id"), second.get("execution_id")],
        "evidence_ids": union,
        "same_evidence": bool(overlap) and not (evidence_a ^ evidence_b),
        "overlapping_evidence_ids": overlap,
        "findings": [
            {
                "task_key": first.get("task_key"),
                "agent_id": first.get("agent_id"),
                "agent_version": first.get("agent_version"),
                "execution_id": first.get("execution_id"),
                "statement": first.get("statement"),
                "kind": first.get("kind"),
                "support": first.get("support"),
                "evidence_ids": first.get("evidence_ids"),
                "citations": first.get("citations"),
            },
            {
                "task_key": second.get("task_key"),
                "agent_id": second.get("agent_id"),
                "agent_version": second.get("agent_version"),
                "execution_id": second.get("execution_id"),
                "statement": second.get("statement"),
                "kind": second.get("kind"),
                "support": second.get("support"),
                "evidence_ids": second.get("evidence_ids"),
                "citations": second.get("citations"),
            },
        ],
        "note": "Both results are preserved. A governance review or human reviewer must resolve the disagreement.",
    }
    if extra:
        record.update(extra)
    return record


def detect_conflicts(findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Find visible disagreements without choosing a winner."""
    conflicts: list[dict[str, Any]] = []
    for item in findings:
        if item.get("source_kind") == "governance_finding" and item.get("code") == "CONTRADICTION":
            conflicts.append(
                {
                    "type": "governance_contradiction",
                    "reason": "A governance review flagged a contradiction.",
                    "resolution": "unresolved",
                    "task_keys": [item.get("task_key")],
                    "execution_ids": [item.get("execution_id")],
                    "evidence_ids": item.get("evidence_ids") or [],
                    "same_evidence": False,
                    "overlapping_evidence_ids": [],
                    "findings": [item],
                    "note": "The governance finding is advisory. Source evidence is unchanged.",
                }
            )
            if len(conflicts) >= MAX_CONFLICTS:
                return conflicts[:MAX_CONFLICTS]
    candidates = [item for item in findings if item.get("source_kind") != "governance_finding"]
    for index, first in enumerate(candidates):
        for second in candidates[index + 1 :]:
            if first.get("task_key") == second.get("task_key"):
                continue
            statement_a = str(first.get("statement") or "")
            statement_b = str(second.get("statement") or "")
            tokens_a = _tokens(statement_a)
            tokens_b = _tokens(statement_b)
            shared = tokens_a & tokens_b
            if len(shared) < 2:
                continue
            union = tokens_a | tokens_b
            overlap = len(shared) / max(1, len(union))
            if overlap < 0.5:
                continue
            numbers_a = _numbers(statement_a)
            numbers_b = _numbers(statement_b)
            neg_a = bool(_tokens(statement_a) & NEGATIONS)
            neg_b = bool(_tokens(statement_b) & NEGATIONS)
            conflict_type = ""
            reason = ""
            if numbers_a and numbers_b and numbers_a != numbers_b:
                conflict_type = "conflicting_values"
                reason = "Different numeric values are stated for the same subject."
            elif neg_a != neg_b:
                conflict_type = "opposing_claims"
                reason = "One result negates the other for the same subject."
            elif {first.get("support"), second.get("support")} == {"source", "unsupported"}:
                conflict_type = "support_disagreement"
                reason = "One result asserts a source fact while the other marks it unsupported."
            if not conflict_type:
                continue
            extra = {
                "context_basis": (
                    "different_or_missing_evidence"
                    if not (set(first.get("evidence_ids") or []) & set(second.get("evidence_ids") or []))
                    else "same_evidence_different_conclusion"
                )
            }
            conflicts.append(
                _conflict(first, second, conflict_type=conflict_type, reason=reason, extra=extra)
            )
            if len(conflicts) >= MAX_CONFLICTS:
                return conflicts[:MAX_CONFLICTS]
    return conflicts


def workflow_outcome(tasks: list[WorkflowTask], *, cancel_requested: bool) -> tuple[str, str]:
    """Return (workflow_status, reason). Mandatory failure never yields SUCCEEDED."""
    if cancel_requested:
        return CANCELLED, "The workflow was cancelled."
    mandatory = [task for task in tasks if task.required]
    optional = [task for task in tasks if not task.required]
    terminal = {TASK_SUCCEEDED, SUCCEEDED_WITH_WARNINGS, TASK_FAILED_CONST, TASK_BLOCKED_CONST, SKIPPED, CANCELLED_TASK}
    pending = [task for task in tasks if task.status not in TASK_STATES or task.status not in terminal]
    if pending:
        return FAILED, "The workflow ended with tasks that were not terminal."
    if all(task.status in TASK_SUCCESS for task in mandatory):
        optional_incomplete = any(
            task.status in {TASK_FAILED_CONST, TASK_BLOCKED_CONST, CANCELLED_TASK}
            or (task.status == SKIPPED and task.error_code != "CONDITION_NOT_MET")
            for task in optional
        )
        warnings = any(task.status == SUCCEEDED_WITH_WARNINGS for task in mandatory)
        if optional_incomplete or warnings:
            return PARTIALLY_SUCCEEDED, "All mandatory tasks completed, but some results carry warnings or optional tasks are incomplete."
        return SUCCEEDED, "All mandatory tasks completed."
    if any(task.status in TASK_SUCCESS for task in mandatory):
        return PARTIALLY_SUCCEEDED, "Some mandatory tasks did not complete; partial results are preserved."
    if any(task.status == TASK_FAILED_CONST for task in mandatory):
        return FAILED, "One or more mandatory tasks failed."
    if any(task.status == TASK_BLOCKED_CONST for task in mandatory):
        return BLOCKED, "One or more mandatory tasks were blocked."
    return FAILED, "No mandatory task completed."


def aggregate_workflow(
    session: Session,
    workflow: Any,
    tasks: list[WorkflowTask],
) -> dict[str, Any]:
    """Build the consolidated internal result for a terminal workflow."""
    status, reason = workflow_outcome(tasks, cancel_requested=bool(workflow.cancel_requested))
    task_summaries: list[dict[str, Any]] = []
    findings: list[dict[str, Any]] = []
    summaries: list[dict[str, Any]] = []
    limitations: list[str] = []
    warnings: list[str] = []
    blockers: list[dict[str, Any]] = []
    execution_ids: list[str] = []
    agent_versions: dict[str, list[str]] = {}

    for task in tasks:
        execution = execution_for(session, task)
        output = output_for_execution(execution)
        citations = citations_for_execution(execution)
        if execution is not None:
            execution_ids.append(execution.id)
            versions = agent_versions.setdefault(execution.agent_id, [])
            if execution.agent_version not in versions:
                versions.append(execution.agent_version)
        task_warnings = _safe_json(task.warnings_json, [])
        if isinstance(task_warnings, list):
            for warning in task_warnings:
                text = str(warning)
                if text and text not in warnings:
                    warnings.append(text)
        if task.error_code and task.status not in TASK_SUCCESS and task.status != SKIPPED:
            blockers.append(
                {
                    "task_key": task.task_key,
                    "required": task.required,
                    "status": task.status,
                    "error_code": task.error_code,
                    "blocked_by": _safe_json(task.blocked_by_json, []),
                }
            )
        task_findings: list[dict[str, Any]] = []
        if execution is not None and output is not None:
            task_findings, task_summaries, task_limitations = _extract_task_findings(task, execution, output)
            summaries.extend(task_summaries)
            limitations.extend(task_limitations)
        findings.extend(task_findings)
        task_summaries.append(
            {
                "task_key": task.task_key,
                "title": task.title,
                "agent_id": task.agent_id,
                "agent_version": task.agent_version,
                "required": task.required,
                "status": task.status,
                "attempts": task.attempt,
                "execution_id": task.execution_id,
                "execution_ref": f"agent_execution:{task.execution_id}" if task.execution_id else None,
                "output_sha256": task.output_sha256,
                "citations_count": len(citations),
                "duration_ms": round(task.duration_ms, 2),
                "queue_ms": round(task.queue_ms, 2),
                "warnings": task_warnings if isinstance(task_warnings, list) else [],
                "error_code": task.error_code,
                "blocked_by": _safe_json(task.blocked_by_json, []),
            }
        )

    merged: list[dict[str, Any]] = []
    seen: dict[tuple[str, str, tuple[str, ...]], dict[str, Any]] = {}
    duplicates = 0
    for finding in findings:
        key = (
            _norm_statement(str(finding.get("statement") or "")),
            str(finding.get("kind") or ""),
            tuple(sorted(finding.get("evidence_ids") or [])),
        )
        existing = seen.get(key)
        if existing is None:
            record = dict(finding)
            record["also_from"] = []
            seen[key] = record
            merged.append(record)
            continue
        duplicates += 1
        existing.setdefault("also_from", []).append(
            {
                "task_key": finding.get("task_key"),
                "agent_id": finding.get("agent_id"),
                "execution_id": finding.get("execution_id"),
            }
        )

    conflicts = detect_conflicts(merged)
    mandatory = [task for task in tasks if task.required]
    optional = [task for task in tasks if not task.required]

    def count(items: list[WorkflowTask], statuses: set[str]) -> int:
        return sum(1 for item in items if item.status in statuses)

    completeness = {
        "mandatory_total": len(mandatory),
        "mandatory_succeeded": count(mandatory, {TASK_SUCCEEDED}),
        "mandatory_with_warnings": count(mandatory, {SUCCEEDED_WITH_WARNINGS}),
        "mandatory_failed": count(mandatory, {TASK_FAILED_CONST}),
        "mandatory_blocked": count(mandatory, {TASK_BLOCKED_CONST}),
        "mandatory_skipped": count(mandatory, {SKIPPED}),
        "mandatory_cancelled": count(mandatory, {CANCELLED_TASK}),
        "optional_total": len(optional),
        "optional_succeeded": count(optional, {TASK_SUCCEEDED}),
        "optional_with_warnings": count(optional, {SUCCEEDED_WITH_WARNINGS}),
        "optional_failed": count(optional, {TASK_FAILED_CONST}),
        "optional_blocked": count(optional, {TASK_BLOCKED_CONST}),
        "optional_skipped": count(optional, {SKIPPED}),
        "optional_cancelled": count(optional, {CANCELLED_TASK}),
        "all_mandatory_complete": all(task.status in TASK_SUCCESS for task in mandatory),
    }
    support_counts = {
        "source_findings": sum(1 for item in merged if item.get("support") == "source"),
        "inference_findings": sum(1 for item in merged if item.get("support") == "inference"),
        "unsupported_findings": sum(1 for item in merged if item.get("support") == "unsupported"),
        "governance_findings": sum(1 for item in merged if item.get("support") == "governance"),
    }
    result = {
        "result_kind": "internal_analysis",
        "note": "Validated internal analysis results only. No downloadable deliverable file is generated.",
        "workflow_status": status,
        "reason": reason,
        "plan_version": workflow.plan_version,
        "completeness": completeness,
        "tasks": task_summaries,
        "summaries": summaries,
        "findings": merged[:MAX_FINDINGS],
        "conflicts": conflicts,
        "unresolved_conflicts": len(conflicts),
        "limitations": list(dict.fromkeys(limitations))[:60],
        "warnings": warnings[:80],
        "blockers": blockers,
        "provenance": {
            "execution_ids": execution_ids,
            "agent_versions": agent_versions,
            "evidence_policy": "Citations keep evidence id, source id, location, text hash and classification.",
        },
        "counts": {
            "findings": len(merged),
            "conflicts": len(conflicts),
            "duplicates_merged": duplicates,
            **support_counts,
        },
    }
    return result


def result_unavailable_reason(workflow: Any) -> str:
    if workflow.status == BLOCKED:
        return workflow.error_detail or "The workflow was blocked before execution."
    if workflow.status == FAILED:
        return workflow.error_detail or "The workflow failed before any task produced a result."
    if workflow.status == CANCELLED:
        return "The workflow was cancelled."
    return "No result is stored yet."
