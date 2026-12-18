# DYNAMISM — Performance Observability Specification

| Field | Value |
|---|---|
| Document | PERFORMANCE_OBSERVABILITY_SPECIFICATION.md |
| Version | 1.0.0 (Phase 01) |
| Status | Specified — no metrics are collected |
| Owner | Architecture + Operations |

---

## 1. Principles

1. **Local by default.** Metrics stay on the machine. No external telemetry.
2. **Content-free.** Counts, IDs, durations and hashes only. Never text, file names,
   prompts or paths below the project root.
3. **Cheap.** Observability overhead target: under 2 % of task CPU time and under 20 MB
   of database growth per 1,000 tasks.
4. **Honest.** A missing measurement is shown as missing, never estimated silently.
5. **Bounded.** Metrics have retention and a size cap. They never grow without limit.

R-029: no document content, prompt text, file name or user identifier leaves the machine
through any observability path.

---

## 2. What is recorded

### 2.1 Stage events

```text
stage_event
  id, task_id, step_id, stage, attempt, status,
  queued_at, started_at, ended_at, duration_ms, queue_wait_ms,
  cpu_ms, peak_rss_mb, peak_vram_mb, model_id, cache_hit,
  input_units, output_units, error_code
```

One row per stage attempt. Stage names match
[OUTPUT_PROCESSING_PIPELINE_ANALYSIS.md](OUTPUT_PROCESSING_PIPELINE_ANALYSIS.md) §2.

### 2.2 Router events

```text
router_event
  id, request_id, capability, tier, model_id, model_digest, quantisation,
  context_size, prompt_tokens, completion_tokens, prefill_ms, decode_ms,
  ttft_ms, queue_wait_ms, load_ms, evicted_model, fallback_used, status
```

### 2.3 Scheduler events

```text
scheduler_event
  id, tick_at, queued, running, capacity_cpu, capacity_gpu, capacity_ram,
  started_jobs, finished_jobs, refused_jobs, refusal_reason, wait_ms_p95
```

### 2.4 Cache and resource samples

```text
cache_stat    id, at, cache_name, hits, misses, size_bytes, evictions
resource_stat id, at, cpu_pct, rss_mb, vram_mb, gpu_pct, disk_free_mb, db_size_mb
```

### 2.5 Assistant events

```text
assistant_stat
  id, at, intent, latency_ms, retrieval_ms, first_token_ms, tokens,
  citations, action_id, policy_decision, fallback_mode
```

No message text. No retrieved passage text.

---

## 3. Derived metrics

| Metric | Definition | Window |
|---|---|---|
| Active tasks | Tasks in a non-terminal state | Now |
| Queue length | Jobs `QUEUED` | Now |
| Median completion | p50 of task duration | 1 h, 24 h, 7 d |
| p95 completion | p95 of task duration | 24 h |
| Stage latency | p50/p95 per stage | 24 h |
| Model utilisation | Decode time per model / wall time | 1 h |
| Cache hit rate | Hits / (hits + misses) per cache | 24 h |
| Parallel efficiency | Sum of stage CPU time / wall time | Per task |
| Failure rate | Failed steps / attempts | 24 h |
| Retry rate | Attempts beyond the first / attempts | 24 h |
| Verification share | Verification time / total time | 24 h |
| Render share | Render time / total time | 24 h |
| Resource peak | Max RSS and VRAM | 24 h |
| TTFT p95 | Router TTFT | 1 h |

---

## 4. Dashboard

Local page at `/settings/performance`. Read-only.

| Panel | Content |
|---|---|
| Now | Active tasks, queue length, resident models, CPU/RAM/VRAM |
| Today | Median and p95 completion, failures, retries |
| Stages | Bar chart of p50/p95 per stage, with the slowest highlighted |
| Models | Utilisation, load count, evictions, TTFT per model |
| Cache | Hit rate per cache, size, evictions |
| Bottleneck | The stage with the largest share of end-to-end time, with its evidence |
| History | Last 20 benchmark runs with hardware fingerprint and date |
| Warnings | Machine-readable findings, for example "VRAM above 95 % during W05" |

