# DYNAMISM — Phase 08 Orchestration Performance

Measured at 2026-12-15T13:57:08Z.

All runs use the real FastAPI routes, SQLite schema, orchestration executor and Phase 07
agent runtime. The Model Router is the labelled deterministic stub with fixed simulated
latency, so these numbers show orchestration behaviour, not real model inference speed.

## Planning (POST /workflows)

| Path | p50 ms | p95 ms | min ms | max ms | n |
|---|---:|---:|---:|---:|---:|
| Model proposal (stub) | 23.4 | 37.2 | 21.0 | 37.2 | 10 |
| Deterministic fallback | 10.9 | 14.2 | 9.7 | 14.2 | 10 |

## Sequential vs parallel execution

Three tasks per workflow (t1 and t2 independent, t3 depends on both). Simulated task delay 150 ms.

| Mode | Runs | Failures | Workflow wall p50 ms | p95 ms | Task duration p50 ms | Queue latency p50 ms | Overlap runs | Max concurrent seen |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| max_parallelism=1 | 5 | 0 | 595.3 | 633.9 | 162.3 | 3.0 | 0 | [1, 1, 1, 1, 1] |
| max_parallelism=2 | 5 | 0 | 434.4 | 468.9 | 182.3 | 3.1 | 5 | [2, 2, 2, 2, 2] |

Measured wall-time ratio (sequential p50 / parallel p50): 1.37.
Overlap runs counts runs where the t1 and t2 router calls actually overlapped in time.

## Aggregation

Direct `aggregate_workflow()` over a completed workflow: p50 0.9 ms, p95 1.6 ms over 20 runs (3 findings, 0 conflicts).

## Cancellation

Cancel latency while tasks wait on a 2 s stub call: p50 52.1 ms, max 76.4 ms over 3 runs; final states: CANCELLED, CANCELLED, CANCELLED.

## Retry

One injected retryable error: final status SUCCEEDED, t1 attempts 2, t1 executions 2, retries 1.
