"""Measure Phase 08 orchestration with the real API, scheduler, executor and aggregator.

The Model Router is the labelled deterministic stub (is_mock=True) with a fixed
simulated model latency. These numbers measure orchestration overhead, scheduling,
parallel overlap, retries, cancellation and aggregation. They do not measure real
local model inference time. Run from the repository root:

    PYTHONPATH=apps/api:. .venv/Scripts/python.exe benchmarks/run_orchestration.py
"""

from __future__ import annotations

import json
import statistics
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

from fastapi.testclient import TestClient

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))
if str(REPO / "tests") not in sys.path:
    sys.path.insert(0, str(REPO / "tests"))

from dynamism.config import Settings  # noqa: E402
from dynamism.db.models import Workflow  # noqa: E402
from dynamism.db.session import transaction  # noqa: E402
from dynamism.main import create_app  # noqa: E402
from phase07_helpers import make_project, make_task, seed_evidence  # noqa: E402
from phase08_helpers import (  # noqa: E402
    ScriptedRouter,
    patched_router,
    research_output,
    standard_outputs,
    unavailable_error,
)

PLAN_RUNS = 10
EXEC_RUNS = 5
AGG_RUNS = 20
CANCEL_RUNS = 3
TASK_DELAY_S = 0.15
CANCEL_DELAY_S = 2.0
PARALLEL_PLAN = [
    {"key": "t1", "agent_id": "research.source_analysis", "depends_on": []},
    {"key": "t2", "agent_id": "evidence.analysis", "depends_on": []},
    {"key": "t3", "agent_id": "content.summarisation", "depends_on": ["t1", "t2"]},
]
SUMMARY_PLAN = [
    {"key": "t1", "agent_id": "research.source_analysis", "depends_on": []},
    {"key": "t2", "agent_id": "content.summarisation", "depends_on": ["t1"]},
]
TERMINAL = {"SUCCEEDED", "PARTIALLY_SUCCEEDED", "FAILED", "BLOCKED", "CANCELLED"}


def _percentile(values: list[float], fraction: float) -> float | None:
    if len(values) < 5:
        return None
    ordered = sorted(values)
    return round(ordered[min(len(ordered) - 1, int(round(fraction * (len(ordered) - 1))))], 1)


def _metric(values: list[float]) -> dict[str, float | None]:
    return {
        "p50_ms": round(statistics.median(values), 1) if values else None,
        "p95_ms": _percentile(values, 1.0) if len(values) >= 5 else None,
        "min_ms": round(min(values), 1) if values else None,
        "max_ms": round(max(values), 1) if values else None,
        "n": len(values),
    }


def _wait(client: TestClient, workflow_id: str, timeout: float = 30.0) -> dict:
    deadline = time.monotonic() + timeout
    last: dict = {}
    while time.monotonic() < deadline:
        last = client.get(f"/api/v1/workflows/{workflow_id}").json()
        if last["status"] in TERMINAL:
            return last
        time.sleep(0.02)
    raise RuntimeError(f"workflow did not finish: {last.get('status')}")


def _fresh(client: TestClient, objective: str, *, max_parallelism: int | None = None) -> dict:
    fixture = BENCH_FIXTURE
    body: dict = {
        "project_id": fixture["project_id"],
        "task_id": fixture["task_id"],
        "objective": objective,
    }
    if max_parallelism is not None:
        body["max_parallelism"] = max_parallelism
    response = client.post("/api/v1/workflows", json=body)
    assert response.status_code == 201, response.text
    return response.json()


BENCH_FIXTURE: dict = {}


def _seed(client: TestClient) -> dict:
    project_id = make_project(client, "Orchestration benchmark")
    task_id = make_task(client, project_id)
    evidence_ids = seed_evidence(
        project_id,
        task_id,
        ["Revenue was 120 units in March.", "Costs were 80 units in March."],
        claims=["Revenue was 120 units."],
    )
    return {"project_id": project_id, "task_id": task_id, "evidence_ids": evidence_ids}


