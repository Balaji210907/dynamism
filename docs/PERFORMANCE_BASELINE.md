# DYNAMISM — Performance Baseline (Phase 02)

| Field | Value |
|---|---|
| Document | PERFORMANCE_BASELINE.md |
| Measured | 2026-12-13, one run |
| Harness | `benchmarks/run_baseline.py` |
| Raw output | `benchmarks/results/latest.md` and a timestamped JSON file |
| Status | Baseline recorded. Product budgets remain **BLOCKED** (no hardware class agreed, no model). |

---

## 1. Method

- In-process ASGI measurement with FastAPI `TestClient`: the full middleware stack, router,
  policy and SQLite work are included; real network latency is not.
- One temporary data directory and one fresh database per run.
- Warm-up is not separated; the first request of each loop is included.
- Percentiles use linear interpolation. `n` is always reported.
- No competitor comparison is made. No speed claim is implied.

## 2. Machine

| Item | Value |
|---|---|
| CPU | Intel Core i7-14650HX, 16C/24T |
| RAM | 23.7 GiB |
| GPU | RTX 5060 Laptop, 8 GB (unused: no runtime) |
| Disk free | ≈ 709 GiB |
| OS | Windows 11 build 26300 |
| Python | 3.12.10 |
| Node.js | 24.20.0 |

## 3. Results

| Measurement | n | p50 ms | p95 ms | min ms | max ms |
|---|---:|---:|---:|---:|---:|
| `GET /health` | 30 | 368.74 | 390.11 | 357.40 | 488.15 |
| `POST /projects` | 20 | 8.58 | 9.69 | 7.96 | 19.83 |
| `GET /projects` (20 rows) | 30 | 7.21 | 7.66 | 6.75 | 9.66 |
| `POST /tasks` (prompt input) | 15 | 13.00 | 21.80 | 12.29 | 36.98 |
| `POST /uploads` (293 KiB) | 5 | 13.83 | 36.21 | 12.50 | 41.70 |
| `POST assistant message` (mock) | 10 | 11.99 | 16.72 | 11.17 | 20.38 |
| Queue insertion (`POST /tasks/{id}/start`) | 1 | 16.55 | — | — | — |
| Worker turn (prepare, 3 stages + events) | 1 | 30.96 | — | — | — |
| SSE replay to terminal event | 1 | 13.73 | — | — | — |

Internal stage metrics written by the worker:

| Stage | n | p50 ms | p95 ms | Error rate |
|---|---:|---:|---:|---:|
| `job.run` | 1 | 17.87 | 17.87 | 0.0 |
| `job.task_prepare.validate_inputs` | 1 | 0.71 | 0.71 | 0.0 |
| `job.task_prepare.storage_check` | 1 | 0.56 | 0.56 | 0.0 |
| `job.task_prepare.plan` | 1 | 0.08 | 0.08 | 0.0 |

Python traced memory (allocations only): peak 5.09 MB.

## 4. What the numbers mean

1. **`GET /health` is slow by design, not by accident.** It probes the model gateway with a
   5-second timeout; with the gateway down, the Windows connect attempt dominates the
   number. This endpoint is polled every 30 s by the UI, not by the task path.
   Phase 06 should split readiness (cheap) from deep health (probed on demand).
2. **Writes are fast.** Project and task creation stay under 15 ms at p50, including audit
   and event insert.
3. **Uploads are linear in bytes.** 293 KiB took 13.8 ms p50 with hashing while streaming.
4. **The worker turn is dominated by fixed overhead** (transaction + events), not by stage
   logic. Stages themselves are sub-millisecond.
5. **The assistant number is transport and storage only.** It is not inference and must not
   be compared with an LLM response time.

## 5. Limitations

- Single run, one machine, no repetition across sessions. Treat differences under ~20 % as
  noise.
- In-process measurement excludes TCP and TLS.
- `tracemalloc` is not RSS. VRAM is not measured.
- No concurrency, no sustained load, no 200 MB file, no long-task cancellation latency.
- The mock assistant does no inference.

## 6. Thresholds

**No product threshold is approved for Phase 02.** The performance acceptance criteria in
`PERFORMANCE_ACCEPTANCE_CRITERIA.md` remain provisional until:

1. a target hardware class is agreed (Q-061, Q-164);
2. a real model exists and is benchmarked (Phase 06);
3. the token and stage profile of the full pipeline is known (Phases 03–05).

The smoke test in `tests/performance/` uses deliberately loose guards (health p95 < 1500 ms,
list p95 < 1500 ms) to catch unbounded behaviour. These are not budgets.

## 7. How to reproduce

```powershell
$env:PYTHONPATH = "apps/api"
.\.venv\Scripts\python.exe benchmarks\run_baseline.py
# or against a running API:
.\.venv\Scripts\python.exe benchmarks\run_baseline.py --base-url http://127.0.0.1:8000/api/v1
```

Results are written to `benchmarks/results/`. Nothing is published automatically and no
number here is extrapolated to a competitor.
