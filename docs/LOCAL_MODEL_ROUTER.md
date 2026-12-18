# DYNAMISM — Local Model Router (Phase 06)

| Field | Value |
|---|---|
| Status | Implemented |
| Phase | 06 |
| Gateway process | `services/model_gateway/` on `127.0.0.1:8100` |
| Registry | `models/registry.yaml` |
| API client | `apps/api/dynamism/services/models/` |
| Related | `MODEL_ROUTER_SPECIFICATION.md`, ADR-004, ADR-011, ADR-042, ADR-044 |

---

## 1. What the router is

One process owns every local model call. Application modules ask for a capability, not a
model name. The router filters the registry by what is enabled, licence-reviewed, installed
and able to hold the prompt, ranks the rest, admits the request through a bounded queue,
runs it, validates structured output, and records metadata.

No other module opens a model runtime. A security test fails if any other file imports a
runtime client or names a hosted AI endpoint.

```mermaid
flowchart LR
    U["API modules<br/>assistant, future agents"] --> C["InferenceRouter<br/>apps/api .../services/models"]
    C -->|"HTTP 127.0.0.1:8100"| G["Model Gateway"]
    subgraph GW["services/model_gateway"]
        G --> REG["Registry<br/>models/registry.yaml"]
        G --> H["Hardware + resources"]
        G --> S["Scheduler<br/>priority + queue limit"]
        G --> RT["Router<br/>filters, ranking, fallback"]
        RT --> A1["Ollama adapter"]
        RT --> A2["Transformers adapter"]
        RT --> A3["Mock adapter<br/>tests only"]
        RT --> L["Request log<br/>hashes + timings"]
    end
    A1 -->|"loopback only"| O["Ollama 127.0.0.1:11434"]
    A2 --> M["Local model directory"]
```

## 2. Files

| File | Role |
|---|---|
| `services/model_gateway/app.py` | Gateway endpoints, SSE stream, token gate |
| `services/model_gateway/router.py` | Candidate filters, ranking, retries, fallback, schema repair |
| `services/model_gateway/registry.py` | YAML validation, states, enable/disable overrides |
| `services/model_gateway/scheduler.py` | Concurrency slots, priority queue, deadlines |
| `services/model_gateway/hardware.py` | RAM, CPU, GPU and disk snapshot |
| `services/model_gateway/metrics.py` | Request log with hashes, p50/p95 |
| `services/model_gateway/schemas.py` | Request models and the JSON schema validator |
| `services/model_gateway/adapters/base.py` | Adapter contract |
| `services/model_gateway/adapters/ollama.py` | Ollama HTTP adapter |
| `services/model_gateway/adapters/transformers_local.py` | In-process Transformers adapter |
| `services/model_gateway/adapters/mock.py` | Deterministic test runtime, refused outside tests |
| `apps/api/dynamism/services/models/client.py` | Typed gateway client |
| `apps/api/dynamism/services/models/router.py` | `InferenceRouter`, error mapping |
| `apps/api/dynamism/api/v1/models.py` | Model page, metrics, enable/disable, unload |

## 3. Registry contract

`models/registry.yaml` is the only list of approved models. Validation runs at gateway
start: a broken registry stops the process instead of producing a wrong route.

| Group | Fields |
|---|---|
| Identity | `id` (`mdl_` prefix), `name`, `runtime`, `runtime_ref`, `family`, `source` |
| Capability | `capabilities`, `modalities`, `context_window`, `max_output_default` |
| Governance | `licence`, `licence_review` (`done`, `pending`, `rejected`), `enabled` |
| Resources | `vram_gb_est`, `ram_gb_est`, `disk_gb` |
| Notes | `notes` (why the model is registered) |

Rules:

- A runtime must appear in `runtime.approved_adapters`; a capability must be known.
- `licence_review: rejected` is never routable. `pending` is refused unless
  `DYNAMISM_ROUTER_DEV_MODE=1`, which is for development only.
- Enable/disable is stored in `<data dir>/router_state.json`, so a reviewed YAML is not
  edited by a click.
- A model listed but absent from its runtime is reported `UNAVAILABLE`. The router never
  downloads it.

## 4. Model states

| State | Meaning |
|---|---|
| `AVAILABLE` | Enabled, approved, installed, runtime healthy, no active request |
| `BUSY` | Available and serving at least one request |
| `UNAVAILABLE` | Runtime down, or the model is not installed |
| `DISABLED` | Turned off by the local operator |
| `LOADING`, `READY`, `DEGRADED`, `FAILED` | Reserved for adapters that report load state |

The registry file cannot claim `READY`. Only a runtime answer produces availability.

## 5. Capabilities

`chat`, `text_generation`, `reasoning`, `summarisation`, `classification`,
`information_extraction`, `embeddings`, `vision`, `asr`, `ocr`, `reranking`.

Phase 06 registers `chat`, `text_generation`, `reasoning`, `summarisation`,
`classification`, `information_extraction` (Qwen3), `embeddings` (Nomic) and `vision`
(Moondream 2, see limitation 2). OCR, ASR and reranking have no registered model, so a
request for them returns `NO_CAPABLE_MODEL`.

## 6. Request contract

```jsonc
POST /v1/infer
{
  "request_id": "inf_01M9...",      // idempotency key, 60 s window
  "capability": "chat",
  "priority": "interactive",        // interactive | normal | batch
  "messages": [{"role": "user", "content": "..."}],
  "response_format": {"type": "json", "schema": {"type": "object"}},
  "constraints": {"max_output_tokens": 512, "temperature": 0.2, "deadline_ms": 60000},
  "routing": {"model_hint": null, "allow_fallback": true, "exclude_models": []},
  "project_id": "prj_...", "task_id": "tsk_...", "conversation_id": "cnv_..."
}
```

