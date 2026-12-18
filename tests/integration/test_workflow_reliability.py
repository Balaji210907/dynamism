"""Phase 08 reliability tests: timeouts and recovery after a worker process crash."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

from phase07_helpers import make_project, make_task, seed_evidence
from phase08_helpers import (
    SUMMARY_PLAN,
    ScriptedRouter,
    create_workflow,
    evidence_analysis_output,
    patched_router,
    research_output,
    standard_outputs,
    summary_output,
    wait_for,
)

REPO = Path(__file__).resolve().parents[2]
HELPER = Path(__file__).resolve().parents[1] / "wf_worker_helper.py"

RECOVERY_PLAN = [
    {"key": "t1", "agent_id": "research.source_analysis", "depends_on": []},
    {"key": "t2", "agent_id": "evidence.analysis", "depends_on": []},
    {"key": "t3", "agent_id": "content.summarisation", "depends_on": ["t1", "t2"]},
]


def _setup(client, *, name: str = "Workflow reliability project") -> dict:
    project_id = make_project(client, name)
    task_id = make_task(client, project_id)
    evidence_ids = seed_evidence(
        project_id,
        task_id,
        ["Revenue was 120 units at the close of March.", "Costs were 80 units in March."],
        claims=["Revenue was 120 units."],
    )
    return {"project_id": project_id, "task_id": task_id, "evidence_ids": evidence_ids}


def _tasks(client, workflow_id: str) -> dict[str, dict]:
    items = client.get(f"/api/v1/workflows/{workflow_id}/tasks").json()["items"]
    return {item["task_key"]: item for item in items}


def _spawn_worker(config_path: Path) -> subprocess.Popen[str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join([str(REPO / "apps" / "api"), str(REPO)])
    return subprocess.Popen(
        [sys.executable, str(HELPER), str(config_path)],
        cwd=str(REPO),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def test_worker_process_crash_and_restart_recovers_without_repeating_completed_tasks(
    settings, client, tmp_path
) -> None:
    """Real crash test: a child process runs the workflow, is killed mid-task, then restarted."""
    fixture = _setup(client)
    evd = fixture["evidence_ids"][0]
    outputs = standard_outputs(evd)
    router = ScriptedRouter(plan=RECOVERY_PLAN, outputs=outputs, delay=0.01)
    with patched_router(router):
        response = create_workflow(
            client,
            fixture["project_id"],
            fixture["task_id"],
            objective="Analyse the sources and prepare a summary.",
        )
    assert response.status_code == 201, response.text
    workflow = response.json()
    wf_id = workflow["id"]
    assert workflow["status"] == "READY", workflow

    # Mark RUNNING without an in-process coordinator: only the child process runs tasks.
    from dynamism.db.session import transaction
    from dynamism.services.orchestration import service
    from dynamism.services.security.policy import PolicyEnforcer, local_principal

    with transaction() as session:
        service.prepare_execute(session, wf_id, PolicyEnforcer(local_principal()))
    assert client.get(f"/api/v1/workflows/{wf_id}").json()["status"] == "RUNNING"

    log_path = tmp_path / "router-calls.jsonl"
    config = {
        "data_dir": str(settings.data_dir),
        "database_url": settings.effective_database_url,
        "log": str(log_path),
        "delays": {
            "research.source_analysis": 0.05,
            "evidence.analysis": 6.0,
            "content.summarisation": 0.02,
        },
        "outputs": {
            "research.source_analysis": research_output(evd),
            "evidence.analysis": evidence_analysis_output(evd),
            "content.summarisation": summary_output(evd),
        },
    }
    config_path = tmp_path / "worker-1.json"
    config_path.write_text(json.dumps(config), encoding="utf-8")

    first = _spawn_worker(config_path)
    try:
        # Wait until t1 succeeded and the slow task t2 is running, then crash the worker.
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            tasks = _tasks(client, wf_id)
            if tasks["t1"]["status"] == "SUCCEEDED" and tasks["t2"]["status"] == "RUNNING":
                break
            time.sleep(0.05)
        else:  # pragma: no cover - diagnostic
            raise AssertionError((_tasks(client, wf_id), first.poll()))
        assert tasks["t3"]["status"] == "PENDING"
        time.sleep(0.3)  # let the interrupted execution start its slow model call
        first.kill()
        first.wait(timeout=10)
    finally:
        if first.poll() is None:  # pragma: no cover - cleanup
            first.kill()

    after_crash = _tasks(client, wf_id)
    assert after_crash["t1"]["status"] == "SUCCEEDED"
    assert after_crash["t1"]["execution_id"]
    assert after_crash["t2"]["status"] == "RUNNING"  # interrupted, not completed
    assert after_crash["t3"]["status"] == "PENDING"

    # Restart: a new worker process resumes from the persisted state.
    config["delays"]["evidence.analysis"] = 0.05
    config_path.write_text(json.dumps(config), encoding="utf-8")
    second = _spawn_worker(config_path)
    try:
        final = wait_for(client, wf_id, timeout=40)
        assert final["status"] == "SUCCEEDED", final
        stdout, stderr = second.communicate(timeout=20)
    finally:
        if second.poll() is None:  # pragma: no cover - cleanup on failure
            second.kill()
            second.communicate(timeout=10)
    assert second.returncode == 0, (stdout, stderr)
    assert json.loads(stdout.strip().splitlines()[-1])["resumed"] == [wf_id]

    tasks = _tasks(client, wf_id)
    # The completed task kept its single execution and was not run again.
    assert tasks["t1"]["status"] == "SUCCEEDED"
    assert tasks["t1"]["attempt"] == 1
    assert len(tasks["t1"]["executions"]) == 1
    assert tasks["t1"]["execution_id"] == after_crash["t1"]["execution_id"]
    # The interrupted task was reset, then executed once more with a new attempt.
    assert tasks["t2"]["status"] == "SUCCEEDED"
    assert tasks["t2"]["attempt"] == 2
    # The dependent task ran once, after both prerequisites succeeded.
    assert tasks["t3"]["status"] == "SUCCEEDED"
    assert tasks["t3"]["attempt"] == 1
    assert tasks["t3"]["started_at"] >= max(tasks["t1"]["finished_at"], tasks["t2"]["finished_at"])

    warnings = final["recovery_warnings"]
    assert any(item.startswith("RECOVERY_INTERRUPTED_TASK_RESET:t2") for item in warnings), warnings
    assert not any(":t1" in item for item in warnings), warnings
    result = client.get(f"/api/v1/workflows/{wf_id}/result").json()
    assert result["completeness"]["all_mandatory_complete"] is True
    checkpoints = client.get(f"/api/v1/workflows/{wf_id}/checkpoints").json()["items"]
    assert any(item["reason"] == "terminal" for item in checkpoints)

    # Actual router call log from both child processes. The interrupted t2 call started
    # once and never finished; the resumed process started and finished it once more.
    records = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    calls: dict[tuple[str, str], list[float]] = {}
    for record in records:
        calls.setdefault((record["agent_id"], record["event"]), []).append(record["at"])
    assert len(calls[("research.source_analysis", "start")]) == 1, calls
    assert len(calls[("research.source_analysis", "end")]) == 1, calls
    assert len(calls[("evidence.analysis", "start")]) == 2, calls
    assert len(calls[("evidence.analysis", "end")]) == 1, calls
    assert len(calls[("content.summarisation", "start")]) == 1, calls
    t1_ended = calls[("research.source_analysis", "end")][0]
    t2_resumed_ended = calls[("evidence.analysis", "end")][0]
    t3_started = calls[("content.summarisation", "start")][0]
    assert t3_started >= t2_resumed_ended - 0.05
    assert t3_started >= t1_ended - 0.05


def test_task_timeout_is_enforced_retried_and_not_overwritten(settings) -> None:
    from fastapi.testclient import TestClient

    from dynamism.main import create_app

    test_settings = settings.model_copy(update={"orchestrator_task_timeout_seconds": 1})
    app = create_app(test_settings)
    with TestClient(app) as client:
        fixture = _setup(client, name="Workflow timeout project")
        evd = fixture["evidence_ids"][0]
        router = ScriptedRouter(
            plan=SUMMARY_PLAN,
            outputs=standard_outputs(evd),
            delays={"research.source_analysis": 1.7, "content.summarisation": 0.01},
        )
        with patched_router(router):
            response = create_workflow(
                client,
                fixture["project_id"],
                fixture["task_id"],
                objective="Analyse the sources and prepare a summary.",
            )
            workflow = response.json()
            assert workflow["status"] == "READY", workflow
            assert client.post(f"/api/v1/workflows/{workflow['id']}/execute").status_code == 200
            started = time.monotonic()
            final = wait_for(client, workflow["id"], timeout=15)
            elapsed = time.monotonic() - started
            assert final["status"] == "FAILED", final
            assert elapsed < 12, elapsed
            tasks = _tasks(client, workflow["id"])
            assert tasks["t1"]["status"] == "FAILED"
            assert tasks["t1"]["error_code"] == "TASK_TIMEOUT"
            assert tasks["t1"]["attempt"] == 2  # bounded by orchestrator_max_task_attempts
            assert len(tasks["t1"]["executions"]) == 2
            assert len(router.calls_for("research.source_analysis")) == 2
            assert tasks["t2"]["status"] in {"BLOCKED", "SKIPPED"}
            assert tasks["t2"]["error_code"] in {"DEPENDENCY_FAILED", "DEPENDENCY_SKIPPED"}
            execution_ids = [ref["execution_id"] for ref in tasks["t1"]["executions"]]
            # Let the abandoned slow calls finish; they must not overwrite the timeout state.
            time.sleep(2.2)
            for execution_id in execution_ids:
                record = client.get(f"/api/v1/agent-executions/{execution_id}").json()
                assert record["status"] in {"FAILED", "CANCELLED"}, record
                assert record["output"] is None
            result = client.get(f"/api/v1/workflows/{workflow['id']}/result").json()
            assert result["workflow_status"] == "FAILED"
            assert result["completeness"]["mandatory_failed"] == 1
            events = client.get(f"/api/v1/workflows/{workflow['id']}/events?after=0").text
            assert "workflow.task.retried" in events
            assert "workflow.task.failed" in events
