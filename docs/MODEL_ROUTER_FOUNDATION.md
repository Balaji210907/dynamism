# DYNAMISM — Model Router Foundation

| Field | Value |
|---|---|
| Document | MODEL_ROUTER_FOUNDATION.md |
| Phase | 02 (contracts), Phase 06 (inference) |
| Status | Contracts implemented in Phase 02. **Phase 06 replaced this shell**: models are registered and inference runs. Current state: [LOCAL_MODEL_ROUTER.md](LOCAL_MODEL_ROUTER.md) |

---

## 1. What exists now

| Component | Location | Behaviour |
|---|---|---|
| Gateway process | `services/model_gateway/app.py` | Health, model list, capabilities, route decision, honest refusal |
| Registry | `models/registry.yaml` | Authoritative list. **Empty** in Phase 02. |
| Routing policy | `models/routing.yaml` | Cloud forbidden, unregistered model forbidden, missing capability reported |
| API client | `apps/api/dynamism/services/models/client.py` | The only path from the API to the gateway |
| Health surface | `GET /api/v1/health/models`, `GET /api/v1/models` | Reports availability, not intent |

## 2. Gateway endpoints

| Method | Path | Behaviour |
|---|---|---|
| GET | `/health` | `status`, `runtime_status`, `registered_models`, `models` |
| GET | `/v1/models` | Registered models plus installed-but-unregistered names |
| GET | `/v1/capabilities` | Capability → model names |
| POST | `/v1/route` | First registered model for a capability, else 503 `CAPABILITY_UNAVAILABLE` |
| POST | `/v1/chat` | 503 when no chat model; 501 `NOT_IMPLEMENTED_IN_PHASE_02` when one exists |

`GET /health` returns `unavailable` in two distinct cases:

1. the runtime is unreachable (Ollama is not installed here);
2. the runtime is reachable but no model is registered.

Both are honest. Neither is reported as working.

## 3. Registry entry contract

```yaml
models:
  - id: mdl_example
    name: "model:tag"          # runtime identifier
    runtime: ollama            # approved adapter
    capabilities: [chat, summarise]
    context_window: 8192
    vram_mb_estimate: 5200
    licence: "reviewed: <reference>"
    status: registered         # only "registered" is routable
```

`models/registry.yaml` ships with `models: []`. A commented example shows the shape; it is
commented so it can never be mistaken for an available model.

## 4. Adapters

Phase 02 defines the adapter contract, not a runtime implementation:

```text
probe()        -> runtime reachable? which models are installed?
capabilities() -> what a model can do
generate()     -> not implemented until Phase 06
```

The primary approved adapter is Ollama; llama.cpp server is the second (ADR-011). No
module outside the gateway may import `ollama`, `llama_cpp`, `transformers`, `torch`,
`openai` or `anthropic`; a test enforces this.

## 5. Unavailability behaviour (verified)

| Situation | API result | UI result |
|---|---|---|
| Gateway not running | `/models` → `available: false` | Model page shows "Gateway unavailable" |
| Gateway up, no model | `/models` → `available: false`, detail says no model registered | Same, with the reason |
| Task needs inference | Not attempted in Phase 02 | Nothing pretends to run |
| Assistant | Deterministic mock, labelled `is_mock: true` | Amber "Mock provider — not AI" chip |

## 6. Usage accounting (interfaces only)

`ModelRegistryEntry` stores `status`, `context_window` and `vram_mb_estimate`. Token usage,
latency per model and queue class are Phase 06 additions. The metrics tables already exist
and accept a `model_id` in stage metadata, so Phase 06 does not need a schema change for
basic stage timing.

## 7. Not implemented in Phase 02

- Runtime invocation and streaming tokens.
- VRAM-aware scheduling and concurrency limits.
- Model download, verification and licence gating at runtime.
- Capability probes that produce a quality score.
- Fallback chains and per-model timeouts beyond the gateway request timeout.

## 8. Why no model was downloaded

Phase 01 requires hardware validation before a download, and the router requires a
reviewed licence. The machine has an 8 GB laptop GPU; the model class is not chosen. A
download now would prejudge Phase 06 and consume disk without a decision. The gateway
therefore reports the truth: no model.

## 9. Phase 06 entry checklist

1. Choose a runtime (Ollama recommended) and record the version.
2. Pick a model class with the 8 GB VRAM ceiling in mind.
3. Review the licence and record the result in OPEN_SOURCE_LICENCE_AUDIT.
4. Register the model with an honest capability list.
5. Add `generate()` to the adapter and keep the 503 path for missing capabilities.
6. Re-run the baseline with real inference and update PERFORMANCE_BASELINE.
