# DYNAMISM — Phase 02 baseline run

- Generated: 2026-12-13T16:14:15Z
- Mode: in-process (FastAPI TestClient)
- Platform: Windows-11-10.0.26300-SP0
- Python: 3.12.10
- CPU count: 24

| Measurement | n | p50 ms | p95 ms | min ms | max ms |
|---|---:|---:|---:|---:|---:|
| GET /health | 30 | 368.74 | 390.11 | 357.4 | 488.15 |
| POST /projects | 20 | 8.58 | 9.69 | 7.96 | 19.83 |
| GET /projects (20 rows) | 30 | 7.21 | 7.66 | 6.75 | 9.66 |
| POST /tasks (prompt input) | 15 | 13.0 | 21.8 | 12.29 | 36.98 |
| POST /uploads (293 KiB) | 5 | 13.83 | 36.21 | 12.5 | 41.7 |
| POST assistant message (mock provider) | 10 | 11.99 | 16.72 | 11.17 | 20.38 |

## Notes

- Queue insertion (POST /tasks/{id}/start): 16.55 ms
- Worker turn (prepare job, 3 stages + events): 30.96 ms
- SSE replay of a completed task until terminal event: 13.73 ms

## Internal stage metrics

| Stage | n | p50 ms | p95 ms | Error rate |
|---|---:|---:|---:|---:|
| job.run | 1 | 17.87 | 17.87 | 0.0 |
| job.task_prepare.plan | 1 | 0.08 | 0.08 | 0.0 |
| job.task_prepare.storage_check | 1 | 0.56 | 0.56 | 0.0 |
| job.task_prepare.validate_inputs | 1 | 0.71 | 0.71 | 0.0 |

Python traced memory (peak, allocations only): 5.09 MB

## Limitations

- In-process timing excludes real network latency but includes the full ASGI stack.
- tracemalloc measures Python allocations only, not RSS or VRAM.
- The mock assistant provider does no inference; Phase 06 must re-baseline.
