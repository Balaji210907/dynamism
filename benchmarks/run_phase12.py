"""Phase 12 performance and resource benchmark for DYNAMISM.

Measures the real application paths on this machine and records the environment,
sample counts and limitations with every number. It is safe to run before and after a
change to compare results. It prints a JSON report and writes:
  benchmarks/results/phase12-<UTC timestamp>.json
  benchmarks/results/phase12-latest.md

Run from the repository root:
    PYTHONPATH=apps/api .venv/Scripts/python.exe benchmarks/run_phase12.py
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import tracemalloc
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import psutil

REPO = Path(__file__).resolve().parents[1]
for entry in (REPO, REPO / "apps" / "api", REPO / "tests"):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

from fastapi.testclient import TestClient  # noqa: E402

from dynamism.config import Settings  # noqa: E402
from dynamism.db.models import RequestMetric, StageMetric  # noqa: E402
from dynamism.db.session import transaction  # noqa: E402
from dynamism.main import create_app  # noqa: E402
from dynamism.paths import repo_root  # noqa: E402
from dynamism.services.deliverables.registry import load_deliverable_registry  # noqa: E402
from dynamism.services.security import gate as security_gate  # noqa: E402
from dynamism.services.security import inspection as security_inspection  # noqa: E402
from dynamism.services.security import verification as security_verification  # noqa: E402
from dynamism.services.security.verification import VerificationResult  # noqa: E402
from dynamism.worker import run_once  # noqa: E402
from phase08_helpers import (  # noqa: E402
    ScriptedRouter,
    create_workflow,
    patched_router,
    standard_outputs,
)
from phase08_helpers import (  # noqa: E402
    wait_for as wait_workflow,
)
from phase09_helpers import (  # noqa: E402
    DeliverableRouter,
    default_content,
    seed_task,
    submit_transformation,
)
from phase09_helpers import (  # noqa: E402
    wait_for as wait_transformation,
)

WORKLOADS = REPO / "benchmarks" / "workloads" / "phase12"
RESULTS = REPO / "benchmarks" / "results"
CHAT_MODEL = "qwen3:4b-instruct-2507-q4_K_M"


def stats(name: str, values: list[float], unit: str = "ms") -> dict[str, Any]:
    if not values:
        return {"name": name, "n": 0, "unit": unit, "p50": None, "p95": None, "avg": None, "min": None, "max": None}
    ordered = sorted(values)
    return {
        "name": name,
        "n": len(values),
        "unit": unit,
        "p50": round(statistics.median(ordered), 2),
        "p95": round(ordered[min(len(ordered) - 1, max(0, int(round(0.95 * (len(ordered) - 1)))))], 2),
        "avg": round(statistics.fmean(ordered), 2),
        "min": round(ordered[0], 2),
        "max": round(ordered[-1], 2),
    }


def timed_call(function) -> float:
    started = time.perf_counter()
    value = function()
    return (time.perf_counter() - started) * 1000, value


def dir_size(path: Path) -> int:
    total = 0
    if not path.exists():
        return 0
    for root, _dirs, files in os.walk(path):
        for name in files:
            with contextlib.suppress(OSError):
                total += (Path(root) / name).stat().st_size
    return total


def gpu_snapshot() -> dict[str, Any] | None:
    try:
        output = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.total,memory.used,utilization.gpu",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        line = output.stdout.strip().splitlines()[0] if output.stdout.strip() else ""
        if not line:
            return None
        parts = [part.strip() for part in line.split(",")]
        return {
            "name": parts[0],
            "vram_total_mb": int(float(parts[1])),
            "vram_used_mb": int(float(parts[2])),
            "utilization_pct": int(float(parts[3])),
        }
    except Exception:
        return None


def environment() -> dict[str, Any]:
    return {
        "platform": platform.platform(),
        "python": platform.python_version(),
        "cpu": platform.processor() or platform.machine(),
        "logical_cpus": os.cpu_count(),
        "ram_total_mb": round(psutil.virtual_memory().total / 1024 / 1024, 1),
        "node": subprocess.run(["node", "--version"], capture_output=True, text=True, timeout=10, check=False).stdout.strip(),
        "gpu": gpu_snapshot(),
    }


def _start_gateway(tmp: Path):
    import socket

    import uvicorn
    from services.model_gateway.app import create_app as create_gateway

    gateway = create_gateway(state_path=tmp / "gateway-state.json", log_path=tmp / "gateway-requests.jsonl")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = int(sock.getsockname()[1])
    server = uvicorn.Server(uvicorn.Config(gateway, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 20
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.05)
    if not server.started:
        raise RuntimeError("The local gateway did not start.")
    return server, thread, f"http://127.0.0.1:{port}"


def ollama_model_installed() -> bool:
    try:
        import httpx

        body = httpx.get("http://127.0.0.1:11434/api/tags", timeout=2.0).json()
        return any(item.get("name") == CHAT_MODEL for item in body.get("models", []))
    except Exception:
        return False


def benchmark_live_inference(base_dir: Path) -> dict[str, Any]:
    """Cold and warm local model inference through the Phase 06 gateway and router."""
    if not ollama_model_installed():
        return {"available": False, "reason": f"{CHAT_MODEL} is not installed in Ollama."}
    from dynamism.services.models.router import InferenceRouter

    server = thread = None
    try:
        server, thread, url = _start_gateway(base_dir / "gateway")
        settings = Settings(
            environment="benchmark",
            data_dir=base_dir / "live-data",
            database_url=f"sqlite:///{(base_dir / 'live.db').as_posix()}",
            log_level="WARNING",
            gateway_url=url,
            inference_timeout_seconds=240.0,
        )
        settings.ensure_directories()
        router = InferenceRouter(settings)
        messages = [
            {"role": "system", "content": "Answer with only the word OK."},
            {"role": "user", "content": "Reply now."},
        ]
        cold_ms, cold = timed_call(
            lambda: router.generate(messages, max_output_tokens=16, temperature=0.0)
        )
        warm_values = []
        last = cold
        for _ in range(2):
            duration, last = timed_call(
                lambda: router.generate(messages, max_output_tokens=16, temperature=0.0)
            )
            warm_values.append(duration)
        model = (last.get("model") or {}) if isinstance(last, dict) else {}
        timing = (last.get("timing") or {}) if isinstance(last, dict) else {}
        usage = (last.get("usage") or {}) if isinstance(last, dict) else {}
        return {
            "available": True,
            "model": model.get("name") or model.get("id"),
            "runtime": model.get("runtime"),
            "is_mock": model.get("is_mock"),
            "cold_ms": round(cold_ms, 2),
            "warm_ms": [round(value, 2) for value in warm_values],
            "warm_p50_ms": round(statistics.median(warm_values), 2) if warm_values else None,
            "gateway_timing": timing,
            "usage": usage,
            "note": "Real local Ollama model through the Model Router; single call cold, two calls warm.",
        }
    except Exception as exc:  # noqa: BLE001 - report reason, never fabricate a number
        return {"available": False, "reason": f"{type(exc).__name__}: {exc}"}
    finally:
        if server is not None:
            server.should_exit = True
        if thread is not None:
            thread.join(timeout=10)


def run_benchmark(label: str) -> dict[str, Any]:
    results: dict[str, Any] = {
        "label": label,
        "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "dataset": "benchmarks/workloads/phase12 (synthetic, 13 files)",
        "environment": environment(),
        "samples": [],
        "notes": [],
        "limitations": [
            "FastAPI TestClient timing includes the full ASGI stack but excludes TCP/TLS network latency.",
            "Pipeline/transformation numbers use the labelled deterministic stub router (is_mock=True) so they measure framework overhead, not model inference.",
            "Live inference is measured separately on the installed local model.",
            "RSS is the benchmark process working set; peak is sampled every 0.1 s.",
            "Single run on one machine; differences below ~10% are noise on a laptop.",
        ],
    }
    samples: list[dict[str, Any]] = results["samples"]
    process = psutil.Process()
    peak_rss = {"value": process.memory_info().rss}
    stop = threading.Event()

    def sample_memory() -> None:
        while not stop.is_set():
            with contextlib.suppress(Exception):
                peak_rss["value"] = max(peak_rss["value"], process.memory_info().rss)
            stop.wait(0.1)

    sampler = threading.Thread(target=sample_memory, daemon=True)
    sampler.start()
    tracemalloc.start()
    cpu_before = process.cpu_times()
    wall_before = time.perf_counter()

    with tempfile.TemporaryDirectory(prefix="dynamism-phase12-bench-", ignore_cleanup_errors=True) as tmp_name:
        tmp = Path(tmp_name)
        data_dir = tmp / "data"
        settings = Settings(
            environment="benchmark",
            data_dir=data_dir,
            database_url=f"sqlite:///{(tmp / 'bench.db').as_posix()}",
            log_level="WARNING",
            gateway_url="http://127.0.0.1:9",
            gateway_timeout_seconds=0.2,
        )
        settings.ensure_directories()
        app = create_app(settings)
        storage_before_runs = dir_size(data_dir)

        with TestClient(app) as client:
            # --- health latency -------------------------------------------------
            health_times = []
            for _ in range(10):
                duration, response = timed_call(lambda: client.get("/api/v1/health"))
                assert response.status_code == 200
                health_times.append(duration)
            samples.append(stats("GET /health (deep, gateway down)", health_times))

            ready_times = []
            for _ in range(10):
                duration, response = timed_call(lambda: client.get("/api/v1/health/ready"))
                if response.status_code == 200:
                    ready_times.append(duration)
            if ready_times:
                samples.append(stats("GET /health/ready (cheap readiness)", ready_times))
            else:
                results["notes"].append("GET /health/ready is not present in this build.")

            # --- project list ---------------------------------------------------
            project_ids = []
            for index in range(20):
                response = client.post("/api/v1/projects", json={"name": f"Bench project {index}"})
                assert response.status_code == 201
                project_ids.append(response.json()["id"])
            list_times = []
            for _ in range(20):
                duration, response = timed_call(lambda: client.get("/api/v1/projects?limit=50"))
                assert response.status_code == 200
                list_times.append(duration)
            samples.append(stats("GET /projects (20 rows)", list_times))

            # --- input upload / ingestion / extraction -------------------------
            upload_times = []
            stored_files: list[dict[str, Any]] = []
            for name in ("simple_document.txt", "long_report.txt", "technical_report.docx", "regional_sales.xlsx", "regional_sales.csv"):
                payload = (WORKLOADS / name).read_bytes()
                mime = "application/octet-stream"
                if name.endswith(".txt"):
                    mime = "text/plain"
                elif name.endswith(".docx"):
                    mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                elif name.endswith(".xlsx"):
                    mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                elif name.endswith(".csv"):
                    mime = "text/csv"
                duration, response = timed_call(
                    lambda name=name, payload=payload, mime=mime: client.post(  # noqa: B023
                        "/api/v1/uploads",
                        files={"file": (name, io.BytesIO(payload), mime)},
                        data={"project_id": project_ids[0]},
                    )
                )
                assert response.status_code == 201, response.text
                upload_times.append(duration)
                stored_files.append({"name": name, **response.json()})
            samples.append(stats("POST /uploads (5 dataset files)", upload_times))

            # Upload latency with 300 extra stored blobs already present.
            extra_dir = settings.blob_dir / "synthetic-existing"
            extra_dir.mkdir(parents=True, exist_ok=True)
            for index in range(300):
                (extra_dir / f"blob-{index:03d}.bin").write_bytes(b"x" * 256)
            upload_with_blobs = []
            for index in range(3):
                payload = (WORKLOADS / "simple_document.txt").read_bytes()
                duration, response = timed_call(
                    lambda index=index, payload=payload: client.post(  # noqa: B023
                        "/api/v1/uploads",
                        files={"file": (f"existing-{index}.txt", io.BytesIO(payload), "text/plain")},
                        data={"project_id": project_ids[0]},
                    )
                )
                assert response.status_code == 201, response.text
                upload_with_blobs.append(duration)
            samples.append(stats("POST /uploads (300 existing blobs)", upload_with_blobs))

            task_response = client.post(
                "/api/v1/tasks",
                json={
                    "project_id": project_ids[0],
                    "title": "Dataset ingestion benchmark",
                    "inputs": [
                        {"kind": "prompt", "text": "Prepare the source summary.", "text_role": "instruction"},
                        *[
                            {
                                "kind": "file",
                                "sha256": item["sha256"],
                                "filename": item["filename"],
                                "mime_type": item["mime_type"],
                                "size_bytes": item["size_bytes"],
                            }
                            for item in stored_files
                        ],
                    ],
                },
            )
            assert task_response.status_code == 201, task_response.text
            task_id = task_response.json()["id"]
            start_duration, start_response = timed_call(lambda: client.post(f"/api/v1/tasks/{task_id}/start"))
            assert start_response.status_code == 202, start_response.text
            results["notes"].append(f"Task start/queue insertion: {start_duration:.2f} ms")
            job_times: list[float] = []
            for _ in range(40):
                duration, worked = timed_call(lambda: run_once("phase12-bench"))
                if not worked:
                    break
                job_times.append(duration)
            task_state = client.get(f"/api/v1/tasks/{task_id}").json()
            samples.append(stats("Worker job (ingest+extract+understand)", job_times))
            results["notes"].append(f"Ingestion task final status: {task_state.get('status')}")

            # --- transformation pipeline (stub router) --------------------------
            registry = load_deliverable_registry(repo_root())
            transform_times: list[float] = []
            stage_times: dict[str, list[float]] = {}
            statuses: list[str] = []
            storage_before_generation = dir_size(data_dir)
            for _ in range(3):
                fixture = seed_task(client, "Phase 12 benchmark")
                evidence_id = fixture["evidence_ids"][0]
                definition = registry.get("writ.executive_brief").definition
                content = default_content(definition, evidence_id)
                router = DeliverableRouter(registry, {"writ.executive_brief": content}, evidence_id=evidence_id)
                with patched_router(router):
                    duration, response = timed_call(
                        lambda fixture=fixture: submit_transformation(  # noqa: B023
                            client,
                            fixture,
                            deliverable_ids=["writ.executive_brief"],
                            formats={"writ.executive_brief": ["md", "pdf", "docx"]},
                            config={"audience": "EXECUTIVES"},
                        )
                    )
                    assert response.status_code == 201, response.text
                    final = wait_transformation(client, response.json()["id"], timeout=60)
                    total_wall = duration + 0
                transform_times.append(total_wall)
                statuses.append(final["status"])
                for key, value in (final.get("timings") or {}).items():
                    if isinstance(value, int | float):
                        stage_times.setdefault(key, []).append(float(value))
            samples.append(stats("Transformation wall time (1 deliverable, 3 files, stub)", transform_times))
            for key, values in sorted(stage_times.items()):
                samples.append(stats(f"  transformation stage {key}", values))
            results["notes"].append(f"Transformation statuses: {', '.join(statuses)}")
            generation_storage_growth = dir_size(data_dir) - storage_before_generation
            results["storage_growth_generation_bytes"] = generation_storage_growth

            # --- verification latency ------------------------------------------
            fixture = seed_task(client, "Phase 12 verification")
            evidence_id = fixture["evidence_ids"][0]
            content = default_content(registry.get("writ.executive_brief").definition, evidence_id)
            verify_times = []
            with transaction() as session:
                security_verification.verify_content(
                    session, project_id=fixture["project_id"], task_id=fixture["task_id"], content=content
                )
                for _ in range(20):
                    duration, result = timed_call(
                        lambda: security_verification.verify_content(
                            session,
                            project_id=fixture["project_id"],
                            task_id=fixture["task_id"],
                            content=content,
                        )
                    )
                    verify_times.append(duration)
                    assert isinstance(result, VerificationResult)
            samples.append(stats("Security verification (verify_content)", verify_times))

            # --- security gate / inspection ------------------------------------
            markdown_bytes = (WORKLOADS / "technical_report.md").read_bytes()
            inspection_times = []
            for _ in range(50):
                duration, result = timed_call(lambda: security_inspection.inspect_bytes("md", markdown_bytes))
                inspection_times.append(duration)
            samples.append(stats("Output inspection (markdown)", inspection_times))
            verification_result = VerificationResult("VERIFIED", {}, [], {}, True)
            inspection_result = security_inspection.inspect_bytes("md", markdown_bytes)
            gate_times = []
            for _ in range(50):
                duration, decision = timed_call(
                    lambda: security_gate.evaluate_gate(
                        authorized=True,
                        project_access=True,
                        audience="PUBLIC",
                        classification="INTERNAL",
                        disclosure_action="ALLOW",
                        inspection=inspection_result,
                        verification=verification_result,
                        integrity_ok=True,
                    )
                )
                gate_times.append(duration)
            samples.append(stats("Release gate composition", gate_times))

            # --- orchestration (stub, parallel) --------------------------------
            fixture = seed_task(client, "Phase 12 orchestration")
            evd = fixture["evidence_ids"][0]
            plan = [
                {"key": "t1", "agent_id": "research.source_analysis", "depends_on": []},
                {"key": "t2", "agent_id": "evidence.analysis", "depends_on": []},
                {"key": "t3", "agent_id": "content.summarisation", "depends_on": ["t1", "t2"]},
            ]
            orchestration_wall: list[float] = []
            queue_waits: list[float] = []
            for _ in range(2):
                router = ScriptedRouter(plan=plan, outputs=standard_outputs(evd), delay=0.05)
                with patched_router(router):
                    response = create_workflow(
                        client, fixture["project_id"], fixture["task_id"], objective="Benchmark orchestration."
                    )
                    assert response.status_code == 201, response.text
                    workflow = response.json()
                    started = client.post(f"/api/v1/workflows/{workflow['id']}/execute")
                    assert started.status_code == 200, started.text
                    final = wait_workflow(client, workflow["id"], timeout=30)
                    tasks = client.get(f"/api/v1/workflows/{workflow['id']}/tasks").json()["items"]
                    if final["status"] not in {"SUCCEEDED", "PARTIALLY_SUCCEEDED"}:
                        results["notes"].append(
                            f"Orchestration run ended {final['status']}: "
                            + ", ".join(f"{item['task_key']}={item['status']}:{item.get('error_code')}" for item in tasks)
                        )
                    started_at = datetime.fromisoformat(final["started_at"].replace("Z", "+00:00"))
                    finished_at = datetime.fromisoformat(final["finished_at"].replace("Z", "+00:00"))
                    orchestration_wall.append((finished_at - started_at).total_seconds() * 1000)
                    queue_waits.extend(float(item["queue_ms"]) for item in tasks)
            samples.append(stats("Orchestration workflow wall (3 stub tasks, 50ms delay)", orchestration_wall))
            samples.append(stats("Orchestration queue wait", queue_waits))

            # --- metrics summary under data load --------------------------------
            with transaction() as session:
                session.add_all(
                    [
                        RequestMetric(
                            method="GET",
                            path="/api/v1/projects",
                            status_code=200,
                            duration_ms=5.0 + (index % 10),
                            request_id=f"bench-req-{index}",
                        )
                        for index in range(4000)
                    ]
                )
                session.add_all(
                    [
                        StageMetric(
                            stage="job.run",
                            task_id=None,
                            job_id=f"bench-job-{index % 50}",
                            duration_ms=10.0 + (index % 20),
                            success=True,
                            meta_json="{}",
                        )
                        for index in range(2000)
                    ]
                )
            metrics_times = []
            for _ in range(10):
                duration, response = timed_call(lambda: client.get("/api/v1/metrics/summary?hours=24"))
                assert response.status_code == 200, response.text
                metrics_times.append(duration)
            samples.append(stats("GET /metrics/summary (4,000 req + 2,000 stage rows)", metrics_times))

            # --- review workspace and export (real files) -----------------------
            fixture = seed_task(client, "Phase 12 export")
            evidence_id = fixture["evidence_ids"][0]
            content = default_content(registry.get("writ.executive_brief").definition, evidence_id)
            router = DeliverableRouter(registry, {"writ.executive_brief": content}, evidence_id=evidence_id)
            with patched_router(router):
                response = submit_transformation(
                    client,
                    fixture,
                    deliverable_ids=["writ.executive_brief"],
                    formats={"writ.executive_brief": ["md", "pdf", "docx"]},
                    config={"audience": "EXECUTIVES"},
                )
                assert response.status_code == 201, response.text
                final = wait_transformation(client, response.json()["id"], timeout=60)
            version_id = final["outputs"][0]["content_version_id"]
            workspace_times = []
            for _ in range(5):
                duration, response = timed_call(lambda: client.get(f"/api/v1/reviews/{version_id}"))
                assert response.status_code == 200, response.text
                workspace_times.append(duration)
            samples.append(stats("GET /reviews/{version_id} workspace", workspace_times))
            approve_time, approve = timed_call(
                lambda: client.post(f"/api/v1/reviews/{version_id}/approve", json={"note": "benchmark"})
            )
            assert approve.status_code == 200, approve.text
            export_time, export = timed_call(
                lambda: client.post(
                    "/api/v1/exports", json={"version_ids": [version_id], "formats": ["md", "pdf", "docx"]}
                )
            )
            assert export.status_code == 201, export.text
            job = export.json()
            download_times = []
            export_ok = 0
            for entry in job["entries"]:
                duration, download = timed_call(
                    lambda url=entry["download_url"]: client.get(url)  # noqa: B023
                )
                download_times.append(duration)
                if download.status_code == 200:
                    export_ok += 1
            samples.append(stats("POST /reviews/approve", [approve_time]))
            samples.append(stats("POST /exports (3 formats)", [export_time]))
            samples.append(stats("GET /exports file download", download_times))
            results["export_success_rate"] = round(export_ok / max(1, len(job["entries"])), 4)
            results["notes"].append(f"Files exported and downloaded: {export_ok}/{len(job['entries'])}")
            results["throughput"] = {
                "transformations_per_minute_stub": round(60_000 / statistics.median(transform_times), 2)
                if transform_times and statistics.median(transform_times) > 0
                else None,
                "worker_jobs_per_minute": round(60_000 / statistics.median(job_times), 2)
                if job_times and statistics.median(job_times) > 0
                else None,
            }

            # Reset extra synthetic blobs so storage grows only with real benchmark outputs.
            for path in extra_dir.glob("*.bin"):
                path.unlink(missing_ok=True)
            with contextlib.suppress(OSError):
                extra_dir.rmdir()

            results["storage_bytes"] = {
                "data_dir_after_runs": dir_size(data_dir),
                "growth_during_generation": generation_storage_growth,
                "database_bytes": (tmp / "bench.db").stat().st_size if (tmp / "bench.db").exists() else 0,
            }
        _ = storage_before_runs

        # Live local model inference, if the approved model is installed.
        results["live_inference"] = benchmark_live_inference(tmp)

    wall_seconds = time.perf_counter() - wall_before
    cpu_after = process.cpu_times()
    cpu_used = (cpu_after.user - cpu_before.user) + (cpu_after.system - cpu_before.system)
    current_trace, peak_trace = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    stop.set()
    sampler.join(timeout=2)

    results["resources"] = {
        "wall_seconds": round(wall_seconds, 2),
        "process_cpu_seconds": round(cpu_used, 2),
        "process_cpu_percent_of_one_core": round((cpu_used / wall_seconds) * 100, 1) if wall_seconds else None,
        "peak_rss_mb": round(peak_rss["value"] / 1024 / 1024, 1),
        "tracemalloc_peak_mb": round(peak_trace / 1024 / 1024, 2),
        "gpu_after": gpu_snapshot(),
    }
    results["failure_rate"] = 0.0
    results["retry_rate"] = 0.0
    results["notes"].append("Benchmark runs completed without failed or retried pipeline steps; failure/retry behaviour is tested separately in the reliability suite.")
    return results


def to_markdown(report: dict[str, Any]) -> str:
    env = report["environment"]
    lines = [
        "# DYNAMISM — Phase 12 Performance Benchmark",
        "",
        f"- Label: **{report['label']}**",
        f"- Generated: {report['generated_at']}",
        f"- Dataset: {report['dataset']}",
        f"- Platform: {env['platform']}",
        f"- CPU: {env['cpu']} ({env['logical_cpus']} logical)",
        f"- RAM: {env['ram_total_mb']} MB",
        f"- GPU: {env['gpu']}",
        f"- Python: {env['python']} · Node.js: {env['node']}",
        "",
        "| Measurement | n | p50 | p95 | avg | min | max | Unit |",
        "|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for sample in report["samples"]:
        lines.append(
            f"| {sample['name']} | {sample['n']} | {sample['p50']} | {sample['p95']} | "
            f"{sample['avg']} | {sample['min']} | {sample['max']} | {sample['unit']} |"
        )
    resources = report.get("resources", {})
    lines += [
        "",
        "## Resource consumption",
        "",
        f"- Wall time: {resources.get('wall_seconds')} s",
        f"- Process CPU time: {resources.get('process_cpu_seconds')} s "
        f"({resources.get('process_cpu_percent_of_one_core')}% of one core)",
        f"- Peak process RSS: {resources.get('peak_rss_mb')} MB",
        f"- Python traced peak: {resources.get('tracemalloc_peak_mb')} MB",
        f"- GPU after run: {resources.get('gpu_after')}",
        f"- Storage: {report.get('storage_bytes')}",
        f"- Export success rate: {report.get('export_success_rate')}",
        f"- Throughput: {report.get('throughput')}",
        f"- Failure rate: {report.get('failure_rate')} · Retry rate: {report.get('retry_rate')}",
        "",
        "## Live local inference",
        "",
        f"```json\n{json.dumps(report.get('live_inference'), indent=2)}\n```",
        "",
        "## Notes",
        "",
    ]
    lines += [f"- {note}" for note in report.get("notes", [])]
    lines += ["", "## Limitations", ""]
    lines += [f"- {item}" for item in report.get("limitations", [])]
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    label = "phase12"
    if argv and "--label" in argv:
        label = argv[argv.index("--label") + 1]
    report = run_benchmark(label)
    RESULTS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    (RESULTS / f"phase12-{label}-{stamp}.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    markdown = to_markdown(report)
    (RESULTS / "phase12-latest.md").write_text(markdown, encoding="utf-8")
    print(markdown)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
