"""Measure Phase 09 deliverable transformations with the real API, orchestrator and renderers.

The Model Router is the labelled deterministic stub (is_mock=True). These numbers
measure the transformation pipeline (validation, planning, workflow, content checks,
rendering, artefact validation, persistence) and not real local model inference time.
Run from the repository root:

    PYTHONPATH=apps/api:.;tests .venv/Scripts/python.exe benchmarks/run_deliverables.py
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
from dynamism.main import create_app  # noqa: E402
from dynamism.paths import repo_root  # noqa: E402
from dynamism.services.deliverables.registry import load_deliverable_registry  # noqa: E402
from phase08_helpers import patched_router  # noqa: E402
from phase09_helpers import (  # noqa: E402
    DeliverableRouter,
    default_content,
    seed_task,
    submit_transformation,
    wait_for,
)

SINGLE_RUNS = 5
MULTI_RUNS = 3
FORMATS = {
    "writ.executive_brief": ["md", "pdf", "docx"],
    "writ.technical_report": ["pdf", "docx"],
    "pres.management_review": ["pptx", "pdf"],
    "dat.risk_matrix": ["xlsx", "png"],
}
TIMING_KEYS = [
    "source_resolution_ms",
    "planning_ms",
    "workflow_generation_ms",
    "content_validation_ms",
    "rendering_ms",
    "artifact_validation_ms",
    "persistence_ms",
    "total_ms",
]


def _metric(values: list[float]) -> dict[str, float | None]:
    return {
        "p50_ms": round(statistics.median(values), 1) if values else None,
        "min_ms": round(min(values), 1) if values else None,
        "max_ms": round(max(values), 1) if values else None,
        "n": len(values),
    }


def _definition(registry, definition_id: str):
    return registry.get(definition_id).definition


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="dynamism-deliverables-bench-", ignore_cleanup_errors=True) as tmp:
        settings = Settings(
            environment="test",
            data_dir=Path(tmp) / "data",
            database_url=f"sqlite:///{(Path(tmp) / 'deliverables.db').as_posix()}",
            log_level="WARNING",
            gateway_url="http://127.0.0.1:9",
        )
        settings.ensure_directories()
        app = create_app(settings)
        registry = load_deliverable_registry(repo_root())
        with TestClient(app) as client:
            single_wall: list[float] = []
            single_timings: dict[str, list[float]] = {key: [] for key in TIMING_KEYS}
            single_statuses: list[str] = []
            multi_wall: list[float] = []
            multi_timings: dict[str, list[float]] = {key: [] for key in TIMING_KEYS}
            multi_statuses: list[str] = []
            for _ in range(SINGLE_RUNS):
                fixture = seed_task(client, "Deliverables benchmark single")
                evidence_id = fixture["evidence_ids"][0]
                content = default_content(_definition(registry, "writ.executive_brief"), evidence_id)
                router = DeliverableRouter(
                    registry,
                    {"writ.executive_brief": content},
                    evidence_id=evidence_id,
                )
                with patched_router(router):
                    started = time.perf_counter()
                    response = submit_transformation(
                        client,
                        fixture,
                        deliverable_ids=["writ.executive_brief"],
                        formats={"writ.executive_brief": FORMATS["writ.executive_brief"]},
                    )
                    assert response.status_code == 201, response.text
                    final = wait_for(client, response.json()["id"], timeout=60)
                    single_wall.append((time.perf_counter() - started) * 1000)
                single_statuses.append(final["status"])
                for key in TIMING_KEYS:
                    value = final.get("timings", {}).get(key)
                    if isinstance(value, (int, float)):
                        single_timings[key].append(float(value))
            for _ in range(MULTI_RUNS):
                fixture = seed_task(client, "Deliverables benchmark multi")
                evidence_id = fixture["evidence_ids"][0]
                contents = {
                    definition_id: default_content(_definition(registry, definition_id), evidence_id)
                    for definition_id in FORMATS
                }
                router = DeliverableRouter(registry, contents, evidence_id=evidence_id)
                with patched_router(router):
                    started = time.perf_counter()
                    response = submit_transformation(
                        client,
                        fixture,
                        request_text="Create four deliverables from this source.",
                        deliverable_ids=list(FORMATS),
                        formats=FORMATS,
                    )
                    assert response.status_code == 201, response.text
                    created = response.json()
                    assert created["status"] == "AWAITING_APPROVAL", created["status"]
                    approved = client.post(f"/api/v1/transformations/{created['id']}/approve")
                    assert approved.status_code == 200, approved.text
                    final = wait_for(client, created["id"], timeout=90)
                    multi_wall.append((time.perf_counter() - started) * 1000)
                multi_statuses.append(final["status"])
                for key in TIMING_KEYS:
                    value = final.get("timings", {}).get(key)
                    if isinstance(value, (int, float)):
                        multi_timings[key].append(float(value))
    report = {
        "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "router": "labelled deterministic stub (is_mock=True); no real model latency",
        "single": {
            "runs": SINGLE_RUNS,
            "deliverables": ["writ.executive_brief"],
            "formats": FORMATS["writ.executive_brief"],
            "statuses": single_statuses,
            "wall_ms": _metric(single_wall),
            "timings": {key: _metric(values) for key, values in single_timings.items()},
        },
        "multi": {
            "runs": MULTI_RUNS,
            "deliverables": list(FORMATS),
            "formats": FORMATS,
            "approval_required": True,
            "statuses": multi_statuses,
            "wall_ms": _metric(multi_wall),
            "timings": {key: _metric(values) for key, values in multi_timings.items()},
        },
    }
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    results = REPO / "benchmarks" / "results"
    results.mkdir(parents=True, exist_ok=True)
    (results / f"deliverables-{stamp}.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    single = report["single"]
    multi = report["multi"]
    lines = [
        "# DYNAMISM — Phase 09 Deliverable Transformation Performance",
        "",
        f"Measured at {report['generated_at']}.",
        "",
        "All runs use the real FastAPI routes, SQLite schema, Phase 08 orchestrator, Phase 07",
        "agent runtime and Phase 09 renderers. The Model Router is a labelled deterministic stub",
        "with no simulated latency, so these numbers show pipeline overhead, not model inference.",
        "",
        "## Single deliverable (executive brief: md, pdf, docx)",
        "",
        f"Runs: {single['runs']}; statuses: {', '.join(single['statuses'])}.",
        "",
        "| Stage | p50 ms | min ms | max ms |",
        "|---|---:|---:|---:|",
    ]
    for key in ["source_resolution_ms", "planning_ms", "workflow_generation_ms", "content_validation_ms", "rendering_ms", "artifact_validation_ms", "persistence_ms", "total_ms"]:
        metric = single["timings"][key]
        lines.append(f"| {key} | {metric['p50_ms']} | {metric['min_ms']} | {metric['max_ms']} |")
    lines += [
        f"| end-to-end wall (includes poll interval) | {single['wall_ms']['p50_ms']} | {single['wall_ms']['min_ms']} | {single['wall_ms']['max_ms']} |",
        "",
        "## Four deliverables (approval required: brief, technical report, management review, risk matrix; 9 files)",
        "",
        f"Runs: {multi['runs']}; statuses: {', '.join(multi['statuses'])}.",
        "",
        "| Stage | p50 ms | min ms | max ms |",
        "|---|---:|---:|---:|",
    ]
    for key in ["source_resolution_ms", "planning_ms", "workflow_generation_ms", "content_validation_ms", "rendering_ms", "artifact_validation_ms", "persistence_ms", "total_ms"]:
        metric = multi["timings"][key]
        lines.append(f"| {key} | {metric['p50_ms']} | {metric['min_ms']} | {metric['max_ms']} |")
    lines += [
        f"| end-to-end wall (includes approval call and poll interval) | {multi['wall_ms']['p50_ms']} | {multi['wall_ms']['min_ms']} | {multi['wall_ms']['max_ms']} |",
        "",
        "The end-to-end wall time includes polling every 50 ms, so it is an upper bound.",
        "",
    ]
    markdown = "\n".join(lines)
    (results / "deliverables-latest.md").write_text(markdown, encoding="utf-8")
    print(markdown)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
