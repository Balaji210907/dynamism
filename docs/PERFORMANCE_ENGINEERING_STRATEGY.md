# DYNAMISM — Performance Engineering Strategy

| Field | Value |
|---|---|
| Document | PERFORMANCE_ENGINEERING_STRATEGY.md |
| Version | 1.0.0 (Phase 01) |
| Status | Specified — nothing measured |
| Owner | Architecture + Performance |

---

## 1. Mission and limits

DYNAMISM must feel fast on the machine it runs on: a local consumer computer with no
cluster, no GPU server and no cloud. Speed must not be bought with correctness, evidence
fidelity, security or privacy.

**The claim we make:** "DYNAMISM is engineered for speed, and we measure where it is fast
and where it is slow, on named hardware, with a published method."

**The claim we do not make:** "DYNAMISM is the fastest platform." There is no evidence
for that, and no fair way to obtain it from a single machine.

R-025: no performance number may appear in the product or the docs without a recorded
machine, model, version and date.

---

## 2. What "fast" means here

| Dimension | Definition | Why it matters |
|---|---|---|
| Time to first useful content | From send to the first text or stage card | Perceived responsiveness |
| Time to first preview | From start to a viewable deliverable | Confidence the work is real |
| Total completion | From start to `AWAITING_HUMAN_REVIEW` | Actual productivity |
| Steady-state throughput | Documents or slides per minute across a batch | Batch work |
| Resource ceiling | Peak RAM, VRAM, CPU | The app must not freeze the machine |
| Failure responsiveness | How fast a bad input fails | Avoids wasting minutes |
| Cancellation latency | Time to stop doing work | User control |

A "fast" result that is wrong is a failure, not a success. Quality gates are hard gates
and are never traded for latency in the same release.

---

## 3. Where the time actually goes

The pipeline is not one cost. It is four very different cost classes:

| Class | Stages | Typical behaviour | Main lever |
|---|---|---|---|
| I/O and network | upload, URL fetch | Milliseconds to seconds, variable | Concurrency, limits, caching |
| CPU extraction | parse, OCR, normalise | Seconds per document, predictable | Model load, page batching, OCR off by default |
| Model inference | evidence, planning, writing, verification | Dominated by prefill, then by decode | Context size, prefix reuse, model size, parallelism |
| Rendering | DOCX, PDF, PPTX, ZIP | Milliseconds to tens of seconds | Process reuse, avoiding LibreOffice per file |

The single most useful planning fact from the research: rendering and LibreOffice startup
often cost more than the model call for small documents, and per-file process startup
dominates batch conversion. See [OUTPUT_PROCESSING_PIPELINE_ANALYSIS.md](OUTPUT_PROCESSING_PIPELINE_ANALYSIS.md).

---

## 4. Strategy by area

### 4.1 Hardware-aware model routing

| Rule | Detail |
|---|---|
| Capability first | A task states what it needs, never a model name (ADR-017) |
| Fit before speed | A model that does not fit in VRAM is not selected, even if it is faster per token |
| Small model first for easy steps | Classification, tagging and short summaries use the small tier |
| Strong model only where it pays | Planning, long-form writing, verification |
| Explicit context size | MR-13: every request carries `num_ctx`; the runtime default is never used |
| Warm stay warm | `keep_alive` covers a task's expected duration; the model is not reloaded per step |
| One resident text model by default | MR-16; a second load needs a slot |
| Embedding model pinned resident | MR-17: retrieval must never wait for a load |
| Quantisation is identity | MR-20; a Q4 model is not silently swapped for Q8 |
| Fallback is declared | A fallback is a registry entry, not an improvisation |

Evidence for these rules is in
[LOCAL_AI_INFRASTRUCTURE_COMPARISON.md](LOCAL_AI_INFRASTRUCTURE_COMPARISON.md).

### 4.2 Parallelism

```mermaid
flowchart TB
    T["Task"] --> S["Sources"]
    S --> S1["Source A<br/>parse"]
    S --> S2["Source B<br/>parse"]
    S --> S3["Source C<br/>parse"]
    S1 --> CES["Evidence build<br/>ordered, single writer"]
    S2 --> CES
    S3 --> CES
    CES --> D1["Deliverable 1<br/>write"]
    CES --> D2["Deliverable 2<br/>write"]
    D1 --> V["Verify<br/>per deliverable"]
    D2 --> V
```

| Rule | Detail |
|---|---|
| Only independent work runs in parallel | The dependency graph decides, not the scheduler's appetite |
| Extraction parallel by document | Docling's pipeline is per-document; chunking per page pays model load repeatedly |
| Inference parallel only with slots | A single-slot runtime serialises anyway; queueing tells the truth |
| Verification parallel per deliverable | Independent |
| Global concurrency cap | CPU-bound work: `min(4, cores − 1)`; never all cores |
| Backpressure | When the queue exceeds a threshold, the API refuses new tasks with a reason |
| Contention guard | If a parallel run is slower than a serial baseline, the scheduler reduces the cap |

R-026: a benchmark that gains speed by removing a dependency edge or a security check is
invalid.

### 4.3 Streaming and incremental delivery

| Stage | Incremental behaviour |
|---|---|
| Upload | Chunked, progress per file, hash computed on the fly |
| Parse | Per-document completion events, not one event at the end |
| Evidence | Counts stream as claims are written |
| Writing | Token stream per section, section completion event |
| Verification | Per-check results as they finish |
| Render | Background; a preview may appear before the final file |
| Export | Job with progress and a ready event |

Rule: partial content is labelled `DRAFT — not verified`. It is never shown with a
verification badge it has not earned.

