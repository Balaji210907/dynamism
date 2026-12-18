# DYNAMISM — Model Router Specification

| Field | Value |
|---|---|
| Document | MODEL_ROUTER_SPECIFICATION.md |
| Version | 1.0.0 (Phase 01) |
| Status | Implemented in Phase 06. See [LOCAL_MODEL_ROUTER.md](LOCAL_MODEL_ROUTER.md) for what was actually built, and [PHASE_06_IMPLEMENTATION_REPORT.md](PHASE_06_IMPLEMENTATION_REPORT.md) for results |
| Implements | C06, C07 |
| Phase | 02 (discovery shell), 06 (full router) |

---

## 1. Purpose

The Model Router is the **only** authorised gateway between DYNAMISM and local AI model
runtimes. It turns "I need to extract claims from 8,000 tokens" into "run model X on
runtime Y with these parameters, under this priority, with this fallback".

It exists because:

1. Inference must never leave the machine. One gateway makes that auditable.
2. Models have different capabilities. Agents ask for a capability, not a model name.
3. Hardware is finite. Something must schedule VRAM and CPU.
4. Model behaviour changes with versions. Every output must record what produced it.

**Hard rule:** no module outside `services/model_gateway` may import an inference client.
Enforced by an import-linter contract in CI (test MR-01).

---

## 2. Boundary

```mermaid
flowchart LR
    subgraph APP["Application side"]
        A1["Agents"]
        A2["Skills"]
        A3["Evidence builder"]
        A4["Verification"]
        A5["Ingestion (OCR/ASR)"]
    end
    A1 --> C["Router client<br/>typed, capability-based"]
    A2 --> C
    A3 --> C
    A4 --> C
    A5 --> C
    C -->|"HTTP 127.0.0.1:8100"| GW["Model Gateway"]
    subgraph GWIN["Model Gateway internals"]
        GW --> REG["Registry"]
        GW --> CAP["Capability probe"]
        GW --> SCH["Scheduler + queue"]
        GW --> RT["Runtime adapters"]
        GW --> OBS["Metrics + inference log"]
        GW --> POL["Policy: allowed models,<br/>context, timeouts"]
    end
    RT --> O1["Ollama adapter"]
    RT --> O2["llama.cpp adapter"]
    RT --> O3["vLLM adapter"]
    RT --> O4["ASR adapter (faster-whisper)"]
    RT --> O5["TTS adapter (Piper)"]
    RT --> O6["OCR adapter"]
```

The gateway is a separate process for three reasons: crash isolation, VRAM bookkeeping,
and a single place to hold the runtime allow-list. It is not a microservice in the
networking sense — it binds to loopback and has no external authentication surface.

---

## 3. Request contract

```jsonc
POST /v1/infer
{
  "request_id": "inf_01HB...",          // idempotency key, client-generated ULID
  "capability": "text_generation",       // required
  "priority": "interactive",             // interactive | normal | batch
  "task_id": "tsk_...",                  // for metrics attribution
  "workflow_execution_id": "wfe_...",
  "agent_run_id": "agr_...",
  "input": {
    "messages": [{"role": "system", "content": "..."},
                 {"role": "user", "content": "..."}],
    "media": [{"kind": "image", "blob_ref": "blob:sha256:..."}],
    "response_format": {"type": "json_schema", "schema_ref": "skill://cyber.analysis/out@1.0.0"}
  },
  "constraints": {
    "max_output_tokens": 1200,
    "temperature": 0.2,
    "seed": 42,
    "context_budget_tokens": 16384,
    "deadline_ms": 60000,
    "allow_fallback": true,
    "deterministic": true
  },
  "routing": {
    "model_hint": null,                   // optional pin, honoured only if allowed
    "exclude_models": ["mdl_..."],
    "tier": "balanced"                    // fast | balanced | quality
  }
}
```

Response:

```jsonc
{
  "request_id": "inf_01HB...",
  "status": "ok",                        // ok | timeout | cancelled | unavailable | error
  "output": {"content": "...", "parsed": {...}, "format": "text"},
  "model": {"id": "mdl_...", "name": "qwen2.5-14b-instruct-q4_K_M",
            "runtime": "ollama", "version_digest": "sha256:..."},
  "usage": {"prompt_tokens": 5321, "completion_tokens": 817, "total_tokens": 6138},
  "timing": {"queue_ms": 220, "load_ms": 0, "first_token_ms": 640, "total_ms": 9120},
  "fallback_used": false,
  "warnings": []
}
```

