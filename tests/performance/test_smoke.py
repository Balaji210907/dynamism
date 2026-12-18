"""Performance smoke test. Thresholds are generous and PRELIMINARY.

They prove that nothing is unbounded on the hot path. They are not product budgets;
see docs/PERFORMANCE_BASELINE.md and docs/PERFORMANCE_ACCEPTANCE_CRITERIA.md.
"""

from __future__ import annotations

import statistics
import time

import pytest

pytestmark = pytest.mark.performance


def _measure(client, path: str, count: int = 20) -> list[float]:
    samples = []
    for _ in range(count):
        started = time.perf_counter()
        response = client.get(path)
        samples.append((time.perf_counter() - started) * 1000)
        assert response.status_code == 200
    return samples


def test_health_latency_smoke(client) -> None:
    samples = _measure(client, "/api/v1/health", 10)
    p95 = sorted(samples)[int(len(samples) * 0.95) - 1]
    assert p95 < 1500, f"health p95 {p95:.1f} ms exceeds the smoke threshold"
    assert statistics.median(samples) < 1000


def test_project_list_stays_bounded(client) -> None:
    for index in range(25):
        client.post("/api/v1/projects", json={"name": f"Project {index}"})
    samples = _measure(client, "/api/v1/projects", 15)
    p95 = sorted(samples)[int(len(samples) * 0.95) - 1]
    assert p95 < 1500, f"project list p95 {p95:.1f} ms exceeds the smoke threshold"


def test_large_prompt_is_rejected_not_hung(client) -> None:
    project_id = client.post("/api/v1/projects", json={"name": "Large"}).json()["id"]
    started = time.perf_counter()
    response = client.post(
        "/api/v1/tasks",
        json={
            "project_id": project_id,
            "title": "Large prompt",
            "inputs": [{"kind": "prompt", "text": "x" * 200001}],
        },
    )
    elapsed = (time.perf_counter() - started) * 1000
    assert response.status_code == 422
    assert elapsed < 1000


def test_metrics_summary_records_requests(client) -> None:
    client.get("/api/v1/projects")
    summary = client.get("/api/v1/metrics/summary").json()
    assert summary["requests"]["request_count"] >= 1