def benchmark_plan(client: TestClient) -> dict:
    objective = "Analyse the sources, review quality and prepare a summary."
    evd = BENCH_FIXTURE["evidence_ids"][0]
    model_ms: list[float] = []
    deterministic_ms: list[float] = []
    with patched_router(ScriptedRouter(plan=PARALLEL_PLAN, outputs=standard_outputs(evd), planner_delay=0.01)):
        for _ in range(PLAN_RUNS):
            started = time.perf_counter()
            workflow = _fresh(client, objective)
            model_ms.append((time.perf_counter() - started) * 1000)
            assert workflow["status"] in {"READY", "AWAITING_APPROVAL"}, workflow
            assert workflow["plan"]["validation"]["valid"] is True
    with patched_router(ScriptedRouter(plan=None, outputs=standard_outputs(evd))):
        for _ in range(PLAN_RUNS):
            started = time.perf_counter()
            workflow = _fresh(client, objective)
            deterministic_ms.append((time.perf_counter() - started) * 1000)
            assert workflow["planner_mode"] == "deterministic"
    return {
        "note": "POST /workflows measures interpretation, planning, validation and persistence with the stub planner.",
        "model_plan": _metric(model_ms),
        "deterministic_fallback": _metric(deterministic_ms),
    }


def benchmark_execution(client: TestClient, *, max_parallelism: int) -> dict:
    evd = BENCH_FIXTURE["evidence_ids"][0]
    wall_ms: list[float] = []
    queue_ms: list[float] = []
    task_ms: list[float] = []
    overlap_runs = 0
    max_concurrent_seen: list[int] = []
    outcomes: list[str] = []
    for _ in range(EXEC_RUNS):
        router = ScriptedRouter(
            plan=PARALLEL_PLAN,
            outputs=standard_outputs(evd),
            delay=TASK_DELAY_S,
        )
        with patched_router(router):
            workflow = _fresh(client, "Analyse the sources and prepare a summary.", max_parallelism=max_parallelism)
            assert workflow["status"] == "READY", workflow
            started = client.post(f"/api/v1/workflows/{workflow['id']}/execute")
            assert started.status_code == 200, started.text
            final = _wait(client, workflow["id"])
        assert final["status"] == "SUCCEEDED", final
        outcomes.append(final["status"])
        started_at = datetime.fromisoformat(final["started_at"].replace("Z", "+00:00"))
        finished_at = datetime.fromisoformat(final["finished_at"].replace("Z", "+00:00"))
        wall_ms.append((finished_at - started_at).total_seconds() * 1000)
        tasks = client.get(f"/api/v1/workflows/{workflow['id']}/tasks").json()["items"]
        queue_ms.extend(float(item["queue_ms"]) for item in tasks)
        task_ms.extend(float(item["duration_ms"]) for item in tasks)
        t1 = router.calls_for("research.source_analysis")[0]
        t2 = router.calls_for("evidence.analysis")[0]
        if t1["started"] < t2["ended"] and t2["started"] < t1["ended"]:
            overlap_runs += 1
        max_concurrent_seen.append(router.max_concurrent)
    return {
        "mode": f"max_parallelism={max_parallelism}",
        "runs": EXEC_RUNS,
        "successes": len(outcomes),
        "failures": EXEC_RUNS - len(outcomes),
        "failure_rate": round((EXEC_RUNS - len(outcomes)) / EXEC_RUNS, 4),
        "simulated_task_delay_ms": TASK_DELAY_S * 1000,
        "workflow_wall_ms": _metric(wall_ms),
        "workflow_wall_samples_ms": [round(value, 1) for value in wall_ms],
        "task_duration_ms": _metric(task_ms),
        "task_queue_latency_ms": _metric(queue_ms),
        "overlap_runs": overlap_runs,
        "max_concurrent_tasks_seen": max_concurrent_seen,
    }


