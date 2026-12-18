"""Shared Phase 08 test helpers. No production code imports this module."""

from __future__ import annotations

import json
import re
import threading
import time
from contextlib import contextmanager
from typing import Any

from dynamism.errors import DynamismError, ErrorCode
from phase07_helpers import (  # noqa: F401 - re-exported for tests
    evidence_analysis_output,
    governance_output,
    make_project,
    make_task,
    research_output,
    seed_evidence,
    seed_task,
    summary_output,
)

AGENT_PATTERN = re.compile(r"AGENT CONTRACT \(([a-zA-Z0-9_.\-]+)@")
EVIDENCE_PATTERN = re.compile(r"\b(evd_[A-Za-z0-9]+)\b")

FULL_PLAN = [
    {"key": "t1", "agent_id": "research.source_analysis", "depends_on": []},
    {"key": "t2", "agent_id": "evidence.analysis", "depends_on": []},
    {"key": "t3", "agent_id": "governance.evidence_review", "depends_on": ["t1", "t2"]},
    {"key": "t4", "agent_id": "content.summarisation", "depends_on": ["t1", "t2", "t3"]},
]
PARALLEL_PLAN = [
    {"key": "t1", "agent_id": "research.source_analysis", "depends_on": []},
    {"key": "t2", "agent_id": "evidence.analysis", "depends_on": []},
]
GOVERNANCE_PLAN = [
    {"key": "t1", "agent_id": "research.source_analysis", "depends_on": []},
    {"key": "t2", "agent_id": "governance.evidence_review", "depends_on": ["t1"]},
]
SUMMARY_PLAN = [
    {"key": "t1", "agent_id": "research.source_analysis", "depends_on": []},
    {"key": "t2", "agent_id": "content.summarisation", "depends_on": ["t1"]},
]


def unavailable_error() -> DynamismError:
    return DynamismError(
        ErrorCode.MODEL_UNAVAILABLE, 503, "Local inference failed", "The gateway is not running."
    )


def _envelope(output: Any, *, is_mock: bool = True) -> dict[str, Any]:
    if isinstance(output, str):
        content = output
        parsed = None
    else:
        content = json.dumps(output)
        parsed = output
    return {
        "status": "ok",
        "output": {"content": content, "parsed": parsed},
        "model": {
            "id": "mdl_stub",
            "name": "stub-instruct",
            "runtime": "stub",
            "version_digest": "sha256:stub",
            "is_mock": is_mock,
        },
        "usage": {"completion_tokens": 12, "total_tokens": 24},
        "timing": {"total_ms": 10},
    }


