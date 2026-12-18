"""Local inference benchmark for the Model Router.

Measures what the machine actually does with the approved local models: cold load time,
warm latency, time to first token, throughput and queue delay. Results are printed; nothing
in this project claims a speed advantage without a run of this script.

Run from the repository root:

    PYTHONPATH=apps/api:. .venv/Scripts/python.exe benchmarks/run_router.py
"""

from __future__ import annotations

import json
import statistics
import time
from contextlib import suppress
from pathlib import Path
from typing import Any

from services.model_gateway.app import build_adapters
from services.model_gateway.registry import Registry
from services.model_gateway.router import Router

PROMPTS = [
    "Summarise in one sentence: the audit found three control gaps in access review.",
    "List one risk of storing customer data without retention rules.",
    "Reply with the JSON object {\"risk\": \"high\"} and nothing else.",
    "Explain in one short sentence why evidence provenance matters.",
    "Name one benefit of running inference locally.",
]


def percentile(values: list[float], fraction: float) -> float | None:
    if len(values) < 5:
        return None
    ordered = sorted(values)
    return round(ordered[min(len(ordered) - 1, int(round(fraction * (len(ordered) - 1))))], 1)


def measure(router: Router, model_id: str, *, requests: int) -> dict[str, Any]:
    latencies: list[float] = []
    tokens_per_second: list[float] = []
    failures = 0
    cold_ms = None
    from services.model_gateway.schemas import InferRequest

    for index in range(requests):
        prompt = PROMPTS[index % len(PROMPTS)]
        request = InferRequest(
            request_id=f"inf_bench_{index}",
            capability="chat",
            priority="batch",
            messages=[{"role": "user", "content": prompt}],
            constraints={"max_output_tokens": 64, "temperature": 0.0},
            routing={"model_hint": model_id, "allow_fallback": False},
        )
        started = time.perf_counter()
        try:
            result = router.infer(request)
        except Exception as exc:  # noqa: BLE001 - a failure is a measurement, not a crash
            failures += 1
            print(f"  request {index} failed: {type(exc).__name__}: {exc}")
            continue
        total_ms = (time.perf_counter() - started) * 1000
        if index == 0:
            cold_ms = round(total_ms, 1)
        latencies.append(total_ms)
        completion = (result.get("usage") or {}).get("completion_tokens") or 0
        if completion:
            tokens_per_second.append(completion / max(total_ms / 1000, 0.001))
    return {
        "model_id": model_id,
        "requests": requests,
        "failures": failures,
        "cold_total_ms": cold_ms,
        "p50_ms": round(statistics.median(latencies), 1) if latencies else None,
        "p95_ms": percentile(latencies, 0.95),
        "min_ms": round(min(latencies), 1) if latencies else None,
        "max_ms": round(max(latencies), 1) if latencies else None,
        "tokens_per_second_median": round(statistics.median(tokens_per_second), 1) if tokens_per_second else None,
        "first_token_ms": None,
    }


def measure_stream(router: Router, model_id: str) -> dict[str, Any]:
    from services.model_gateway.schemas import InferRequest

    request = InferRequest(
        request_id="inf_bench_stream",
        capability="chat",
        priority="interactive",
        messages=[{"role": "user", "content": "Count from one to ten in words."}],
        constraints={"max_output_tokens": 48, "temperature": 0.0},
        routing={"model_hint": model_id, "allow_fallback": False},
    )
    started = time.perf_counter()
    first = None
    tokens = 0
    done = None
    for event in router.stream(request):
        if "delta" in event:
            if first is None:
                first = round((time.perf_counter() - started) * 1000, 1)
            tokens += 1
        elif "done" in event:
            done = event["done"]
        elif "error" in event:
            return {"error": event["error"]}
    total = round((time.perf_counter() - started) * 1000, 1)
    return {
        "first_token_ms": first,
        "total_ms": total,
        "chunks": tokens,
        "completion_tokens": (done or {}).get("usage", {}).get("completion_tokens"),
        "chunks_per_second": round(tokens / max(total / 1000, 0.001), 1),
    }


def measure_embedding(router: Router, model_id: str) -> dict[str, Any]:
    from services.model_gateway.schemas import EmbedRequest

    texts = [f"Retention policy clause {index} for the evidence store." for index in range(8)]
    started = time.perf_counter()
    try:
        result = router.embed(
            EmbedRequest(
                request_id="inf_bench_embed",
                capability="embeddings",
                inputs=texts,
                routing={"model_hint": model_id, "allow_fallback": False},
            )
        )
    except Exception as exc:  # noqa: BLE001
        return {"error": f"{type(exc).__name__}: {exc}"}
    total_ms = (time.perf_counter() - started) * 1000
    return {
        "inputs": len(texts),
        "total_ms": round(total_ms, 1),
        "per_input_ms": round(total_ms / len(texts), 1),
        "dimensions": result.get("dimensions"),
    }


def main() -> int:
    repo = Path(__file__).resolve().parents[1]
    registry = Registry(repo / "models" / "registry.yaml", state_path=None)
    adapters = build_adapters(registry)
    router = Router(registry, adapters, log=None, allow_pending_licence=False)
    health = {name: router.runtime_health(name, force=True) for name in adapters}
    print("runtime health:", json.dumps({k: v.get("status") for k, v in health.items()}))
    resources = router.adapters
    del resources

    chat_model = next((entry for entry in registry.models if "chat" in entry.capabilities and entry.enabled), None)
    embed_model = next((entry for entry in registry.models if "embeddings" in entry.capabilities), None)
    if chat_model is None:
        print("No chat model is registered. Nothing to measure.")
        return 1

    target = chat_model.runtime_ref or chat_model.name
    with suppress(Exception):
        adapters[chat_model.runtime].unload(target)

    print(f"\nchat model: {chat_model.id} ({target})")
    chat = measure(router, chat_model.id, requests=9)
    print("chat:", json.dumps(chat))
    stream = measure_stream(router, chat_model.id)
    print("stream:", json.dumps(stream))
    if embed_model is not None:
        print(f"\nembedding model: {embed_model.id}")
        print("embedding:", json.dumps(measure_embedding(router, embed_model.id)))
    summary = router.metrics()
    print("\nscheduler:", json.dumps(summary.get("scheduler")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