### 4.4 Caching

| Cache | Key | Invalidation |
|---|---|---|
| Blob dedupe | SHA-256 | Never (content addressed) |
| Extraction | `(blob_hash, extractor_version, options_hash)` | Extractor or option change |
| Embedding | `(chunk_hash, embed_model_id, dim)` | Model or dimension change |
| Retrieval | `(query_hash, index_version, filter_hash)` | Index or filter change |
| Prompt prefix | `(system_hash, doc_prefix_hash)` | Any change in the prefix |
| Render | `(content_hash, renderer_version, theme_hash)` | Content or renderer change |
| Model warm state | `model_digest + context_size` | Eviction or config change |

R-027: a cache key includes every input that can change the result, including the policy
version for anything that touches classification. A cache entry never crosses a project
boundary.

Cache safety rules:

1. Never cache across projects, even when hashes match.
2. Never serve a cached answer for a restricted item to a lower clearance.
3. A cached extraction of a file is valid only if the file hash matches exactly.
4. Cache hits and misses are counted per stage; a low hit rate is a finding, not a
   footnote.

### 4.5 Data processing

| Rule | Reason |
|---|---|
| Stream large files, do not load whole documents | Memory ceilings on 16 GB machines |
| Process by document, not by page, for model-based extraction | Model load is per process |
| Batch small database writes in one transaction per step | SQLite single-writer |
| Index the columns used by the UI lists | p95 list latency target |
| Cancel checks between steps and at job start | Responsiveness |
| Retry with backoff only on transient codes | Avoid retry storms |
| Recycle a worker only on a leak, not on a schedule | Recycling reintroduces cold start |

### 4.6 Rendering

| Principle | Detail |
|---|---|
| Content generation and rendering are separate steps | A render failure never loses content (C20) |
| Prefer native renderers | python-docx, PptxGenJS, openpyxl, ReportLab; no external process |
| LibreOffice only when fidelity is demanded | One long-lived process with a distinct profile per worker |
| Batch renders | One process call for a batch, not one per file |
| Preview before final | Cheap HTML or image preview first, then the heavy format |
| Background rendering | The review UI opens before the PPTX finishes |

Measured context: a 50-slide PPTX can be *built* in about a tenth of a second by a
JavaScript library, while converting the same deck to PDF through LibreOffice takes on the
order of a second per slide in a published test. Those are third-party numbers, not ours,
and they set the expectation that conversion is the expensive part.

### 4.7 Frontend

| Concern | Rule |
|---|---|
| Initial load | Route-level code splitting; no model or charting library in the first chunk |
| Navigation | Prefetch on intent, not on hover storms |
| Chat rendering | Tail-only markdown parse, block memoisation, frame-batched updates |
| Long lists | Virtualise transcripts, evidence lists and the library table |
| Large previews | Lazy, fixed-size placeholders, no layout shift |
| Background work | Web worker for diff computation and ZIP listing where possible |
| State | Server state cached by key; no global store for task lists |
| Motion | No animation that competes with progress truth |

---

## 5. Budgets and gates

| Level | Meaning | Action on miss |
|---|---|---|
| Budget | The number we aim for | Recorded as a finding |
| Threshold | The number we must not exceed in a release | Blocks the phase gate |
| Ceiling | The number that makes the product unusable | Blocks the release, not the phase |

Budgets are per **workload class** and per **hardware class**, never universal. The first
version of every number is `TBD` until the hardware profile exists (Q-061).

---

## 6. Measurement discipline

1. Every claim names the machine, OS, model, quantisation, context size, runtime version
   and date.
2. Cold start and warm start are measured and reported separately.
3. Repeated trials; report median and p95, not the best run.
4. Prefix caching is disabled or randomised when measuring prefill, because a cached
   repeat can inflate throughput by orders of magnitude.
5. Comparisons use the same inputs, the same quality criteria and the same concurrency.
6. A result that is faster but worse is reported as worse.

Detail: [PERFORMANCE_BENCHMARKING_METHODOLOGY.md](PERFORMANCE_BENCHMARKING_METHODOLOGY.md).

---

## 7. Anti-patterns we reject

| Anti-pattern | Why |
|---|---|
| Starting the strongest model for every step | Slow and memory-hungry for no quality gain |
| Loading and unloading models per step | Load time dominates short calls |
| Raising parallelism to win a benchmark | Contention makes real use slower |
| Reporting a cached run as throughput | Fabricates speed |
| Comparing a 4-bit local model with a cloud model on price or speed | Different work, different hardware |
| Hiding a stage inside "processing" | Blocks optimisation and trust |
| Shipping speed with a lower verification bar | Violates R-009 and R-014 |

---

## 8. Phase plan

| Phase | Performance work |
|---|---|
| 02 | Hardware profile, budgets recorded, launcher startup budget |
| 03 | Extraction throughput baseline, per-format timing |
| 05 | Evidence build timing, cache keys defined |
| 06 | Router latency, load time, warm-up, context policy |
| 07 | Skill routing latency, prompt prefix layout |
| 08 | Scheduler, parallelism cap, cancellation latency |
| 09 | Render timing per format, preview path |
| 10 | Verification cost, scanner cost |
| 11 | End-to-end workload suite, dashboard |
| 12 | Regression gates, published benchmark report |

---

## 9. Open questions

| ID | Question |
|---|---|
| Q-146 | Do we ship a per-machine performance profile the user can view and reset? |
| Q-147 | Is a second resident model ever worth it on a 24 GB GPU? |
| Q-148 | Do we optimise for a batch of ten decks or for one deck, when they conflict? |
