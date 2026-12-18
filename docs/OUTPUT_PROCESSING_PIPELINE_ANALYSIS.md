# DYNAMISM — Output Processing Pipeline Analysis

| Field | Value |
|---|---|
| Document | OUTPUT_PROCESSING_PIPELINE_ANALYSIS.md |
| Version | 1.0.0 (Phase 01) |
| Status | Specified — no measurement exists |
| Owner | Architecture |

---

## 1. How to read this document

Every stage has: expected cost class, resource profile, likely bottleneck, and the
optimisation that matters. All times are **expectations**, not measurements. The `TBD`
marker means the number cannot be set before the hardware profile (Q-061).

Cost classes: **I/O** (network or disk), **CPU** (single-thread), **CPU-P** (parallel
CPU), **GPU** (model inference), **MEM** (memory-bandwidth or capacity bound).

---

## 2. Stage table

| # | Stage | Cost class | Expected time | Peak RAM | VRAM | Likely bottleneck | Main optimisation |
|---|---|---|---|---|---|---|---|
| 1 | Input submit | I/O | < 50 ms | small | 0 | Validation work in the request | Validate cheaply, defer the rest |
| 2 | File upload | I/O | 50 ms–2 s | streamed | 0 | Disk write plus hashing | Chunked write, hash while streaming |
| 3 | URL retrieval | I/O | 0.3–5 s | small | 0 | Remote server, TLS | Timeout, size cap, conditional GET |
| 4 | Content extraction | CPU | 0.25–1 s per page | 1–2 GB | 0 | Layout and table models | Disable OCR and table structure when not needed |
| 5 | OCR | CPU/GPU | 1–30 s per page | 0.5–2 GB | 0–2 GB | Recognition model | Only for image-only pages, detect first |
| 6 | Normalisation | CPU | 10–200 ms per doc | small | 0 | Text assembly | Single pass, no re-parse |
| 7 | Evidence extraction | GPU | 2–20 s per source | small | model | Model decode length | Chunking, small model, batching |
| 8 | Classification | CPU | 5–50 ms per item | small | 0 | Pattern scanning | Compile patterns, scan once |
| 9 | Planning | GPU | 1–5 s | small | model | Prefill of the evidence bundle | Prefix reuse, compact evidence summary |
| 10 | Skill selection | CPU | 5–40 ms | small | 0 | BM25 plus vector search | Cache per task signature |
| 11 | Agent scheduling | CPU | < 10 ms per step | small | 0 | SQLite write | One transaction per scheduling pass |
| 12 | Model load | I/O/GPU | 1–20 s | 1–2 GB host | size | Disk read, VRAM copy | keep_alive, warm-up at task start |
| 13 | Model inference | GPU | 10–60 tok/s | small | model | Decode bandwidth | Smaller model, prefix cache, quantisation |
| 14 | Agent execution | mixed | 5–120 s per deliverable | small | model | Sequential dependencies | Parallel independent sections |
| 15 | Output assembly | CPU | 50–500 ms | small | 0 | Markdown and schema merge | Streaming assembly |
| 16 | Verification | GPU + CPU | 3–30 s | small | model | Claim count | Batch claims, small checker model |
| 17 | Review preparation | CPU | 100–400 ms | small | 0 | Building the diff and report | Materialise in the background |
| 18 | File rendering | CPU | 0.1–5 s native, up to ~1 s/slide via LibreOffice | 200–800 MB | 0 | External process startup | Long-lived process, batching |
| 19 | Export preparation | I/O | 100 ms–3 s | small | 0 | ZIP compression | Store already-compressed files without recompression |
| 20 | Download ready | I/O | < 100 ms | streamed | 0 | Browser write | Stream, do not buffer |

---

## 3. Dependency graph

```mermaid
flowchart LR
    A["1 Submit"] --> B["2 Upload"]
    A --> C["3 URL fetch"]
    B --> D["4 Extract"]
    C --> D
    D --> E["5 OCR<br/>only if needed"]
    E --> F["6 Normalise"]
    F --> G["7 Evidence"]
    G --> H["8 Classify"]
    H --> I["9 Plan"]
    I --> J["10 Skills"]
    J --> K["11 Schedule"]
    K --> L["12 Load model"]
    L --> M["13 Infer"]
    M --> N["14 Execute"]
    N --> O["15 Assemble"]
    O --> P["16 Verify"]
    P --> Q["17 Prepare review"]
    Q --> R["18 Render"]
    R --> S["19 Package"]
    S --> T["20 Download"]
```