class ScriptedRouter:
    """Thread-safe deterministic router stub for orchestration tests.

    It always labels itself as a mock runtime. Tests provide the plan proposal and
    per-agent output queues; exceptions in a queue simulate runtime failures.
    """

    def __init__(
        self,
        *,
        plan: Any = None,
        outputs: dict[str, list[Any]] | None = None,
        delay: float = 0.0,
        delays: dict[str, float] | None = None,
        planner_delay: float = 0.0,
        is_mock: bool = True,
        capabilities: dict[str, Any] | None = None,
        caps_error: Exception | None = None,
    ) -> None:
        self.plan = plan
        self.outputs = {key: list(value) for key, value in (outputs or {}).items()}
        self.delay = delay
        self.delays = delays or {}
        self.planner_delay = planner_delay
        self.is_mock = is_mock
        self.capabilities_map = capabilities if capabilities is not None else {"chat": ["mdl_stub"]}
        self.caps_error = caps_error
        self.lock = threading.Lock()
        self.calls: list[dict[str, Any]] = []
        self.task_calls: list[dict[str, Any]] = []
        self.planner_calls = 0
        self.concurrent = 0
        self.max_concurrent = 0
        self._counter = 0

    def capabilities(self) -> dict[str, Any]:
        if self.caps_error is not None:
            raise self.caps_error
        return {"capabilities": self.capabilities_map, "models": 1}

    def generate(self, messages: list[dict[str, str]], **kwargs: Any) -> dict[str, Any]:
        schema = ((kwargs.get("response_format") or {}).get("schema")) or {}
        if set((schema.get("properties") or {}).keys()) == {"tasks"}:
            with self.lock:
                self.planner_calls += 1
                self.calls.append({"messages": messages, **kwargs})
                plan = self.plan
            if self.planner_delay:
                time.sleep(self.planner_delay)
            if plan is None:
                raise unavailable_error()
            if isinstance(plan, Exception):
                raise plan
            output = plan if isinstance(plan, dict) else {"tasks": plan}
            return _envelope(output, is_mock=self.is_mock)
        text = "\n".join(str(item.get("content") or "") for item in messages)
        match = AGENT_PATTERN.search(text)
        agent_id = match.group(1) if match else "unknown"
        with self.lock:
            queue = self.outputs.get(agent_id) or []
            if queue:
                output = queue.pop(0)
            elif self.outputs.get("*"):
                output = self.outputs["*"].pop(0)
            else:
                output = {"summary": "Stub output without configured data."}
            delay = self.delays.get(agent_id, self.delay)
            self._counter += 1
            call_id = self._counter
            started = time.monotonic()
            self.calls.append({"messages": messages, "agent_id": agent_id, **kwargs})
            self.concurrent += 1
            self.max_concurrent = max(self.max_concurrent, self.concurrent)
            record = {
                "id": call_id,
                "agent_id": agent_id,
                "started": started,
                "ended": None,
                "status": "RUNNING",
                "error": None,
                "message_text": text,
                "evidence_ids": EVIDENCE_PATTERN.findall(text),
            }
            self.task_calls.append(record)
        try:
            time.sleep(delay)
            if isinstance(output, Exception):
                raise output
            status = "OK"
            return _envelope(output, is_mock=self.is_mock)
        except Exception as exc:  # noqa: BLE001 - recorded for assertions, then re-raised
            status = "ERROR"
            record["error"] = str(exc)
            raise
        finally:
            with self.lock:
                self.concurrent -= 1
                record["ended"] = time.monotonic()
                record["status"] = status

    def calls_for(self, agent_id: str) -> list[dict[str, Any]]:
        with self.lock:
            return [item for item in self.task_calls if item["agent_id"] == agent_id]


def standard_outputs(evidence_id: str, *, research: str | None = None, governance: list[dict[str, Any]] | None = None) -> dict[str, list[Any]]:
    return {
        "research.source_analysis": [research_output(evidence_id, research or "Revenue was 120 units.")],
        "evidence.analysis": [evidence_analysis_output(evidence_id)],
        "governance.evidence_review": [{"overall": "One claim needs a stronger citation.", "findings": governance or [{"code": "UNSUPPORTED_CLAIM", "severity": "medium", "target": "claim-1", "detail": "The claim has no linked source.", "evidence_ids": [evidence_id]}]}],
        "content.summarisation": [summary_output(evidence_id)],
    }


@contextmanager
def patched_router(router: Any):
    from dynamism.services.orchestration import providers

    previous = providers.router_provider
    providers.router_provider = lambda: router
    try:
        yield router
    finally:
        providers.router_provider = previous


def create_workflow(
    client,
    project_id: str,
    task_id: str,
    *,
    objective: str = "Analyse the sources, review quality and prepare a management summary.",
    headers: dict[str, str] | None = None,
    **body: Any,
):
    payload = {"project_id": project_id, "task_id": task_id, "objective": objective, **body}
    return client.post("/api/v1/workflows", json=payload, headers=headers or {})


def wait_for(client, workflow_id: str, statuses: set[str] | None = None, *, timeout: float = 20.0) -> dict[str, Any]:
    wanted = statuses or {"SUCCEEDED", "PARTIALLY_SUCCEEDED", "FAILED", "BLOCKED", "CANCELLED"}
    deadline = time.monotonic() + timeout
    last: dict[str, Any] = {}
    while time.monotonic() < deadline:
        response = client.get(f"/api/v1/workflows/{workflow_id}")
        assert response.status_code == 200, response.text
        last = response.json()
        if last["status"] in wanted:
            return last
        time.sleep(0.03)
    raise AssertionError(f"workflow {workflow_id} did not reach {wanted}; last status {last.get('status')}")
