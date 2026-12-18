# DYNAMISM — Phase 12 Performance Benchmark

- Label: **optimised**
- Generated: 2026-12-16T12:10:05Z
- Dataset: benchmarks/workloads/phase12 (synthetic, 13 files)
- Platform: Windows-11-10.0.26300-SP0
- CPU: Intel64 Family 6 Model 183 Stepping 1, GenuineIntel (24 logical)
- RAM: 24280.2 MB
- GPU: {'name': 'NVIDIA GeForce RTX 5060 Laptop GPU', 'vram_total_mb': 8151, 'vram_used_mb': 6585, 'utilization_pct': 0}
- Python: 3.12.10 · Node.js: v24.20.0

| Measurement | n | p50 | p95 | avg | min | max | Unit |
|---|---:|---:|---:|---:|---:|---:|---|
| GET /health (deep, gateway down) | 10 | 404.01 | 645.49 | 428.08 | 392.97 | 645.49 | ms |
| GET /health/ready (cheap readiness) | 10 | 9.24 | 11.37 | 9.19 | 7.29 | 11.37 | ms |
| GET /projects (20 rows) | 20 | 8.59 | 10.19 | 8.79 | 7.79 | 10.33 | ms |
| POST /uploads (5 dataset files) | 5 | 22.06 | 76.3 | 38.94 | 20.47 | 76.3 | ms |
| POST /uploads (300 existing blobs) | 3 | 17.31 | 18.54 | 17.69 | 17.23 | 18.54 | ms |
| Worker job (ingest+extract+understand) | 6 | 71.05 | 568.91 | 165.09 | 39.97 | 568.91 | ms |
| Transformation wall time (1 deliverable, 3 files, stub) | 3 | 93.66 | 200.82 | 123.89 | 77.19 | 200.82 | ms |
|   transformation stage artifact_validation_ms | 3 | 21.14 | 412.55 | 150.52 | 17.87 | 412.55 | ms |
|   transformation stage content_validation_ms | 3 | 0.65 | 1.32 | 0.79 | 0.41 | 1.32 | ms |
|   transformation stage persistence_ms | 3 | 120.32 | 212.06 | 143.39 | 97.79 | 212.06 | ms |
|   transformation stage planning_ms | 3 | 21.87 | 41.21 | 26.93 | 17.7 | 41.21 | ms |
|   transformation stage rendering_ms | 3 | 48.48 | 56.9 | 50.57 | 46.34 | 56.9 | ms |
|   transformation stage source_resolution_ms | 3 | 2.13 | 7.57 | 3.9 | 2.0 | 7.57 | ms |
|   transformation stage total_ms | 3 | 385.5 | 926.66 | 552.78 | 346.18 | 926.66 | ms |
|   transformation stage workflow_generation_ms | 3 | 118.4 | 149.16 | 125.41 | 108.68 | 149.16 | ms |
| Security verification (verify_content) | 20 | 5.42 | 6.24 | 5.48 | 4.03 | 9.04 | ms |
| Output inspection (markdown) | 50 | 0.13 | 0.14 | 0.13 | 0.13 | 0.17 | ms |
| Release gate composition | 50 | 0.07 | 0.1 | 0.06 | 0.05 | 0.14 | ms |
| Orchestration workflow wall (3 stub tasks, 50ms delay) | 2 | 321.1 | 330.12 | 321.1 | 312.08 | 330.12 | ms |
| Orchestration queue wait | 6 | 10.34 | 30.27 | 12.71 | 5.51 | 30.27 | ms |
| GET /metrics/summary (4,000 req + 2,000 stage rows) | 10 | 51.47 | 56.76 | 51.44 | 46.5 | 56.76 | ms |
| GET /reviews/{version_id} workspace | 5 | 36.25 | 71.13 | 42.86 | 34.5 | 71.13 | ms |
| POST /reviews/approve | 1 | 66.66 | 66.66 | 66.66 | 66.66 | 66.66 | ms |
| POST /exports (3 formats) | 1 | 49.82 | 49.82 | 49.82 | 49.82 | 49.82 | ms |
| GET /exports file download | 3 | 26.27 | 32.72 | 26.39 | 20.18 | 32.72 | ms |

## Resource consumption

- Wall time: 27.7 s
- Process CPU time: 19.83 s (71.6% of one core)
- Peak process RSS: 230.3 MB
- Python traced peak: 55.16 MB
- GPU after run: {'name': 'NVIDIA GeForce RTX 5060 Laptop GPU', 'vram_total_mb': 8151, 'vram_used_mb': 6373, 'utilization_pct': 0}
- Storage: {'data_dir_after_runs': 220215, 'growth_during_generation': 118718, 'database_bytes': 1462272}
- Export success rate: 1.0
- Throughput: {'transformations_per_minute_stub': 640.59, 'worker_jobs_per_minute': 844.53}
- Failure rate: 0.0 · Retry rate: 0.0

## Live local inference

```json
{
  "available": true,
  "model": "qwen3:4b-instruct-2507-q4_K_M",
  "runtime": "ollama",
  "is_mock": false,
  "cold_ms": 1094.45,
  "warm_ms": [
    760.52,
    566.77
  ],
  "warm_p50_ms": 663.65,
  "gateway_timing": {
    "queue_ms": 0.0,
    "first_token_ms": null,
    "total_ms": 273.02
  },
  "usage": {
    "prompt_tokens": 23,
    "completion_tokens": 2
  },
  "note": "Real local Ollama model through the Model Router; single call cold, two calls warm."
}
```

## Notes

- Task start/queue insertion: 46.49 ms
- Ingestion task final status: PLANNED
- Transformation statuses: GENERATED_WITH_WARNINGS, GENERATED_WITH_WARNINGS, GENERATED_WITH_WARNINGS
- Files exported and downloaded: 3/3
- Benchmark runs completed without failed or retried pipeline steps; failure/retry behaviour is tested separately in the reliability suite.

## Limitations

- FastAPI TestClient timing includes the full ASGI stack but excludes TCP/TLS network latency.
- Pipeline/transformation numbers use the labelled deterministic stub router (is_mock=True) so they measure framework overhead, not model inference.
- Live inference is measured separately on the installed local model.
- RSS is the benchmark process working set; peak is sampled every 0.1 s.
- Single run on one machine; differences below ~10% are noise on a laptop.