**Errors** use problem details with `code` from: `NO_CAPABLE_MODEL`, `MODEL_LOAD_FAILED`,
`CONTEXT_TOO_LONG`, `TIMEOUT`, `CANCELLED`, `QUEUE_FULL`, `RUNTIME_ERROR`,
`SCHEMA_INVALID_OUTPUT`, `POLICY_BLOCKED`.

`input.messages` content is never written to logs. Only token counts and hashes are.

---

## 4. Capability model

A capability is a declared, probeable ability. Capabilities are what agents request.

| Capability | Input | Output | Typical runtime |
|---|---|---|---|
| `text_generation` | text/messages | text | Ollama, llama.cpp, vLLM |
| `reasoning` | text/messages | text (long chain) | Ollama, vLLM |
| `summarisation` | long text | shorter text | text model |
| `classification` | text + label set | label + score | small model |
| `information_extraction` | text + schema | JSON | mid model |
| `embeddings` | text list | vectors | embedding model |
| `ocr` | image | text + boxes | OCR model |
| `image_understanding` | image + text | text | vision model |
| `asr` | audio | transcript + timestamps | faster-whisper |
| `tts` | text + voice | audio | Piper |
| `image_generation` | text | image | diffusion model (deferred) |
| `reranking` | query + docs | scores | reranker (optional) |

Rules:

- A capability is **supported** for a model only after a probe confirms it
  (§6). A model card claim is not enough.
- `summarisation` and `classification` may map to a `text_generation` model; the router
  allows capability aliasing defined in `routing.yaml`, but each alias is explicit.
- Requesting an unknown capability returns `NO_CAPABLE_MODEL` with the list of known
  capabilities.

---

## 5. Model registry

`models/registry.yaml` is the declarative source of truth. Each entry:

```yaml
- id: mdl_qwen25_14b_q4
  name: qwen2.5-14b-instruct-q4_K_M
  runtime: ollama
  runtime_ref: "qwen2.5:14b-instruct-q4_K_M"
  family: qwen
  params_b: 14
  quantization: q4_K_M
  licence: "Apache-2.0"
  licence_review: done            # done | pending | rejected
  capabilities: [text_generation, reasoning, summarisation, information_extraction]
  context_window: 32768
  max_output_default: 2048
  languages: [en, hi, ta, ...]
  modalities: {in: [text], out: [text]}
  resources:
    vram_gb_est: 10.5             # estimate, not measured
    ram_gb_est: 2.0
    disk_gb: 9.0
    cpu_ok: true
    gpu_preferred: true
  probe:
    status: unprobed              # unprobed | passed | failed
    last_probe_at: null
    results: {}
  enabled: true
  notes: "Quantisation chosen for 12 GB VRAM class; verify on target hardware."
```

**Licence gate:** a model with `licence_review: pending` may be registered and shown in
the UI but cannot be routed in `production` mode. Non-commercial licences are flagged
loudly. DYNAMISM does not ship model weights; it registers them.

`models/routing.yaml`:

```yaml
version: 1
defaults:
  tier: balanced
  allow_fallback: true
  max_context_utilisation: 0.75     # leave headroom
routes:
  - capability: text_generation
    tier: fast       -> model: mdl_small_instruct
    tier: balanced   -> model: mdl_qwen25_14b_q4
    tier: quality    -> model: mdl_large_reasoner
    fallback: [mdl_small_instruct]
  - capability: information_extraction
    -> model: mdl_mid_json_strong
    fallback: [mdl_qwen25_14b_q4]
  - capability: embeddings
    -> model: mdl_bge_m3
constraints:
  interactive_timeout_ms: 90000
  batch_timeout_ms: 600000
  max_concurrent_gpu_requests: 1     # depends on hardware profile
```

---

## 6. Capability probing

On **Detect**, and again after any model change:

1. Read the model card from the runtime (`ollama show`, `GET /v1/models`, llama.cpp
   `/props`). Record architecture, context length, quantisation, modalities.
2. Run three cheap probes with a fixed seed and tiny output:
   - instruction following ("Reply with the word OK"),
   - JSON compliance (return `{"ok": true}` against a schema),
   - language check (one sentence in the declared primary language).
3. For `ocr`, `asr`, `tts`, `embeddings`: a single functional probe on a bundled tiny
   fixture.
4. Write `probe.results` with pass/fail, latency, and the exact probe version.
5. A failing probe disables the capability for that model; the model stays visible with
   the failure reason.

**Probe results are machine-specific.** They are stored with the hardware fingerprint
(CPU model, GPU model, runtime version) so a copied database does not claim capability on
different hardware.

---

## 7. Hardware profiles and selection

Phase 02 produces a hardware profile (HARDWARE_DISCOVERY_CHECKLIST.md). The router uses
it to compute feasibility:

```text
required_vram(model, context_tokens) ≈
    model.vram_gb_est
  + kv_cache_gb(model, context_tokens)
  + runtime_overhead_gb(0.5..1.5)

fit =
  required_vram <= usable_vram * safety_margin(0.85)
```

| Profile | Example shape | Default route |
|---|---|---|
| `cpu_only` | no GPU, 16 GB RAM | small 3–8B quantised models, batch priority, strict timeouts |
| `consumer_gpu_8gb` | 8 GB VRAM | 7–8B Q4 models; one concurrent request |
| `consumer_gpu_12_16gb` | 12–16 GB VRAM | 8–14B Q4; one large or two small concurrent |
| `workstation_24gb_plus` | 24 GB+ VRAM | 14–32B Q4/Q5; parallel small models |
| `multi_gpu` | 2+ GPUs | vLLM tensor parallel (evaluated, not assumed) |

Feasibility is **estimated**, then **measured** by the benchmark panel. The UI must say
"estimated" until a measurement exists.

---

## 8. Scheduling

```mermaid
flowchart TB
    REQ["Infer request"] --> VAL["Validate: schema, capability,<br/>context budget, policy"]
    VAL -->|"invalid"| E1["400 / error code"]
    VAL --> OK["Candidate set:<br/>routes for capability and tier"]
    OK --> FEAS["Feasibility filter:<br/>enabled, licence ok, probe passed, fits VRAM"]
    FEAS -->|"empty"| E2["NO_CAPABLE_MODEL"]
    FEAS --> RANK["Rank: tier match, measured quality,<br/>latency, cache warmth"]
    RANK --> Q{"Capacity?"}
    Q -->|"gpu slot free"| RUN["Load if needed, run"]
    Q -->|"busy"| PRIO["Priority queue:<br/>interactive > normal > batch"]
    PRIO -->|"deadline usable"| RUN
    PRIO -->|"deadline exceeded"| E3["TIMEOUT / QUEUE_FULL"]
    RUN --> RES["Result + usage + timing"]
    RUN -->|"error, allow_fallback"| FB["Fallback model (once)"]
    FB --> RES
```

### 8.1 Queue rules

| Rule | Value |
|---|---|
| Priority classes | `interactive` (user waiting), `normal` (workflow), `batch` (benchmarks, re-index) |
| Preemption | Not supported in Phase 06. Batch yields by never taking a slot when interactive work is queued. |
| Fairness | Within a class, FIFO with per-task round-robin so one task cannot starve another |
| Starvation guard | A request older than 2× its class target latency is promoted one class |
| Queue depth | Configurable, default 64; overflow returns `QUEUE_FULL` immediately |
| Cancellation | Cooperative: the request is marked cancelled; the runtime is asked to stop; the slot frees when the runtime confirms |

### 8.2 Model lifecycle

| State | Meaning | Transition |
|---|---|---|
| `REGISTERED` | Known, not loaded | → `LOADING` on demand |
| `LOADING` | Runtime is loading weights | → `READY` or `LOAD_FAILED` |
| `READY` | Resident, can serve | → `IDLE` after keep-alive |
| `IDLE` | Loaded, no traffic | evicted when another model needs VRAM |
| `EVICTING` | Unloading | → `REGISTERED` |
| `DISABLED` | Operator disabled or licence blocked | manual |

