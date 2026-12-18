"""Evaluation endpoints: stored benchmark results and live runtime signals."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends

from ...api.deps import policy
from ...paths import repo_root
from ...services.security.policy import Action, PolicyEnforcer

router = APIRouter(tags=["evaluations"], prefix="/evaluations")

TIMESTAMP_RE = re.compile(r"-\d{8}T\d{6}Z$")


def _kind_of(stem: str) -> str:
    return TIMESTAMP_RE.sub("", stem)


def _summarise(kind: str, data: dict[str, Any]) -> dict[str, Any]:
    """Pull only explicitly named measures from a stored result file. Nothing is derived."""
    if kind == "phase12-evaluation":
        return {
            "generated_at": data.get("generated_at"),
            "dataset": data.get("dataset"),
            "router": data.get("router_for_generation"),
            "scenarios_total": data.get("scenarios_total"),
            "scenarios_passed": data.get("scenarios_passed"),
            "scenarios_failed": data.get("scenarios_failed"),
            "dataset_checks_passed": sum(1 for item in data.get("dataset_checks") or [] if isinstance(item, dict) and item.get("passed")),
            "dataset_checks_total": len(data.get("dataset_checks") or []),
        }
    if kind == "agents":
        summary: dict[str, Any] = {"generated_at": None}
        for mode in ("live", "stub"):
            block = data.get(mode)
            if isinstance(block, dict):
                summary[mode] = {
                    "runs": block.get("runs"),
                    "completed": block.get("completed"),
                    "failures": block.get("failures"),
                    "failure_rate": block.get("failure_rate"),
                    "p50_ms": (block.get("total") or {}).get("p50_ms"),
                    "p95_ms": (block.get("total") or {}).get("p95_ms"),
                    "mode": block.get("mode"),
                }
        return summary
    if kind == "understanding":
        return {
            "generated_at": data.get("generated"),
            "runs_per_source": data.get("runs_per_source"),
            "samples": len(data.get("samples") or []) if isinstance(data.get("samples"), list) else data.get("samples"),
            "sources": data.get("sources"),
            "failures": data.get("failures"),
            "retries": data.get("retries"),
            "peak_rss_mb": data.get("peak_rss_mb"),
        }
    if kind == "deliverables":
        single = data.get("single") or {}
        multi = data.get("multi") or {}
        return {
            "generated_at": data.get("generated_at"),
            "router": data.get("router"),
            "single_runs": single.get("runs"),
            "multi_runs": multi.get("runs"),
            "single_statuses": single.get("statuses"),
        }
    if kind == "orchestration":
        return {
            "generated_at": data.get("generated_at"),
            "router": data.get("router"),
            "sequential": {
                "runs": (data.get("sequential") or {}).get("runs"),
                "successes": (data.get("sequential") or {}).get("successes"),
                "failures": (data.get("sequential") or {}).get("failures"),
            },
            "parallel": {
                "runs": (data.get("parallel") or {}).get("runs"),
                "successes": (data.get("parallel") or {}).get("successes"),
                "failures": (data.get("parallel") or {}).get("failures"),
            },
        }
    if kind in {"phase12-baseline", "phase12-optimised"}:
        return {
            "generated_at": data.get("generated_at") or data.get("generated"),
            "keys": sorted(data.keys()),
            "note": data.get("note"),
        }
    return {"keys": sorted(data.keys())[:20]}


def _load_runs(limit: int = 30) -> list[dict[str, Any]]:
    results_dir = repo_root() / "benchmarks" / "results"
    if not results_dir.is_dir():
        return []
    runs: list[dict[str, Any]] = []
    for path in sorted(results_dir.glob("*.json"), key=lambda item: item.stat().st_mtime, reverse=True)[:limit]:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict):
            continue
        kind = _kind_of(path.stem)
        runs.append(
            {
                "file": f"benchmarks/results/{path.name}",
                "kind": kind,
                "modified_at": datetime.fromtimestamp(path.stat().st_mtime, UTC).isoformat().replace("+00:00", "Z"),
                "summary": _summarise(kind, data),
            }
        )
    return runs


@router.get("")
def evaluations(
    limit: int = 30,
    hours: int = 168,
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    enforcer.enforce(Action.METRICS_READ)
    runs = _load_runs(max(1, min(int(limit), 100)))
    return {
        "runs": runs,
        "count": len(runs),
        "note": (
            "Stored benchmark runs are files written by the local benchmark scripts in benchmarks/. "
            "They are read as-is; this endpoint does not start new benchmark runs. "
            "Retrieval quality is measured live on POST /api/v1/rag/evaluate."
        ),
    }
