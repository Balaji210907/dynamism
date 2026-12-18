# DYNAMISM — Phase 12 Benchmark Results

| Field | Value |
|---|---|
| Date | 2026-12-16 |
| Baseline JSON | `benchmarks/results/phase12-baseline-20261216T120545Z.json` |
| Optimised JSON | `benchmarks/results/phase12-optimised-20261216T121033Z.json` |
| Summary table | `benchmarks/results/phase12-latest.md` |
| Runner | `benchmarks/run_phase12.py` |

All numbers below were read from the saved JSON files. No benchmark value was invented.

---

## 1. Environment and dataset

| Item | Value |
|---|---|
| OS | `Windows-11-10.0.26300-SP0` |
| CPU | Intel64 Family 6 Model 183 Stepping 1, GenuineIntel, 24 logical CPUs |
| RAM | 24,280.2 MB |
| GPU | NVIDIA GeForce RTX 5060 Laptop GPU, 8151 MB VRAM |
| Python | 3.12.10 |
| Node.js | v24.20.0 |
| Database | SQLite via SQLAlchemy 2.0.36, Alembic head `e9f0a1b2c3d4` |
| Dataset | `benchmarks/workloads/phase12`, 13 synthetic files |
| Live model | `qwen3:4b-instruct-2507-q4_K_M` via Ollama and local Model Router |
| Gateway | Local loopback `127.0.0.1:8100` |

The workload is the same for baseline and optimised runs on the same machine. Single-run
laptop measurements below ~10% are treated as noise.

## 2. Latency table (baseline vs optimised)

Values are milliseconds. `n` is the sample count.

| Metric | n | Baseline p50 | Optimised p50 | Baseline p95 | Optimised p95 |
|---|---:|---:|---:|---:|---:|
| `GET /health` deep (gateway down) | 10 | 415.72 | 404.01 | 493.75 | 645.49 |
| `GET /health/ready` cheap readiness | 10 | not present | 9.24 | not present | 11.37 |
| `GET /projects` (20 rows) | 20 | 7.37 | 8.59 | 8.93 | 10.19 |
| `POST /uploads` (5 dataset files) | 5 | — | 22.06 | — | 76.30 |
| `POST /uploads` (300 existing blobs) | 3 | 32.03 | 17.31 | 33.89 | 18.54 |
| Worker job (ingest+extract+understand) | 6 | 65.46 | 71.05 | 629.46 | 568.91 |
| Transformation wall (1 deliverable, 3 files, stub) | 3 | 108.43 | 93.66 | 222.74 | 200.82 |
| Security verification (`verify_content`) | 20 | 6.77 | 5.42 | 7.71 | 6.24 |
| Output inspection (markdown) | 50 | 0.26 | 0.13 | 0.27 | 0.14 |
| Release gate composition | 50 | 0.11 | 0.07 | 0.12 | 0.10 |
| Orchestration workflow wall (3 stub tasks, 50 ms delay) | 2 | 368.16 | 321.10 | 396.60 | 330.12 |
| Orchestration queue wait | 6 | — | 10.34 | — | 30.27 |
| `GET /metrics/summary` (4,000 requests + 2,000 stage rows) | 10 | 179.32 | 51.47 | 213.35 | 56.76 |
| `GET /reviews/{version_id}` workspace | 5 | 39.14 | 36.25 | 98.57 | 71.13 |
| `POST /reviews/approve` | 1 | 59.25 | 66.66 | 59.25 | 66.66 |
| `POST /exports` (3 formats) | 1 | 38.05 | 49.82 | 38.05 | 49.82 |
| `GET /exports` file download | 3 | 23.98 | 26.27 | 24.31 | 32.72 |

Additional optimised-run values from `phase12-latest.md`:

- Transformation stage medians: `source_resolution` 2.13, `planning` 21.87,
  `workflow_generation` 118.40, `content_validation` 0.65, `rendering` 48.48,
  `persistence` 120.32, `artifact_validation` 21.14 ms.
- Worker job p50 71.05 ms, p95 568.91 ms, avg 165.09 ms over 6 samples.
- Review approve/export are single-sample measurements and can move with SQLite write
  timing and host load; no improvement is claimed for them.

## 3. Throughput, reliability and storage

| Metric | Baseline | Optimised |
|---|---:|---:|
| Benchmark wall time | 35.26 s | 27.70 s |
| Transformations per minute (stub) | 553.37 | 640.59 |
| Worker jobs per minute | 916.60 | 844.53 |
| Failure rate | 0.0 | 0.0 |
| Retry rate | 0.0 | 0.0 |
| Export success rate | 1.0 (3/3 files) | 1.0 (3/3 files) |
| Storage growth during generation | 118,723 B | 118,718 B |
| Database size after run | 2,146,304 B | 1,462,272 B |
| Data directory after runs | 220,221 B | 220,215 B |

Throughput and wall time vary with sequential test order and host cache state; the
values show no regression. Storage growth is effectively identical (5-byte difference).

## 4. Resource consumption

| Resource | Baseline | Optimised |
|---|---|---|
| Process CPU time | 21.25 s | 19.83 s |
| CPU percent of one core | 60.3% | 71.6% |
| Peak process RSS | 234.1 MB | 230.3 MB |
| Tracemalloc peak | 55.13 MB | 55.16 MB |
| GPU VRAM used after run | 6292 MB / 8151 MB | 6373 MB / 8151 MB |
| GPU utilisation after run | 0% | 0% |

Peak RSS stayed about 230 MB. VRAM usage on this laptop is dominated by the already
loaded local model runtime (about 6.3 GB of 8.1 GB), not by the API benchmark process.
The model registry enforces `max_concurrent: 1` and queue depth 16, so the system does
not load several models in parallel.

## 5. Live local inference

Measured through the real Model Router and local Ollama runtime (`is_mock=false`):

| Run | Cold call | Warm call 1 | Warm call 2 | Warm p50 |
|---|---:|---:|---:|---:|
| Baseline | 7687.31 ms | 859.95 ms | 663.80 ms | 761.88 ms |
| Optimised | 1094.45 ms | 760.52 ms | 566.77 ms | 663.65 ms |

Both runs used the same model (`qwen3:4b-instruct-2507-q4_K_M`), 23 prompt tokens and 2
completion tokens; gateway total timing was 298.85 ms baseline and 273.02 ms optimised.
The large cold-call difference is consistent with model/cache warm state and host load,
not a code change; Phase 12 does not claim a cold-inference optimisation from this.

## 6. Pass/fail and scope evidence

- `failure_rate = 0.0`, `retry_rate = 0.0`, `export_success_rate = 1.0` in both runs.
- Transformation statuses in optimised run: 3 × `GENERATED_WITH_WARNINGS` (stub router
  labelled as mock; human review required as designed).
- No model was downloaded, no external AI API was configured and no new service was
  added.
- Benchmark files: `benchmarks/run_phase12.py`, `benchmarks/create_workloads.py`.

## 7. Limitations

- `TestClient` timings exclude real network stack latency and browser rendering time.
- Pipeline and deliverable timings use the labelled deterministic stub router; they
  measure framework and storage overhead, not model inference speed.
- The live inference sample is small (one cold, two warm short prompts) and is not a
  model-quality benchmark.
- Laptop power state, background Ollama residency and disk cache affect single-run
  measurements. Comparisons are valid only on this same machine and workload.
- No GPU utilisation sampling during inference was added because the existing hardware
  discovery only reports a point-in-time NVML snapshot; the observed value after the run
  is recorded as such.
