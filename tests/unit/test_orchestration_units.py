"""Phase 08 unit tests: graph validation, lifecycle contracts and aggregation rules."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from dynamism.services.orchestration import aggregation, contracts
from dynamism.services.orchestration.graph import (
    GraphError,
    dependency_state,
    evaluate_conditions,
    graph_payload,
    parallel_groups,
    topological_order,
    validate_graph,
)
from dynamism.services.orchestration.planner import TASK_KEY_PATTERN


def _task(key: str, status: str, *, required: bool = True, error_code: str | None = None):
    return SimpleNamespace(key=key, required=required, status=status, error_code=error_code)


class TestGraphValidation:
    def test_valid_graph_order_and_waves(self) -> None:
        deps = {"a": [], "b": [], "c": ["a", "b"], "d": ["c"]}
        assert validate_graph(deps) == []
        assert topological_order(deps, ["a", "b", "c", "d"]) == ["a", "b", "c", "d"]
        assert parallel_groups(deps, ["a", "b", "c", "d"]) == [["a", "b"], ["c"], ["d"]]
        payload = graph_payload(
            [
                {"key": "a", "agent_id": "agent.a", "depends_on": []},
                {"key": "b", "agent_id": "agent.b", "depends_on": []},
                {"key": "c", "agent_id": "agent.c", "depends_on": ["a", "b"]},
            ]
        )
        assert payload["has_parallel_group"] is True
        assert payload["parallel_groups"][0] == ["a", "b"]
        assert {"from": "a", "to": "c"} in payload["edges"]

    def test_unknown_and_self_dependencies_are_rejected(self) -> None:
        codes = {error.code for error in validate_graph({"a": ["missing"], "b": ["b"]})}
        assert "UNKNOWN_DEPENDENCY" in codes
        assert "SELF_DEPENDENCY" in codes

    def test_duplicate_dependency_is_rejected(self) -> None:
        codes = [error.code for error in validate_graph({"a": [], "b": ["a", "a"]})]
        assert "DUPLICATE_DEPENDENCY" in codes

    def test_cycle_is_detected_and_order_refused(self) -> None:
        deps = {"a": ["c"], "b": ["a"], "c": ["b"]}
        errors = validate_graph(deps)
        assert any(error.code == "CYCLE_DETECTED" for error in errors)
        with pytest.raises(GraphError):
            topological_order(deps)

    def test_dependency_state(self) -> None:
        task = {"key": "t3", "depends_on": ["t1", "t2"], "on_dependency_failure": "block"}
        assert dependency_state(task, {"t1": "RUNNING", "t2": "PENDING"})[0] == "wait"
        assert dependency_state(task, {"t1": "SUCCEEDED", "t2": "SUCCEEDED"})[0] == "ready"
        state, failing = dependency_state(task, {"t1": "SUCCEEDED", "t2": "FAILED"})
        assert state == "blocked" and failing == ["t2"]
        # Optional failed dependency is skipped only when the dependent task asks for it.
        optional_dep = {"key": "t3", "depends_on": ["t1"], "on_dependency_failure": "skip"}
        assert dependency_state(optional_dep, {"t1": "FAILED"}, {"t1": False})[0] == "skipped"
        assert dependency_state(optional_dep, {"t1": "FAILED"}, {"t1": True})[0] == "blocked"
        assert dependency_state(optional_dep, {"t1": "FAILED"}, {"t1": False})
        strict = {"key": "t4", "depends_on": ["t1"], "on_dependency_failure": "block"}
        assert dependency_state(strict, {"t1": "FAILED"}, {"t1": False})[0] == "blocked"

    def test_conditions(self) -> None:
        tasks = [
            {"key": "t1", "condition": {}},
            {"key": "t2", "condition": {"when_task": "t1", "status_in": ["SUCCEEDED"]}},
        ]
        assert evaluate_conditions(tasks, {"t1": "SUCCEEDED"}) == {"t1": True, "t2": True}
        assert evaluate_conditions(tasks, {"t1": "FAILED"}) == {"t1": True, "t2": False}

    def test_task_key_pattern(self) -> None:
        assert TASK_KEY_PATTERN.fullmatch("t1")
        assert not TASK_KEY_PATTERN.fullmatch("T-1")
        assert not TASK_KEY_PATTERN.fullmatch("")


class TestLifecycleContracts:
    def test_workflow_transitions(self) -> None:
        assert contracts.allowed_workflow_transition("CREATED", "PLANNING")
        assert contracts.allowed_workflow_transition("AWAITING_APPROVAL", "READY")
        assert contracts.allowed_workflow_transition("RUNNING", "PAUSED")
        assert not contracts.allowed_workflow_transition("AWAITING_APPROVAL", "RUNNING")
        assert not contracts.allowed_workflow_transition("SUCCEEDED", "RUNNING")
        assert not contracts.allowed_workflow_transition("CANCELLED", "RUNNING")
        for terminal in contracts.WORKFLOW_TERMINAL:
            assert contracts.WORKFLOW_TRANSITIONS[terminal] == set()

    def test_task_transitions(self) -> None:
        assert contracts.allowed_task_transition("PENDING", "READY")
        assert contracts.allowed_task_transition("READY", "QUEUED")
        assert contracts.allowed_task_transition("QUEUED", "RUNNING")
        assert contracts.allowed_task_transition("RUNNING", "RETRYING")
        assert not contracts.allowed_task_transition("PENDING", "RUNNING")
        assert not contracts.allowed_task_transition("SUCCEEDED", "FAILED")
        assert not contracts.allowed_task_transition("CANCELLED", "RUNNING")
        assert contracts.allowed_recovery_reset("RUNNING")
        assert not contracts.allowed_recovery_reset("PENDING")

    def test_retryable_and_blocked_codes_are_disjoint(self) -> None:
        retryable = set(contracts.RETRYABLE_CODES)
        for code in ("MODEL_UNAVAILABLE", "TASK_TIMEOUT", "INFERENCE_TIMEOUT"):
            assert code in retryable
        for code in contracts.NON_RETRYABLE_EXAMPLES:
            assert code not in retryable
        assert "VALIDATION_FAILED" not in retryable
        assert "FORBIDDEN" not in retryable

    def test_condition_holds(self) -> None:
        assert contracts.condition_holds({}, {})
        assert contracts.condition_holds(
            {"when_task": "t1", "status_in": ["SUCCEEDED"]}, {"t1": "SUCCEEDED"}
        )
        assert not contracts.condition_holds(
            {"when_task": "t1", "status_in": ["SUCCEEDED"]}, {"t1": "FAILED"}
        )
        assert not contracts.condition_holds({"when_task": "t1"}, {"t1": "SUCCEEDED"})


class TestWorkflowOutcome:
    def test_all_mandatory_success_is_succeeded(self) -> None:
        tasks = [_task("t1", "SUCCEEDED"), _task("t2", "SUCCEEDED", required=False)]
        assert aggregation.workflow_outcome(tasks, cancel_requested=False)[0] == "SUCCEEDED"

    def test_optional_failure_is_partially_succeeded(self) -> None:
        tasks = [_task("t1", "SUCCEEDED"), _task("t2", "FAILED", required=False)]
        assert aggregation.workflow_outcome(tasks, cancel_requested=False)[0] == "PARTIALLY_SUCCEEDED"

    def test_optional_condition_skip_keeps_success(self) -> None:
        tasks = [
            _task("t1", "SUCCEEDED"),
            _task("t2", "SKIPPED", required=False, error_code="CONDITION_NOT_MET"),
        ]
        assert aggregation.workflow_outcome(tasks, cancel_requested=False)[0] == "SUCCEEDED"

    def test_mandatory_with_warnings_is_partial(self) -> None:
        tasks = [_task("t1", "SUCCEEDED_WITH_WARNINGS")]
        assert aggregation.workflow_outcome(tasks, cancel_requested=False)[0] == "PARTIALLY_SUCCEEDED"

    def test_mandatory_failure_never_succeeds(self) -> None:
        tasks = [_task("t1", "SUCCEEDED"), _task("t2", "FAILED")]
        assert aggregation.workflow_outcome(tasks, cancel_requested=False)[0] == "PARTIALLY_SUCCEEDED"
        tasks = [_task("t1", "FAILED")]
        assert aggregation.workflow_outcome(tasks, cancel_requested=False)[0] == "FAILED"
        tasks = [_task("t1", "BLOCKED")]
        assert aggregation.workflow_outcome(tasks, cancel_requested=False)[0] == "BLOCKED"

    def test_pending_task_is_not_reported_as_success(self) -> None:
        tasks = [_task("t1", "SUCCEEDED"), _task("t2", "PENDING")]
        status, reason = aggregation.workflow_outcome(tasks, cancel_requested=False)
        assert status == "FAILED" and "not terminal" in reason

    def test_cancel_requested_is_cancelled(self) -> None:
        tasks = [_task("t1", "CANCELLED")]
        assert aggregation.workflow_outcome(tasks, cancel_requested=True)[0] == "CANCELLED"


class TestConflictDetection:
    @staticmethod
    def _finding(
        agent: str,
        statement: str,
        *,
        support: str = "source",
        evidence_ids: list[str] | None = None,
        kind: str = "direct_observation",
    ) -> dict:
        return {
            "task_key": "t1" if agent == "agent.a" else "t2",
            "agent_id": agent,
            "agent_version": "1.0.0",
            "execution_id": f"exe_{agent}",
            "source_kind": "finding",
            "statement": statement,
            "kind": kind,
            "support": support,
            "evidence_ids": evidence_ids or [],
            "citations": [],
        }

    def test_conflicting_values_are_preserved_unresolved(self) -> None:
        findings = [
            self._finding("agent.a", "Revenue was 120 units.", evidence_ids=["evd_1"]),
            self._finding("agent.b", "Revenue was 150 units.", evidence_ids=["evd_2"]),
        ]
        conflicts = aggregation.detect_conflicts(findings)
        numeric = next(item for item in conflicts if item["type"] == "conflicting_values")
        assert numeric["resolution"] == "unresolved"
        assert set(numeric["task_keys"]) == {"t1", "t2"}
        assert {item["statement"] for item in numeric["findings"]} == {
            "Revenue was 120 units.",
            "Revenue was 150 units.",
        }

    def test_opposing_claims_are_detected(self) -> None:
        findings = [
            self._finding("agent.a", "The project is approved."),
            self._finding("agent.b", "The project is not approved."),
        ]
        conflicts = aggregation.detect_conflicts(findings)
        assert any(item["type"] == "opposing_claims" for item in conflicts)

    def test_unrelated_findings_do_not_conflict(self) -> None:
        findings = [
            self._finding("agent.a", "Revenue was 120 units."),
            self._finding("agent.b", "The warehouse is in Leeds."),
        ]
        assert aggregation.detect_conflicts(findings) == []

    def test_same_task_findings_do_not_conflict(self) -> None:
        findings = [
            self._finding("agent.a", "Revenue was 120 units."),
            self._finding("agent.a", "Revenue was 150 units."),
        ]
        assert aggregation.detect_conflicts(findings) == []
