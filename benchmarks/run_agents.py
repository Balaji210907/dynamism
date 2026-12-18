"""Measure Phase 07 agent execution with a stub router and the real local model.

The stub phase measures framework overhead only and is labelled as such. The live phase
starts a real local gateway and measures the installed chat model through the API. Run
from the repository root:

    PYTHONPATH=apps/api:. .venv/Scripts/python.exe benchmarks/run_agents.py
"""

from __future__ import annotations

import hashlib
import json
import shutil
import socket
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import tracemalloc
from datetime import UTC, datetime
from pathlib import Path

import uvicorn
from fastapi.testclient import TestClient

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from dynamism.db.models import Claim, EvidenceRecord, IngestionSource  # noqa: E402
from dynamism.db.session import transaction  # noqa: E402
from dynamism.ids import new_id  # noqa: E402

CHAT_MODEL = "qwen3:4b-instruct-2507-q4_K_M"
STUB_RUNS = 20
LIVE_RUNS = 5
GOVERNANCE_RUNS = 3
EVIDENCE_TEXTS = [
    "The North region sold 120 units in March 2026.",
    "The South region sold 80 units in March 2026.",
    "The West region sold 60 units in March 2026.",
    "Total March unit sales were 260 across the three regions.",
]


def _ollama_models() -> list[str]:
    exe = shutil.which("ollama")
    if not exe:
        candidate = Path.home() / "AppData" / "Local" / "Programs" / "Ollama" / "ollama.exe"
        if candidate.is_file():
            exe = str(candidate)
    if not exe:
        return []
    try:
        output = subprocess.run([exe, "list"], capture_output=True, text=True, timeout=20, check=False)
    except (OSError, subprocess.SubprocessError):
        return []
    return [line.split()[0] for line in output.stdout.splitlines()[1:] if line.strip()]


def _percentile(values: list[float], fraction: float) -> float | None:
    if len(values) < 5:
        return None
    ordered = sorted(values)
    return round(ordered[min(len(ordered) - 1, int(round(fraction * (len(ordered) - 1))))], 1)


def _seed(client: TestClient) -> dict[str, object]:
    project = client.post("/api/v1/projects", json={"name": "Agent benchmark"}).json()
    task = client.post(
        "/api/v1/tasks",
        json={
            "project_id": project["id"],
            "title": "Agent benchmark task",
            "inputs": [{"kind": "prompt", "text": "Benchmark fixture.", "text_role": "source"}],
        },
    ).json()
    evidence_ids: list[str] = []
    with transaction() as session:
        source = (
            session.query(IngestionSource)
            .filter(IngestionSource.task_id == task["id"], IngestionSource.deleted_at.is_(None))
            .first()
        )
        assert source is not None
        for text in EVIDENCE_TEXTS:
            evidence = EvidenceRecord(
                id=new_id("evd"),
                project_id=project["id"],
                task_id=task["id"],
                source_id=source.id,
                source_version=source.schema_version or 1,
                source_content_hash=source.content_hash,
                modality="document",
                evidence_kind="QUOTE",
                text=text,
                text_hash=hashlib.sha256(text.encode("utf-8")).hexdigest(),
                location_type="span",
                section_path="benchmark",
                extractor_id="benchmark@1.0",
                adapter_version="1.0",
                extraction_confidence=1.0,
                confidence_basis="not_applicable",
                evidence_class="extracted",
                classification="INTERNAL",
                classification_source="source",
                lifecycle_status="active",
                version=1,
            )
            session.add(evidence)
            evidence_ids.append(evidence.id)
        claim = Claim(
            id=new_id("clm"),
            project_id=project["id"],
            task_id=task["id"],
            text=EVIDENCE_TEXTS[0],
            normalised_text=EVIDENCE_TEXTS[0].lower(),
            claim_kind="FACT",
            origin="source_derived",
            verification_status="supported",
            human_review_status="not_reviewed",
            verification_basis="deterministic_span_match",
            classification="INTERNAL",
            classification_source="evidence",
            source_id=source.id,
            version=1,
        )
        session.add(claim)
    return {"project_id": project["id"], "task_id": task["id"], "evidence_ids": evidence_ids}