def benchmark_aggregation(client: TestClient) -> dict:
    from dynamism.services.orchestration.aggregation import aggregate_workflow

    evd = BENCH_FIXTURE["evidence_ids"][0]
    router = ScriptedRouter(plan=PARALLEL_PLAN, outputs=standard_outputs(evd), delay=0.01)
    with patched_router(router):
        workflow = _fresh(client, "Analyse the sources and prepare a summary.")
        assert client.post(f"/api/v1/workflows/{workflow['id']}/execute").status_code == 200
        final = _wait(client, workflow["id"])
        assert final["status"] == "SUCCEEDED", final
    durations: list[float] = []
    with transaction() as session:
        row = session.get(Workflow, workflow["id"])
        tasks = sorted(row.tasks, key=lambda item: item.ordinal)
        aggregate_workflow(session, row, tasks)  # warm up relationships
        for _ in range(AGG_RUNS):
            started = time.perf_counter()
            result = aggregate_workflow(session, row, tasks)
            durations.append((time.perf_counter() - started) * 1000)
        assert result["findings"]
    return {
        "note": "Direct aggregate_workflow() call over a completed 3-task workflow, in-memory session.",
        "runs": AGG_RUNS,
        "aggregation_ms": _metric(durations),
        "findings": len(result["findings"]),
        "conflicts": len(result["conflicts"]),
    }


def benchmark_cancellation(client: TestClient) -> dict:
    evd = BENCH_FIXTURE["evidence_ids"][0]
    latencies: list[float] = []
    final_states: list[str] = []
    for _ in range(CANCEL_RUNS):
        router = ScriptedRouter(plan=PARALLEL_PLAN, outputs=standard_outputs(evd), delay=CANCEL_DELAY_S)
        with patched_router(router):
            workflow = _fresh(client, "Analyse the sources and prepare a summary.")
            assert client.post(f"/api/v1/workflows/{workflow['id']}/execute").status_code == 200
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                tasks = client.get(f"/api/v1/workflows/{workflow['id']}/tasks").json()["items"]
                if any(item["status"] == "RUNNING" for item in tasks):
                    break
                time.sleep(0.01)
            started = time.perf_counter()
            assert client.post(f"/api/v1/workflows/{workflow['id']}/cancel").status_code == 200
            final = _wait(client, workflow["id"], timeout=5)
            latencies.append((time.perf_counter() - started) * 1000)
            final_states.append(final["status"])
    return {
        "note": "Measured from POST /cancel to the CANCELLED terminal state while tasks wait on a 2 s stub call.",
        "runs": CANCEL_RUNS,
        "cancel_latency_ms": _metric(latencies),
        "final_states": final_states,
    }


def benchmark_retry(client: TestClient) -> dict:
    evd = BENCH_FIXTURE["evidence_ids"][0]
    outputs = standard_outputs(evd)
    outputs["research.source_analysis"] = [unavailable_error(), research_output(evd)]
    router = ScriptedRouter(plan=SUMMARY_PLAN, outputs=outputs, delay=0.02)
    with patched_router(router):
        workflow = _fresh(client, "Analyse the sources and prepare a summary.")
        assert client.post(f"/api/v1/workflows/{workflow['id']}/execute").status_code == 200
        final = _wait(client, workflow["id"])
    assert final["status"] == "SUCCEEDED", final
    task = client.get(f"/api/v1/workflows/{workflow['id']}/tasks/t1").json()
    return {
        "note": "One injected retryable MODEL_UNAVAILABLE error, then success.",
        "final_status": final["status"],
        "t1_attempts": task["attempt"],
        "t1_executions": len(task["executions"]),
        "retry_count": task["attempt"] - 1,
    }