Eviction policy: LRU by last use, never evict a model with in-flight requests. If the
needed model does not fit and nothing is evictable, return `NO_CAPABLE_MODEL` with a
detail that names the conflicting model and VRAM numbers.

---

## 9. Context management

1. **Budget.** `context_budget_tokens = min(model.context_window, request.constraints.context_budget_tokens)`.
2. **Reserve.** Always reserve `max_output_tokens` plus 5% for template overhead.
3. **Truncation policy** must be explicit per agent:
   - `head_tail` — keep the instruction and the first/last parts of the source.
   - `chunk_map_reduce` — split, summarise per chunk, combine. Used for long sources.
   - `reject` — return `CONTEXT_TOO_LONG`; the agent must chunk.
4. **Chunking** is deterministic: sentence-aware, overlap 10%, stable chunk IDs so
   evidence locations survive.
5. The router reports `context_truncated: true` and how many tokens were dropped. An agent
   that must not lose content uses `chunk_map_reduce`.
6. Long context is never silently cut. Silent truncation is a defect.

---

## 10. Timeouts, retries, fallbacks

| Situation | Behaviour |
|---|---|
| Request exceeds `deadline_ms` | `TIMEOUT`; slot freed; one retry allowed at the agent's discretion, not the router's |
| Runtime returns 500 | One retry on the same model with jittered backoff (max 2 s) |
| Runtime process died | Mark model `LOAD_FAILED`, restart runtime once, requeue the request once |
| JSON output fails schema | One "repair" call (schema + previous output + error), then `SCHEMA_INVALID_OUTPUT` |
| Primary model unavailable and `allow_fallback` | Try fallback once; record `fallback_used: true` |
| Fallback also fails | Return the first error with both attempts summarised |

Retries never duplicate side effects: `request_id` is idempotent inside the gateway for
60 seconds, so a client retry with the same ID returns the cached response.

---

## 11. Logging and privacy

**Inference log** (one row per request):

```text
id, request_id, task_id, wfe_id, agr_id
capability, model_id, runtime, model_digest
prompt_tokens, completion_tokens, timing
status, error_code, fallback_used, retry_count
prompt_hash (sha256 of serialised input), prompt_chars
output_hash, output_chars
created_at
```

Never stored: prompt text, output text, media bytes, filenames. Hash + length are enough
to correlate and debug without leaking content.

A **content capture mode** exists for debugging, off by default, with a visible banner and
a 30-minute auto-expiry. When on, captured content goes to an encrypted local debug file
and the UI shows a persistent "capture on" indicator. This is the only way content is ever
logged, and it is opt-in per session.

**Metrics:** per-model success rate, p50/p95 latency, tokens/second, queue wait, VRAM
high-water mark. Displayed in Model Management with the machine fingerprint and date.

---

## 12. Acceptance tests

| ID | Test | Pass condition |
|---|---|---|
| MR-01 | Import boundary | `import-linter` fails if any module outside the gateway imports `ollama`, `openai`, `httpx` runtime clients, or `llama_cpp` |
| MR-02 | No external egress | A test runs a full task with a network-blocking harness; zero outbound connections except an allowed URL fetch |
| MR-03 | Capability gate | An agent asking for `image_understanding` with no vision model gets `NO_CAPABLE_MODEL`, and the workflow marks the step, not the whole task, failed |
| MR-04 | Scheduler priority | With GPU slots = 1, an `interactive` request submitted after three `batch` requests is served first |
| MR-05 | Timeout | A deliberately slow model returns `TIMEOUT` within deadline + 500 ms and frees the slot |
| MR-06 | Fallback recorded | Primary failure with a usable fallback returns `ok` and `fallback_used: true` |
| MR-07 | Idempotent retry | Same `request_id` twice within 60 s returns the same response and runs the model once |
| MR-08 | Schema repair | A model returning invalid JSON triggers exactly one repair call, then a typed error |
| MR-09 | No content in logs | A canary string in the prompt never appears in any log file |
| MR-10 | Licence gate | A model with `licence_review: pending` cannot be selected in production mode |
| MR-11 | Eviction | Loading a second model evicts an idle one; an in-flight model is never evicted |
| MR-12 | Context truncation reported | A request over budget returns `context_truncated` with counts, or uses chunking, never silent loss |