def _summary(rows: list[dict[str, object]], *, mode: str, memory_mb: float | None = None) -> dict[str, object]:
    ok = [row for row in rows if row["status"] in {"SUCCEEDED", "PARTIAL"}]
    latencies = [float(row["duration_ms"]) for row in rows]

    def metric(key: str) -> dict[str, float | None]:
        values = [float(row[key]) for row in ok]  # type: ignore[arg-type]
        return {
            "p50_ms": round(statistics.median(values), 1) if values else None,
            "p95_ms": _percentile(values, 0.95),
            "min_ms": round(min(values), 1) if values else None,
            "max_ms": round(max(values), 1) if values else None,
        }

    return {
        "mode": mode,
        "runs": len(rows),
        "completed": len(ok),
        "failures": len(rows) - len(ok),
        "failure_rate": round((len(rows) - len(ok)) / len(rows), 4) if rows else 0.0,
        "total": {
            "p50_ms": round(statistics.median(latencies), 1) if latencies else None,
            "p95_ms": _percentile(latencies, 0.95),
            "min_ms": round(min(latencies), 1) if latencies else None,
            "max_ms": round(max(latencies), 1) if latencies else None,
        },
        "context": metric("context_ms"),
        "tools": metric("tool_ms"),
        "skill": metric("skill_ms"),
        "model_router": metric("model_ms"),
        "model_timing": metric("gateway_ms"),
        "prompt_chars": {
            "p50": round(statistics.median([float(row["prompt_chars"]) for row in ok]), 0) if ok else None
        },
        "validation_ms": metric("startup_ms"),
        "queue_delay_ms": 0.0,
        "retries": sum(int(row["retries"]) for row in rows),  # type: ignore[arg-type]
        "python_trace_peak_mb": round(memory_mb, 2) if memory_mb is not None else None,
        "rows": rows,
    }


def _row(body: dict[str, object]) -> dict[str, object]:
    model_calls = body.get("model_calls") or []
    first = model_calls[0] if model_calls else {}
    created = body.get("created_at")
    started = body.get("started_at")
    startup_ms = 0.0
    if created and started:
        try:
            created_dt = datetime.fromisoformat(str(created).replace("Z", "+00:00"))
            started_dt = datetime.fromisoformat(str(started).replace("Z", "+00:00"))
            if created_dt.tzinfo is None:
                created_dt = created_dt.replace(tzinfo=UTC)
            if started_dt.tzinfo is None:
                started_dt = started_dt.replace(tzinfo=UTC)
            startup_ms = max(0.0, (started_dt - created_dt).total_seconds() * 1000)
        except ValueError:
            startup_ms = 0.0
    return {
        "execution_id": body.get("execution_id"),
        "status": body.get("status"),
        "error_code": body.get("error_code"),
        "is_mock": body.get("is_mock"),
        "duration_ms": round(float(body.get("duration_ms") or 0.0), 1),
        "context_ms": round(float(body.get("context_ms") or 0.0), 1),
        "tool_ms": round(float(body.get("tool_ms") or 0.0), 1),
        "skill_ms": round(float(body.get("skill_ms") or 0.0), 1),
        "model_ms": round(float(body.get("model_ms") or 0.0), 1),
        "gateway_ms": round(float(first.get("timing_ms") or first.get("duration_ms") or 0.0), 1),
        "prompt_chars": int(first.get("prompt_chars") or 0),
        "retries": max(0, len(model_calls) - 1),
        "startup_ms": round(startup_ms, 1),
        "model_id": first.get("model_id"),
        "runtime": first.get("runtime"),
    }


def benchmark_stub() -> dict[str, object]:
    from tests.phase07_helpers import StubRouter, research_output

    from dynamism.config import Settings
    from dynamism.main import create_app

    with tempfile.TemporaryDirectory(prefix="dynamism-agent-bench-stub-", ignore_cleanup_errors=True) as tmp:
        settings = Settings(
            environment="test",
            data_dir=Path(tmp) / "data",
            database_url=f"sqlite:///{(Path(tmp) / 'stub.db').as_posix()}",
            log_level="WARNING",
            gateway_url="http://127.0.0.1:9",
        )
        settings.ensure_directories()
        app = create_app(settings)
        with TestClient(app) as client:
            seeded = _seed(client)
            project_id, task_id = str(seeded["project_id"]), str(seeded["task_id"])
            evidence_id = str(seeded["evidence_ids"][0])  # type: ignore[index]
            rows: list[dict[str, object]] = []
            from dynamism.api.v1 import agents as agents_api

            original = agents_api._network
            tracemalloc.start()
            try:
                for index in range(STUB_RUNS):
                    stub = StubRouter([research_output(evidence_id)])
                    agents_api._network = lambda router=stub: router
                    response = client.post(
                        "/api/v1/agents/research.source_analysis/executions",
                        headers={"Idempotency-Key": f"stub-bench-{index}"},
                        json={
                            "project_id": project_id,
                            "task_id": task_id,
                            "instruction": "Analyse the permitted evidence.",
                        },
                    )
                    assert response.status_code == 200, response.text
                    rows.append(_row(response.json()))
            finally:
                agents_api._network = original
                _, peak = tracemalloc.get_traced_memory()
                tracemalloc.stop()
    return _summary(rows, mode="framework_stub_router", memory_mb=peak / (1024 * 1024))


def _start_gateway(tmp: Path) -> tuple[uvicorn.Server, threading.Thread, str]:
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