Response:

```jsonc
{
  "request_id": "inf_...",
  "status": "ok",
  "output": {"content": "...", "parsed": null, "format": "text"},
  "model": {"id": "mdl_qwen3_4b_instruct", "name": "qwen3:4b-instruct-2507-q4_K_M",
            "runtime": "ollama", "version_digest": "qwen3:4b-instruct-2507-q4_K_M",
            "is_mock": false},
  "usage": {"prompt_tokens": 42, "completion_tokens": 18},
  "timing": {"queue_ms": 0.4, "first_token_ms": 210.0, "total_ms": 1450.0},
  "fallback_used": false,
  "warnings": []
}
```

| Endpoint | Purpose |
|---|---|
| `GET /health` | Status, runtimes, models, resources, queue |
| `GET /v1/models` | Registry entries with state, installed-but-unregistered list |
| `GET /v1/capabilities` | Capability to model ids |
| `POST /v1/route` | Deterministic decision plus rejected reasons |
| `POST /v1/infer` | One completion |
| `POST /v1/infer/stream` | SSE: `token`, `done`, `error` |
| `POST /v1/embed` | Embeddings with dimension check |
| `GET /v1/metrics` | Per-model counts, success rate, p50/p95, scheduler |
| `GET /v1/requests` | Last request metadata (hashes only) |
| `POST /v1/models/{id}/enabled` | Enable or disable |
| `POST /v1/models/{id}/unload` | Unload where the runtime supports it |
| `POST /v1/refresh` | Re-read the registry |

Error codes: `NO_CAPABLE_MODEL`, `MODEL_NOT_INSTALLED`, `POLICY_BLOCKED`,
`CONTEXT_TOO_LONG`, `TIMEOUT`, `CANCELLED`, `QUEUE_FULL`, `RUNTIME_ERROR`,
`SCHEMA_INVALID_OUTPUT`, `UNSUPPORTED_OPERATION`, `ENDPOINT_NOT_ALLOWED`, `MOCK_REFUSED`.

The API maps these to problem details: 503 `CAPABILITY_UNAVAILABLE` or
`MODEL_UNAVAILABLE`, 504 `INFERENCE_TIMEOUT`, 422 `SCHEMA_VALIDATION_FAILED`, 429
`RATE_LIMITED`, 403 `FORBIDDEN`.

## 7. Selection and scheduling

Filters, in order: excluded by request → capability not declared → disabled → licence
rejected or pending → no adapter → runtime unhealthy → not installed → prompt does not fit
the window (75% ceiling, never truncated) → insufficient VRAM/RAM estimate. Surviving
models keep registry order, with an explicit `model_hint` first. Every rejected model keeps
its reason in the response.

The scheduler allows `limits.max_concurrent` requests (1 on this machine) and at most
`limits.queue_depth` waiters. Priority is `interactive` > `normal` > `batch`; a waiter that
passes its deadline leaves the queue with `TIMEOUT`; a full queue returns `QUEUE_FULL`
immediately. There is no pre-emption.

Lifecycle: Ollama loads on first use and keeps a model warm for its own keep-alive; the
transformers adapter holds one model and unloads the previous one on a swap. No model is
kept resident that the hardware cannot hold.

## 8. Structured output

If a caller declares `response_format.schema`, the router parses the JSON, strips a fenced
block, and validates types, `required`, `properties`, `items`, `enum` and
`additionalProperties`. One repair call is allowed with the schema and the error. If the
repair also fails, the router returns `SCHEMA_INVALID_OUTPUT`; no partial object is returned.

## 9. Privacy and security

- The Ollama adapter refuses any endpoint that is not `127.0.0.1`, `localhost` or `::1`.
  The gateway also refuses to bind a non-loopback host.
- No OpenAI, Anthropic or Google SDK exists in the tree; a test fails on any such import or
  hosted endpoint string.
- The gateway token (`DYNAMISM_GATEWAY_TOKEN`) is optional for a single-user install and
  enforced when set.
- The request log stores `prompt_sha256`, `prompt_chars`, `output_sha256`, tokens and
  timings. No prompt, output, filename or document text is written.
- Model administration needs the new policy action `model:admin`; reading needs
  `model:read` and `metrics:read`.
- The mock runtime is refused unless `DYNAMISM_ALLOW_MOCK_ADAPTER=1`, and every response
  carries `is_mock: true`.

## 10. Assistant integration

`DYNAMISM_ASSISTANT_PROVIDER=router` (default) sends chat through `InferenceRouter` with
the closed route/feature registries as the only product facts. Replies stream over the
existing `message.start` / `message.delta` / `message.done` SSE contract. `is_mock` is
false only when a real runtime answered. With no usable model the request is a clear 503,
never a fabricated answer.

## 11. Measured performance

See `PHASE_06_IMPLEMENTATION_REPORT.md` §8 for numbers on this machine and the exact
command. Percentiles are reported only when at least five samples exist.

## 12. Known limits at this checkpoint

1. One runtime (Ollama) serves text and embeddings; llama.cpp is an approved adapter in the
   registry but has no implementation, because one runtime covers every requirement.
2. The vision-language model is registered and the transformers adapter can serve it, but
   Phase 04 keeps its worker-side adapter (ADR-042). No image is sent through the gateway yet.
3. OCR, ASR and reranking route to nothing. The worker's deterministic media pipelines stay
   where they are.
4. No prompt cache, no KV-cache reuse tuning, no batch inference. Nothing measured yet
   justifies them.
5. Concurrency is one request. That matches 8 GB VRAM; a larger machine would raise
   `limits.max_concurrent`.
