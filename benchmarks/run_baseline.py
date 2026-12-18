"""Reproducible Phase 02 baseline harness.

Runs entirely on this machine against a temporary data root, or against a live API with
``--base-url``. It reports what it measured and nothing else. Thresholds are NOT defined
here; see docs/PERFORMANCE_ACCEPTANCE_CRITERIA.md.

Usage (from the repository root):
    .venv/Scripts/python.exe benchmarks/run_baseline.py
    .venv/Scripts/python.exe benchmarks/run_baseline.py --base-url http://127.0.0.1:8000
"""

from __future__ import annotations

import argparse
import io
import json
import platform
import sys
import tempfile
import time
import tracemalloc
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
API_DIR = REPO_ROOT / "apps" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

RESULTS_DIR = REPO_ROOT / "benchmarks" / "results"


@dataclass
class Sample:
    name: str
    count: int
    p50_ms: float
    p95_ms: float
    min_ms: float
    max_ms: float


def percentile(values: list[float], p: float) -> float:
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * p
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def summarise(name: str, values: list[float]) -> Sample:
    return Sample(
        name=name,
        count=len(values),
        p50_ms=round(percentile(values, 0.50), 2),
        p95_ms=round(percentile(values, 0.95), 2),
        min_ms=round(min(values), 2),
        max_ms=round(max(values), 2),
    )


def run_in_process() -> dict[str, object]:
    from fastapi.testclient import TestClient

    from dynamism.config import Settings
    from dynamism.main import create_app
    from dynamism.worker import run_once

    tmp = Path(tempfile.mkdtemp(prefix="dynamism-bench-"))
    settings = Settings(
        environment="benchmark",
        data_dir=tmp,
        database_url=f"sqlite:///{(tmp / 'bench.db').as_posix()}",
        log_level="WARNING",
        gateway_url="http://127.0.0.1:9",
        gateway_timeout_seconds=0.2,
    )
    app = create_app(settings)
    samples: list[Sample] = []
    notes: list[str] = []

    tracemalloc.start()
    with TestClient(app) as client:
        health_times = []
        for _ in range(30):
            started = time.perf_counter()
            response = client.get("/api/v1/health")
            health_times.append((time.perf_counter() - started) * 1000)
            assert response.status_code == 200
        samples.append(summarise("GET /health", health_times))

        project_times = []
        project_ids = []
        for index in range(20):
            started = time.perf_counter()
            response = client.post("/api/v1/projects", json={"name": f"Bench project {index}"})
            project_times.append((time.perf_counter() - started) * 1000)
            project_ids.append(response.json()["id"])
        samples.append(summarise("POST /projects", project_times))

        list_times = []
        for _ in range(30):
            started = time.perf_counter()
            client.get("/api/v1/projects?limit=50")
            list_times.append((time.perf_counter() - started) * 1000)
        samples.append(summarise("GET /projects (20 rows)", list_times))

        task_times = []
        task_ids = []
        for index in range(15):
            started = time.perf_counter()
            response = client.post(
                "/api/v1/tasks",
                json={
                    "project_id": project_ids[0],
                    "title": f"Bench task {index}",
                    "inputs": [{"kind": "prompt", "text": "Summarise the quarter for the board."}],
                },
            )
            task_times.append((time.perf_counter() - started) * 1000)
            task_ids.append(response.json()["id"])
        samples.append(summarise("POST /tasks (prompt input)", task_times))

        payload = ("# Baseline\n\n" + "Evidence line.\n" * 20000).encode("utf-8")
        upload_times = []
        upload = None
        for _ in range(5):
            started = time.perf_counter()
            upload = client.post(
                "/api/v1/uploads",
                files={"file": ("baseline.md", io.BytesIO(payload), "text/markdown")},
                data={"project_id": project_ids[0]},
            )
            upload_times.append((time.perf_counter() - started) * 1000)
            assert upload.status_code == 201, upload.text
        samples.append(summarise(f"POST /uploads ({len(payload) / 1024:.0f} KiB)", upload_times))

        # End-to-end preparation: start, then measure unlock of the SSE stream.
        task_id = task_ids[0]
        started = time.perf_counter()
        client.post(f"/api/v1/tasks/{task_id}/start")
        queue_ms = (time.perf_counter() - started) * 1000
        worker_started = time.perf_counter()
        assert run_once("benchmark-worker") is True
        worker_ms = (time.perf_counter() - worker_started) * 1000
        stream_started = time.perf_counter()
        stream = client.get(f"/api/v1/tasks/{task_id}/events?after=0", timeout=30)
        first_event_ms = (time.perf_counter() - stream_started) * 1000
        assert "task.planned" in stream.text

        notes.append(f"Queue insertion (POST /tasks/{{id}}/start): {queue_ms:.2f} ms")
        notes.append(f"Worker turn (prepare job, 3 stages + events): {worker_ms:.2f} ms")
        notes.append(f"SSE replay of a completed task until terminal event: {first_event_ms:.2f} ms")

        summary = client.get("/api/v1/metrics/summary").json()
        stage_timings = summary["stages"]

        chat_times = []
        conversation_id = client.post("/api/v1/assistant/conversations", json={}).json()["id"]
        for _ in range(10):
            started = time.perf_counter()
            client.post(
                f"/api/v1/assistant/conversations/{conversation_id}/messages",
                json={"content": "How do I create a project?"},
            )
            chat_times.append((time.perf_counter() - started) * 1000)
        samples.append(summarise("POST assistant message (mock provider)", chat_times))

    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    return {
        "mode": "in-process (FastAPI TestClient)",
        "samples": [asdict(sample) for sample in samples],
        "notes": notes,
        "stage_metrics": stage_timings,
        "python_traced_memory": {"current_mb": round(current / 1024 / 1024, 2), "peak_mb": round(peak / 1024 / 1024, 2)},
        "limitations": [
            "In-process timing excludes real network latency but includes the full ASGI stack.",
            "tracemalloc measures Python allocations only, not RSS or VRAM.",
            "The mock assistant provider does no inference; Phase 06 must re-baseline.",
        ],
    }