Parallel edges that are safe:

- Stages 2 and 3 for different sources.
- Stage 5 per page, if OCR runs in its own pool.
- Stage 14 for independent deliverables.
- Stage 16 per deliverable.
- Stage 18 for independent formats.

Edges that are **not** safely parallel:

- Stage 7 before 4 completes for the same source.
- Stage 8 before 7 (classification needs claims).
- Stage 9 before 8 (a plan cannot filter unclassified evidence).
- Stage 16 before 15 (nothing to verify yet).
- Stage 19 before 18 (nothing to package).

---

## 4. Memory profile

| Situation | Expected peak | Risk |
|---|---|---|
| Idle app | 300–600 MB | none |
| Parse one large PDF | 1.5–2.5 GB in the worker | Worker OOM on 8 GB machines |
| Two parses in parallel | 3–4 GB | Contention; cap concurrency by RAM |
| Text model resident | Model size in VRAM plus host overhead | Spill to CPU if context grows |
| Render 200-page PDF | 300–800 MB | Rare but spiky |
| ZIP of 20 files | Small if streamed | Large if buffered |

Rules:

1. The scheduler estimates memory before starting a job and refuses when the estimate
   exceeds the free budget.
2. A parse of a very large document uses streaming where the parser allows it.
3. OCR is not run on pages that already have a text layer, unless the user asks.
4. A failed allocation is a clean job failure with a reason, never a crash of the API.

---

## 5. Per-stage failure and cost interaction

| Failure | Cost already paid | Recovery |
|---|---|---|
| URL blocked | None | Fix the input |
| Unsupported file | Upload only | Remove or convert |
| Encrypted PDF | Parse attempt | Ask for a decrypted copy |
| No capable model | None | Install a model, retry the step |
| Inference timeout | Prefill plus partial decode | Retry with a smaller context |
| Claim verification fails | All generation | Review flags, targeted repair |
| Security block | Generation | Review the finding, no bypass |
| Render failure | All generation | Retry render; content is kept |

Design rule: put cheap, fatal checks first. Format, size, SSRF and permission checks all
run before any model work.

---

## 6. Where optimisation pays

Ranked by expected effect on end-to-end time, based on the cost classes above:

| Rank | Lever | Why it matters |
|---|---|---|
| 1 | Model already loaded and warm | Load time can exceed the work of a short step |
| 2 | Explicit, small context | Prefill is quadratic-ish in prompt length; a 4k context instead of 32k changes everything |
| 3 | Prefix reuse | Stable system prompt and document preamble first; timestamps last |
| 4 | Right model per step | A small model for tagging saves most of the token budget |
| 5 | Extraction options | Turning off table structure and OCR cuts extraction cost substantially |
| 6 | Batch rendering | One process call for many files beats one per file |
| 7 | Parallel extraction of independent documents | Linear gain until memory or CPU saturates |
| 8 | Streaming assembly | Perceived time falls even when total time does not |
| 9 | Cache hits on re-runs | A regeneration touches one section, not the whole deck |
| 10 | Frontend virtualisation | Keeps the UI honest during a long run |

Not in the list: speculative decoding and multi-model pipelining. Both are real in
published tests, but gains are workload-dependent, can reverse on some hardware, and
cannot be promised before measurement. They stay in the PoC backlog, not in the plan.

---

## 7. Measurement points

Each stage emits one structured timing record:

```text
stage_event
  id, task_id, stage, attempt, started_at, ended_at, duration_ms,
  queue_wait_ms, cpu_ms, peak_rss_mb, peak_vram_mb, model_id, cache_hit,
  input_units (pages | chunks | tokens), output_units, status
```

Rules: no content, no file names, IDs only. A stage that does not emit is a defect.
The dashboard in [PERFORMANCE_OBSERVABILITY_SPECIFICATION.md](PERFORMANCE_OBSERVABILITY_SPECIFICATION.md)
reads these rows.

---

## 8. Open questions

| ID | Question |
|---|---|
| Q-149 | Is per-page OCR parallelism worth the memory, or is per-document simpler and safer? |
| Q-150 | Do we keep a LibreOffice process resident for the whole session, or start it per batch? |
| Q-151 | What is the largest document we promise to handle in one task? |
