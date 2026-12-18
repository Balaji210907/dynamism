# DYNAMISM — Phase 12 Performance Optimisation Report

| Field | Value |
|---|---|
| Date | 2026-12-16 |
| Baseline result | `benchmarks/results/phase12-baseline-20261216T120545Z.json` |
| Optimised result | `benchmarks/results/phase12-optimised-20261216T121033Z.json` |
| Runner | `benchmarks/run_phase12.py` |
| Rule applied | Measure first; change only where a measured problem or operational gap exists |

---

## 1. Baseline bottlenecks

From the baseline benchmark on the same machine and dataset:

1. **Deep `/api/v1/health` is slow for supervision.** p50 415.72 ms, p95 493.75 ms when
   the model gateway is down. It probes gateway status, worker heartbeat, database and a
   recursive blob usage walk plus disk check. It is a diagnostic endpoint, not a readiness
   probe.
2. **`GET /metrics/summary` is slow at realistic row counts.** With 4,000 request rows
   and 2,000 stage rows: p50 179.32 ms, p95 213.35 ms, avg 167.83 ms. The service loaded
   full ORM entities for summary aggregation instead of only the columns needed.
3. **Upload capacity check walks the blob tree with `Path` objects.** With 300 existing
   blobs, `POST /uploads` p50 was 32.03 ms, p95 33.89 ms. The request path calls
   `usage_bytes()` twice (capacity check and metrics/health paths); constructing a `Path`
   object for every file adds avoidable overhead.
4. **Operational gap: no cheap readiness endpoint.** The existing check script and
   external supervision had no endpoint that separated process readiness from subsystem
   diagnostics.

## 2. Changes implemented

| Change | File | Root cause addressed |
|---|---|---|
| Added `GET /api/v1/health/ready` | `apps/api/dynamism/api/v1/health.py` | Separates cheap process readiness (DB `SELECT 1`, staging write, free disk > 16 MB) from deep diagnostics; returns 200/503; does not probe gateway or walk blobs |
| Column-only metrics summaries | `apps/api/dynamism/services/metrics/service.py` | `request_summary` and `stage_summary` select only timestamp/status/stage columns instead of hydrating ORM entities |
| Iterative `os.scandir` usage walk | `apps/api/dynamism/services/storage/service.py` | Avoids constructing `Path` objects for every file in `usage_bytes()`; skips unreadable entries |

No migrations, no new dependencies, no model changes, no external services, and no
security/evidence/approval controls were weakened.

## 3. Measured results against baseline

All values are from the saved JSON results. Percentages use p50 unless stated.

| Metric | Baseline | Optimised | Change | Justified? |
|---|---:|---:|---:|---|
| `GET /health/ready` p50 / p95 | not present | 9.24 / 11.37 ms | New cheap readiness endpoint (about 45× faster than deep health p50) | Yes — operational readiness |
| Deep `GET /health` p50 | 415.72 ms | 404.01 ms | ≈ −2.8% (noise; not changed by design) | Deep endpoint intentionally remains diagnostic |
| `GET /metrics/summary` p50 / p95 | 179.32 / 213.35 ms | 51.47 / 56.76 ms | **−71.3% p50, −73.4% p95** | Yes — measured query bottleneck |
| `POST /uploads` with 300 blobs p50 / p95 | 32.03 / 33.89 ms | 17.31 / 18.54 ms | **−46.0% p50, −45.3% p95** | Yes — measured storage walk overhead |
| Transformation wall (stub, 3 files) p50 | 108.43 ms | 93.66 ms | −13.6% (single small sample; treat as mixed host/IO noise, not a claimed optimisation) | Not claimed |
| Security verification p50 | 6.77 ms | 5.42 ms | −19.9% (small sample; not a claimed optimisation) | Not claimed |
| Output inspection p50 | 0.26 ms | 0.13 ms | −0.13 ms absolute; sub-millisecond noise | Not claimed |
| Release gate p50 | 0.11 ms | 0.07 ms | sub-millisecond noise | Not claimed |
| Orchestration wall p50 | 368.16 ms | 321.10 ms | −12.8% (n=2; noise) | Not claimed |
| Benchmark wall time | 35.26 s | 27.70 s | −21.4% (whole-run timing; order/cache effects possible) | Not claimed as one optimisation |
| Peak RSS | 234.1 MB | 230.3 MB | −3.8 MB (noise-level) | No memory claim |
| Storage growth during generation | 118,723 B | 118,718 B | −5 B | No storage regression |

The two justified performance improvements are `GET /metrics/summary` and the upload
capacity walk. The readiness endpoint is a new operational capability; deep health is
unchanged by design.

## 4. Algorithmic and trade-off analysis

- **Metrics summary:** selecting `(created_at, status_code)`, `(created_at, duration_ms)`,
  stage and duration columns avoids ORM identity-map and row-object overhead while
  keeping the same aggregation semantics and response shape. Existing metrics and
  performance tests pass.
- **Storage usage:** iterative `os.scandir` with `follow_symlinks=False` avoids path
  allocations and symlink traversal. It still visits every file; correctness is unchanged.
  Existing storage tests pass.
- **Readiness:** `/health/ready` deliberately omits model gateway, worker heartbeat and
  blob usage to stay fast when the gateway is down. Deep `/health` remains authoritative
  for subsystem diagnostics. Readiness returns 503 if database or staging write/disk
  threshold fails. This avoids supervisors restarting the API during a model outage.

## 5. Other areas evaluated (no change justified)

| Area | Evaluation | Decision |
|---|---|---|
| Frontend | Next.js production build succeeds with 18 routes; shared first-load JS 103 kB; route first-load JS about 106–125 kB; 20 Vitest tests pass; typecheck passes. No measured slow render or network route bottleneck in scope. | No frontend performance code change |
| Model Router | Central router, `max_concurrent: 1`, queue depth 16; live local model measured separately (warm p50 663.65 ms optimised run). No new models or concurrency increase. | No change |
| Orchestration | Default max parallel tasks 2, max tasks 8, retry/timeout/lease recovery tested. No deadlock observed. | No uncontrolled parallelism added |
| Database | SQLite single writer, busy timeout 5 s; metrics query fixed; no migration/index added because no index-related slow query was demonstrated beyond the ORM hydration issue. | No schema change |
| Storage lifecycle | Data growth during generation ~118.7 kB; staging sweep exists (files older than 1 hour); no user data deleted. | No retention change |
| Logs | JSONL log rotation already configured (5 MB, 3 files). | No change |

## 6. Regression and preservation checks

- Full functional evaluation: 25/25 scenarios PASS, 4/4 dataset checks PASS.
- Focused tests after optimisation: storage, performance smoke, projects/tasks, new
  Phase 12 reliability/backup/security tests passed.
- Full Python regression result is recorded in `PHASE_12_FINAL_ACCEPTANCE_REPORT.md`.
- No change touches evidence integrity, privacy, approval enforcement, export checks or
  security gates; the verification bug fix strengthens evidence integrity.

## 7. Limitations

- Single-machine single-run samples; sub-10% deltas are treated as noise.
- Metrics summary optimisation was measured with 4,000 request + 2,000 stage rows;
  larger tables were not generated.
- Upload improvement scales with blob count; the 300-blob test is representative of
  small local workspaces, not multi-million-file stores.
- Frontend load timing was not measured with a browser performance trace; only build
  sizes and existing UI tests support the no-change decision.