---

## 13. Open questions

| ID | Question |
|---|---|
| Q-027 | Which runtime is primary? Ollama for management ease, llama.cpp for control, or both from day one? |
| Q-028 | Do we support concurrent runtimes at Phase 06, or one active runtime? |
| Q-029 | Is a benchmark suite per model shipped, or measured only on the user's machine? |
| Q-030 | What is the default keep-alive before eviction (5/10/30 minutes)? |
| Q-031 | Do we allow a user-supplied custom runtime adapter (plugin), and how is it sandboxed? |

---

## 14. Rules added by the research workstream

| ID | Rule | Reason |
|---|---|---|
| MR-13 | Every request carries an explicit context size; the runtime default is never used | Ollama defaults to 4096 and silently truncates `[V]` |
| MR-14 | A prompt that exceeds the window returns `context_exceeded`; silent truncation is forbidden | Evidence must not be lost without a record |
| MR-15 | The request log records runtime, model digest, quantisation and context size | Reproducibility |
| MR-16 | One model resident by default; a second load needs a queue slot | Memory safety on 16 GB machines |
| MR-17 | The embedding model is resident and is never evicted for a text model | Retrieval must always work |
| MR-18 | A job needing an unloaded model is queued, not failed | Community and vendor evidence agree |
| MR-19 | A warm-up request follows every model load | First-call load cost reported as ~1.5 min `[C]` |
| MR-20 | Quantisation is part of model identity; Q4 and Q8 are different registry entries | Different behaviour, same name otherwise |
| MR-21 | A model whose licence review is `pending` is refused outside development mode | Extends MR-10 to weight licences |

Runtime order is Ollama first, llama.cpp second. vLLM and TGI are rejected: no native
Windows, and TGI's repository is archived `[V]`. Details:
[LOCAL_AI_INFRASTRUCTURE_COMPARISON.md](LOCAL_AI_INFRASTRUCTURE_COMPARISON.md).

Model selection remains blocked on the hardware profile (Q-003) and the OS target (Q-004).

---

## 15. Chat and performance routing (added by the chatbot workstream)

The assistant is a router client like any other module. It has one capability (`chat`) and
one hard constraint: it must never delay a task that is already running.

| ID | Rule | Reason |
|---|---|---|
| MR-22 | Chat requests use the lowest interactive priority; a task step always wins a slot | A chat question must not stall a paid-for task |
| MR-23 | Chat requests use a small context (≤ 8k) and a small tier model by default | Latency and memory |
| MR-24 | A chat request may reuse the resident model; it may not evict a model a task needs | Avoid thrash and reload cost |
| MR-25 | If no chat model is resident and the queue is busy, the router returns `degraded` and the assistant falls back to retrieval only | Honest degradation |
| MR-26 | Prompt prefixes are laid out stable-first (system, feature table) and variable-last (question, timestamps) to allow prefix reuse | Prefill dominates short chat turns |
| MR-27 | The router records `first_token_ms`, `prefill_ms` and `decode_ms` per request in `router_event` | Performance observability |
| MR-28 | A conversation summary is generated by the small tier, never the reasoning tier | Cost control |

### 15.1 Keep-alive and warm state

| Situation | Keep-alive |
|---|---|
| Chat only, idle | 5 min, then unload |
| Task running | Extended to cover the expected task duration |
| Batch of tasks | Extended to cover the batch, capped by a memory check |
| User leaves the app | Reduced to the default |

The router reports actual unload times. No rule here assumes a load cost: load time is
measured per model on the target machine and stored in the registry entry.

### 15.2 Parallelism for chat

Chat and task work share one capacity model. The scheduler reserves at least one slot for
interactive work when a task is running, unless the machine cannot support it, in which
case the UI says interactive answers may be slower. This is a stated trade-off, not a
silent one.

Measurement method: [PERFORMANCE_BENCHMARKING_METHODOLOGY.md](PERFORMANCE_BENCHMARKING_METHODOLOGY.md).