def run_http(base_url: str) -> dict[str, object]:
    import httpx

    base = base_url.rstrip("/")
    samples: list[Sample] = []
    with httpx.Client(base_url=base, timeout=30.0) as client:
        health = []
        for _ in range(30):
            started = time.perf_counter()
            response = client.get("/health")
            health.append((time.perf_counter() - started) * 1000)
            assert response.status_code == 200
        samples.append(summarise("GET /health", health))

        projects = []
        project_ids = []
        for index in range(20):
            started = time.perf_counter()
            response = client.post("/projects", json={"name": f"HTTP bench {index}"})
            projects.append((time.perf_counter() - started) * 1000)
            project_ids.append(response.json()["id"])
        samples.append(summarise("POST /projects", projects))

        tasks = []
        for index in range(15):
            started = time.perf_counter()
            client.post(
                "/tasks",
                json={
                    "project_id": project_ids[0],
                    "title": f"HTTP task {index}",
                    "inputs": [{"kind": "prompt", "text": "Benchmark prompt."}],
                },
            )
            tasks.append((time.perf_counter() - started) * 1000)
        samples.append(summarise("POST /tasks", tasks))

    return {
        "mode": f"http ({base})",
        "samples": [asdict(sample) for sample in samples],
        "notes": ["Live server measurement; start API and worker with scripts/dev.ps1."],
        "limitations": ["Worker end-to-end and stage metrics are only measured in-process."],
    }


def to_markdown(result: dict[str, object]) -> str:
    lines = [
        "# DYNAMISM — Phase 02 baseline run",
        "",
        f"- Generated: {datetime.now(UTC).isoformat(timespec='seconds').replace('+00:00', 'Z')}",
        f"- Mode: {result['mode']}",
        f"- Platform: {platform.platform()}",
        f"- Python: {platform.python_version()}",
        f"- CPU count: {platform.os.cpu_count() if hasattr(platform, 'os') else 'unknown'}",
        "",
        "| Measurement | n | p50 ms | p95 ms | min ms | max ms |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for sample in result["samples"]:  # type: ignore[union-attr]
        lines.append(
            f"| {sample['name']} | {sample['count']} | {sample['p50_ms']} | {sample['p95_ms']} | "
            f"{sample['min_ms']} | {sample['max_ms']} |"
        )
    lines += ["", "## Notes", ""]
    for note in result.get("notes", []):
        lines.append(f"- {note}")
    stage_metrics = result.get("stage_metrics") or {}
    if stage_metrics:
        lines += ["", "## Internal stage metrics", "", "| Stage | n | p50 ms | p95 ms | Error rate |", "|---|---:|---:|---:|---:|"]
        for stage, values in sorted(stage_metrics.items()):  # type: ignore[union-attr]
            lines.append(
                f"| {stage} | {values['count']} | {values['p50_ms']} | {values['p95_ms']} | {values['error_rate']} |"
            )
    memory = result.get("python_traced_memory")
    if memory:
        lines += ["", f"Python traced memory (peak, allocations only): {memory['peak_mb']} MB"]
    lines += ["", "## Limitations", ""]
    for limitation in result.get("limitations", []):
        lines.append(f"- {limitation}")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="DYNAMISM Phase 02 baseline benchmark")
    parser.add_argument("--base-url", default=None, help="Measure a running API instead of in-process")
    args = parser.parse_args(argv)

    result = run_http(args.base_url) if args.base_url else run_in_process()

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    (RESULTS_DIR / f"baseline-{stamp}.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    markdown = to_markdown(result)
    (RESULTS_DIR / "latest.md").write_text(markdown, encoding="utf-8")
    print(markdown)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