Rules:

- No chart without a table view of the same data.
- Every number shows its sample size and window.
- "No data yet" is a state, not a zero.
- A bottleneck claim names the stage, the sample count and the window.

---

## 5. Bottleneck identification

The dashboard ranks stages by **share of total time**, not by absolute duration, and
refuses to name a bottleneck when the sample is too small.

| Rule | Value |
|---|---|
| Minimum samples | 20 tasks for a bottleneck claim |
| Comparison | Same workload class only; W02 and W05 are not pooled |
| Report | Stage, share, p95, sample count, window |
| Suppression | If two stages are within 5 percentage points, both are named, not one |

This prevents the common failure of "the model is slow" when the real cost is a per-file
LibreOffice start.

---

## 6. Retention and size

| Data | Retention | Cap |
|---|---|---|
| Stage events | 30 days | 500 MB, then oldest rolled up |
| Router events | 30 days | 300 MB |
| Scheduler events | 7 days | 100 MB |
| Resource samples | 7 days, 10 s interval | 200 MB |
| Assistant stats | 30 days | 100 MB |
| Rollups | 12 months | 50 MB |

Rollups keep hourly and daily aggregates: count, p50, p95, max. Raw rows are deleted
after the retention window. A size cap is enforced by the retention job, which reports
what it deleted.

---

## 7. Overhead control

| Control | Rule |
|---|---|
| Batching | Insert metrics in batches of up to 100 rows |
| Sampling | Resource samples every 10 s, not per event |
| Separation | Metrics writes use a separate connection and never join a task transaction |
| Backpressure | If the metrics queue exceeds 10,000 rows, sampling drops to 1 in 4 and records that it did |
| Disable | A user can turn off detailed metrics; the dashboard then shows aggregates only |
| Startup | Metrics initialisation must not delay app start by more than 50 ms |

---

## 8. Privacy rules

| Prohibited in any metric row | Enforced by |
|---|---|
| Source text or prompt text | Allow-listed schema, no free-text fields |
| File names and paths | IDs only; a test asserts no path separator in metric rows |
| User identifiers | A stable local hash, never a name or email |
| Retrieved passages | Counts and chunk IDs only |
| Secret values | Scanner runs on metric payloads in test |
| Machine hostname | Replaced by a hardware fingerprint hash |

A canary test plants a known string in a source and asserts it never appears in any metric
table, log or dashboard payload.

---

## 9. Failure signalling

| Signal | Condition | User-visible |
|---|---|---|
| `SLOW_STAGE` | A stage p95 exceeds its budget by 50 % over 20 samples | Warning with the stage name |
| `VRAM_PRESSURE` | Peak VRAM above 95 % twice in 10 tasks | Suggestion to use a smaller model |
| `CACHE_COLD` | Hit rate below 20 % for extraction over 50 tasks | Suggestion to check file churn |
| `QUEUE_BUILDUP` | Queue above 10 for 5 minutes | Banner with the cause |
| `MODEL_THRASH` | More than 3 loads per 10 tasks | Suggestion to raise keep-alive |
| `RENDER_DOMINANT` | Render share above 40 % | Suggestion to use native renderers |

Warnings suggest; they never change settings automatically.

---

## 10. Tests

| ID | Test | Pass |
|---|---|---|
| PO-01 | No content in metrics | Canary never appears |
| PO-02 | Overhead | Under 2 % on a standard task |
| PO-03 | Retention | Rows older than the window are gone; rollups remain |
| PO-04 | Size cap | Cap enforced and reported |
| PO-05 | Dashboard honesty | A missing stage shows "no data" |
| PO-06 | Bottleneck guard | Fewer than 20 samples produces no claim |
| PO-07 | No outbound traffic | A full task run opens no external connection |
| PO-08 | Disable | Detail off still leaves aggregates |

---

## 11. Open questions

| ID | Question |
|---|---|
| Q-159 | Do we keep the metrics tables in the main database or a second SQLite file? |
| Q-160 | Should users be able to export a performance report to share with support? |
| Q-161 | Is a 10 s resource sample enough to catch memory spikes? |