def benchmark_live() -> dict[str, object]:
    from dynamism.config import Settings
    from dynamism.main import create_app

    if CHAT_MODEL not in _ollama_models():
        return {"mode": "live_local_model", "skipped": True, "reason": f"{CHAT_MODEL} is not installed"}

    with tempfile.TemporaryDirectory(prefix="dynamism-agent-bench-live-", ignore_cleanup_errors=True) as tmp_name:
        tmp = Path(tmp_name)
        server, thread, url = _start_gateway(tmp)
        rows: list[dict[str, object]] = []
        try:
            settings = Settings(
                environment="test",
                data_dir=tmp / "data",
                database_url=f"sqlite:///{(tmp / 'live.db').as_posix()}",
                log_level="WARNING",
                gateway_url=url,
                assistant_provider="router",
                inference_timeout_seconds=240.0,
            )
            settings.ensure_directories()
            app = create_app(settings)
            with TestClient(app) as client:
                seeded = _seed(client)
                project_id, task_id = str(seeded["project_id"]), str(seeded["task_id"])
                research_instruction = (
                    "Analyse the permitted evidence. Report only what the evidence states. "
                    "Use kind direct_observation for facts and cite a valid evidence id from the "
                    "provided list for every finding."
                )
                governance_instruction = (
                    "Review the evidence and existing claims. Report findings only, never approval. "
                    "Every finding must have code, severity, target, detail and evidence_ids."
                )
                plan = [
                    ("research.source_analysis", research_instruction),
                ] * LIVE_RUNS + [
                    ("governance.evidence_review", governance_instruction),
                ] * GOVERNANCE_RUNS
                for index, (agent_id, instruction) in enumerate(plan):
                    response = client.post(
                        f"/api/v1/agents/{agent_id}/executions",
                        headers={"Idempotency-Key": f"live-bench-{index}"},
                        json={
                            "project_id": project_id,
                            "task_id": task_id,
                            "instruction": instruction,
                        },
                    )
                    if response.status_code != 200:
                        rows.append(
                            {
                                "execution_id": None,
                                "status": f"HTTP_{response.status_code}",
                                "error_code": "REQUEST_FAILED",
                                "is_mock": None,
                                "duration_ms": 0.0,
                                "context_ms": 0.0,
                                "tool_ms": 0.0,
                                "skill_ms": 0.0,
                                "model_ms": 0.0,
                                "gateway_ms": 0.0,
                                "prompt_chars": 0,
                                "retries": 0,
                                "startup_ms": 0.0,
                                "model_id": None,
                                "runtime": None,
                            }
                        )
                        continue
                    row = _row(response.json())
                    row["agent_id"] = agent_id
                    rows.append(row)
        finally:
            server.should_exit = True
            thread.join(timeout=10)
    return _summary(rows, mode="live_local_model")


def _markdown(report: dict[str, object]) -> str:
    lines = [
        "# DYNAMISM — Phase 07 agent benchmark",
        "",
        f"- Generated: {datetime.now(UTC).replace(microsecond=0).isoformat().replace('+00:00', 'Z')}",
        f"- Platform: {sys.platform}",
        f"- Model: {CHAT_MODEL} (local Ollama through the Phase 06 gateway)",
        "- The stub phase measures framework overhead only and is not AI inference.",
        "",
    ]
    for key in ("stub", "live"):
        block = report.get(key)
        if not isinstance(block, dict):
            continue
        if block.get("skipped"):
            lines.extend([f"## {key}", "", f"Skipped: {block.get('reason')}", ""])
            continue
        lines.extend(
            [
                f"## {key} — {block['mode']}",
                "",
                f"- Runs: {block['runs']} · completed: {block['completed']} · failures: {block['failures']} "
                f"({block['failure_rate'] * 100:.1f}%)",
                f"- Retries: {block['retries']}",
                f"- Python traced peak: {block['python_trace_peak_mb']} MB"
                if block.get("python_trace_peak_mb") is not None
                else "- Python traced peak: not measured",
                "",
                "| Measure | p50 ms | p95 ms | min ms | max ms |",
                "|---|---:|---:|---:|---:|",
            ]
        )
        for label, metric_key in (
            ("Total execution", "total"),
            ("Context assembly", "context"),
            ("Tools", "tools"),
            ("Skill handlers", "skill"),
            ("Model Router wait", "model_router"),
            ("Gateway inference", "model_timing"),
            ("Validation / startup", "validation_ms"),
        ):
            metric = block[metric_key]
            lines.append(
                f"| {label} | {metric['p50_ms']} | {metric['p95_ms']} | {metric['min_ms']} | {metric['max_ms']} |"
            )
        lines.extend(
            [
                "",
                f"- Queue delay: {block['queue_delay_ms']} ms (individual agents run synchronously; no agent queue).",
                f"- Prompt chars (median): {block['prompt_chars']['p50']}",
                "",
            ]
        )
    return "\n".join(lines) + "\n"


def main() -> int:
    report = {"stub": benchmark_stub(), "live": benchmark_live()}
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    results = REPO / "benchmarks" / "results"
    results.mkdir(parents=True, exist_ok=True)
    (results / f"agents-{stamp}.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    markdown = _markdown(report)
    (results / "agents-latest.md").write_text(markdown, encoding="utf-8")
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "rows"} for k, v in report.items() if isinstance(v, dict)}, indent=2))
    print()
    print(markdown)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
