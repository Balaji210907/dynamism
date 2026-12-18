"""Inference observability without content.

Every request writes one JSONL row and one in-memory entry. The row contains hashes and
lengths, never prompt or output text, so a support log can be shared without leaking a
document. Percentiles come from the last 500 requests; a percentile is only reported when
at least 5 samples exist, so a single call cannot look like a p95.
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any

MAX_ENTRIES = 500
MIN_PERCENTILE_SAMPLES = 5


def short_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def percentile(values: list[float], fraction: float) -> float | None:
    if len(values) < MIN_PERCENTILE_SAMPLES:
        return None
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round(fraction * (len(ordered) - 1)))))
    return round(ordered[index], 2)


class RequestLog:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path
        self._entries: deque[dict[str, Any]] = deque(maxlen=MAX_ENTRIES)
        self._lock = threading.Lock()

    def record(
        self,
        *,
        request_id: str,
        capability: str,
        model_id: str | None,
        runtime: str | None,
        model_digest: str | None,
        status: str,
        error_code: str | None,
        prompt_text: str,
        output_text: str,
        prompt_tokens: int | None,
        completion_tokens: int | None,
        queue_ms: float | None,
        load_ms: float | None,
        first_token_ms: float | None,
        total_ms: float,
        fallback_used: bool,
        is_mock: bool,
        priority: str,
        project_id: str | None = None,
        task_id: str | None = None,
    ) -> dict[str, Any]:
        entry = {
            "request_id": request_id,
            "created_at": time.time(),
            "capability": capability,
            "model_id": model_id,
            "runtime": runtime,
            "model_digest": model_digest,
            "status": status,
            "error_code": error_code,
            "prompt_sha256": short_hash(prompt_text),
            "prompt_chars": len(prompt_text),
            "output_sha256": short_hash(output_text) if output_text else None,
            "output_chars": len(output_text),
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "queue_ms": None if queue_ms is None else round(queue_ms, 2),
            "load_ms": None if load_ms is None else round(load_ms, 2),
            "first_token_ms": None if first_token_ms is None else round(first_token_ms, 2),
            "total_ms": round(total_ms, 2),
            "fallback_used": fallback_used,
            "is_mock": is_mock,
            "priority": priority,
            "project_id": project_id,
            "task_id": task_id,
        }
        with self._lock:
            self._entries.append(entry)
            if self.path is not None:
                try:
                    self.path.parent.mkdir(parents=True, exist_ok=True)
                    with self.path.open("a", encoding="utf-8") as handle:
                        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
                except OSError:
                    pass
        return entry

    def recent(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._entries)[-limit:][::-1]

    def summary(self) -> dict[str, Any]:
        with self._lock:
            entries = list(self._entries)
        by_model: dict[str, dict[str, Any]] = {}
        for entry in entries:
            key = entry.get("model_id") or "none"
            bucket = by_model.setdefault(
                key,
                {"requests": 0, "failures": 0, "total_ms": [], "latency_ms": [], "completion_tokens": 0},
            )
            bucket["requests"] += 1
            if entry["status"] != "ok":
                bucket["failures"] += 1
            bucket["latency_ms"].append(float(entry["total_ms"]))
            bucket["completion_tokens"] += int(entry.get("completion_tokens") or 0)
        models = []
        for key, bucket in by_model.items():
            latencies: list[float] = bucket["latency_ms"]
            models.append(
                {
                    "model_id": key,
                    "requests": bucket["requests"],
                    "failures": bucket["failures"],
                    "success_rate": round(1 - bucket["failures"] / bucket["requests"], 3),
                    "p50_ms": percentile(latencies, 0.5),
                    "p95_ms": percentile(latencies, 0.95),
                    "completion_tokens": bucket["completion_tokens"],
                }
            )
        return {
            "sample_size": len(entries),
            "models": sorted(models, key=lambda item: item["model_id"]),
            "note": f"Percentiles need at least {MIN_PERCENTILE_SAMPLES} samples.",
        }

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()