def _markdown(report: dict) -> str:
    plan = report["plan"]
    seq = report["sequential"]
    par = report["parallel"]
    agg = report["aggregation"]
    cancel = report["cancellation"]
    retry = report["retry"]
    lines = [
        "# DYNAMISM — Phase 08 Orchestration Performance",
        "",
        f"Measured at {report['generated_at']}.",
        "",
        "All runs use the real FastAPI routes, SQLite schema, orchestration executor and Phase 07",
        "agent runtime. The Model Router is the labelled deterministic stub with fixed simulated",
        "latency, so these numbers show orchestration behaviour, not real model inference speed.",
        "",
        "## Planning (POST /workflows)",
        "",
        "| Path | p50 ms | p95 ms | min ms | max ms | n |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for label, key in (("Model proposal (stub)", "model_plan"), ("Deterministic fallback", "deterministic_fallback")):
        metric = plan[key]
        lines.append(
            f"| {label} | {metric['p50_ms']} | {metric['p95_ms']} | {metric['min_ms']} | {metric['max_ms']} | {metric['n']} |"
        )
    lines += [
        "",
        "## Sequential vs parallel execution",
        "",
        f"Three tasks per workflow (t1 and t2 independent, t3 depends on both). Simulated task delay {TASK_DELAY_S * 1000:.0f} ms.",
        "",
        "| Mode | Runs | Failures | Workflow wall p50 ms | p95 ms | Task duration p50 ms | Queue latency p50 ms | Overlap runs | Max concurrent seen |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for block in (seq, par):
        lines.append(
            f"| {block['mode']} | {block['runs']} | {block['failures']} | {block['workflow_wall_ms']['p50_ms']} | "
            f"{block['workflow_wall_ms']['p95_ms']} | {block['task_duration_ms']['p50_ms']} | "
            f"{block['task_queue_latency_ms']['p50_ms']} | {block['overlap_runs']} | {block['max_concurrent_tasks_seen']} |"
        )
    speedup = None
    if seq["workflow_wall_ms"]["p50_ms"] and par["workflow_wall_ms"]["p50_ms"]:
        speedup = round(seq["workflow_wall_ms"]["p50_ms"] / par["workflow_wall_ms"]["p50_ms"], 2)
    lines += [
        "",
        f"Measured wall-time ratio (sequential p50 / parallel p50): {speedup if speedup is not None else 'not computed'}.",
        "Overlap runs counts runs where the t1 and t2 router calls actually overlapped in time.",
        "",
        "## Aggregation",
        "",
        f"Direct `aggregate_workflow()` over a completed workflow: p50 {agg['aggregation_ms']['p50_ms']} ms, "
        f"p95 {agg['aggregation_ms']['p95_ms']} ms over {agg['runs']} runs "
        f"({agg['findings']} findings, {agg['conflicts']} conflicts).",
        "",
        "## Cancellation",
        "",
        f"Cancel latency while tasks wait on a {CANCEL_DELAY_S:.0f} s stub call: "
        f"p50 {cancel['cancel_latency_ms']['p50_ms']} ms, max {cancel['cancel_latency_ms']['max_ms']} ms "
        f"over {cancel['runs']} runs; final states: {', '.join(cancel['final_states'])}.",
        "",
        "## Retry",
        "",
        f"One injected retryable error: final status {retry['final_status']}, t1 attempts {retry['t1_attempts']}, "
        f"t1 executions {retry['t1_executions']}, retries {retry['retry_count']}.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="dynamism-orchestration-bench-", ignore_cleanup_errors=True) as tmp:
        settings = Settings(
            environment="test",
            data_dir=Path(tmp) / "data",
            database_url=f"sqlite:///{(Path(tmp) / 'orchestration.db').as_posix()}",
            log_level="WARNING",
            gateway_url="http://127.0.0.1:9",
        )
        settings.ensure_directories()
        app = create_app(settings)
        with TestClient(app) as client:
            BENCH_FIXTURE.update(_seed(client))
            report = {
                "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "router": "labelled deterministic stub (is_mock=True); simulated latency only",
                "plan": benchmark_plan(client),
                "sequential": benchmark_execution(client, max_parallelism=1),
                "parallel": benchmark_execution(client, max_parallelism=2),
                "aggregation": benchmark_aggregation(client),
                "cancellation": benchmark_cancellation(client),
                "retry": benchmark_retry(client),
            }
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    results = REPO / "benchmarks" / "results"
    results.mkdir(parents=True, exist_ok=True)
    (results / f"orchestration-{stamp}.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    markdown = _markdown(report)
    (results / "orchestration-latest.md").write_text(markdown, encoding="utf-8")
    print(markdown)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
