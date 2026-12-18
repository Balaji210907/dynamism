# DYNAMISM — Phase 06 Implementation Report

| Field | Value |
|---|---|
| Phase | 06 — Local Model Router and unified inference |
| Date | 2026-12-14 |
| Status | **COMPLETE** for the router, chat, structured output, streaming and embeddings. Two items are documented limits (§11) |
| Specification | `MODEL_ROUTER_SPECIFICATION.md`, `MODEL_ROUTER_FOUNDATION.md` |
| Runtime | Ollama 0.40.22 (loopback `127.0.0.1:11434`) |
| Models | `qwen3:4b-instruct-2507-q4_K_M` (chat), `nomic-embed-text` (embeddings) |

---

## 1. What was built

- A real Model Router inside the Phase 02 gateway process: registry, deterministic
  capability routing, bounded priority scheduling, retries, local fallback, schema
  validation, streaming and an inference log with hashes only.
- Three adapters: Ollama (real HTTP), Transformers (real, in-process, local files only),
  and a mock runtime that is refused outside tests.
- One central inference path for the application: `InferenceRouter` in the API. The
  assistant uses it, streams from it, and labels every answer with its provider.
- Model management: `GET /api/v1/models`, metrics, request history, enable/disable,
  unload, refresh; a model page that shows registry, runtime health, resources, metrics
  and the last requests.
- One installed runtime and two approved models, chosen from measured hardware. Nothing
  was downloaded without approval, and the wrong tag was removed.
- 199 automated tests, 8 of which run real local inference against the installed model.
- A measured benchmark: cold load, warm latency, time to first token, throughput and
  embedding latency.

No cloud inference path exists in the code. A test fails on any hosted-AI SDK import or
hosted endpoint string.

---

## 2. Why these choices

| Decision | Reason |
|---|---|
| Ollama, not llama.cpp or vLLM | Native Windows, HTTP API, model management, one process. vLLM has no native Windows. Q-027 answered |
| One chat model, 4B Q4_K_M | 8 GB VRAM; a 4B Q4 model plus 16k context fits with room for the desktop. Qwen3 Instruct 2507 returned correct chat and JSON |
| `nomic-embed-text` | 768-dim embeddings, Apache-2.0, 274 MB, needed by the retrieval architecture later; no vector index is built here |
| Register Moondream 2 | It is already on disk and served by the Transformers adapter, so the router can report it; Phase 04 keeps its worker-side use (ADR-042) |
| Keep concurrency at 1 | The GPU is the bottleneck; measured VRAM at full load leaves no room for two |
| No new database table | The inference log is JSONL beside the data directory, owned by the gateway. The API reads it over HTTP; no migration was needed |

ADR-044 records this.

---

## 3. Files

Created:

| File | Purpose |
|---|---|
| `services/model_gateway/registry.py` | YAML validation, states, enable/disable state file |
| `services/model_gateway/router.py` | Filters, ranking, retry, fallback, schema repair, logging |
| `services/model_gateway/scheduler.py` | Slot limit, priority queue, deadlines |
| `services/model_gateway/hardware.py` | CPU, RAM, GPU (`nvidia-smi`), disk snapshot |
| `services/model_gateway/metrics.py` | JSONL request log, p50/p95, content hashes |
| `services/model_gateway/schemas.py` | Request contracts and the JSON schema validator |
| `services/model_gateway/adapters/base.py` | Adapter contract and typed errors |
| `services/model_gateway/adapters/ollama.py` | Ollama adapter (loopback only) |
| `services/model_gateway/adapters/transformers_local.py` | In-process Transformers adapter |
| `services/model_gateway/adapters/mock.py` | Deterministic test runtime, refused outside tests |
| `apps/api/dynamism/services/models/router.py` | `InferenceRouter`, error mapping |
| `apps/web/components/models/model-admin.tsx` | Model page content |
| `benchmarks/run_router.py` | Measured latency, TTFT, throughput, embeddings |
| `tests/unit/test_router_registry.py` | 16 unit tests |
| `tests/integration/test_gateway_router.py` | 13 gateway tests |
| `tests/integration/test_api_router.py` | 6 API integration tests |
| `tests/security/test_router_security.py` | 6 security tests |
| `tests/e2e/test_router_local_inference.py` | 8 live inference tests |
| `docs/LOCAL_MODEL_ROUTER.md` | Architecture, contracts, security, limits |
| `docs/HARDWARE_AND_MODEL_INVENTORY.md` | Hardware, models, storage, download rules |
| `docs/PHASE_06_IMPLEMENTATION_REPORT.md` | This report |

Changed:

| File | Change |
|---|---|
| `services/model_gateway/app.py` | Rewritten: 12 endpoints, SSE stream, token gate, registry refresh |
| `apps/api/dynamism/services/models/client.py` | Typed gateway client: health, models, infer, stream, embed, metrics, admin |
| `apps/api/dynamism/api/v1/models.py` | Replaced Phase 02 stubs with the real model page and admin |
| `apps/api/dynamism/services/assistant/provider.py` | Added the router provider with streaming; mock kept and labelled |
| `apps/api/dynamism/services/assistant/service.py` | Split into begin/finish turn for streaming |
| `apps/api/dynamism/api/v1/assistant.py` | Real token streaming, `message.error`, provider endpoint |
| `apps/api/dynamism/config.py` | Default provider `router`, output-token and timeout settings |
| `apps/api/dynamism/errors.py` | `INFERENCE_TIMEOUT`, `INFERENCE_CANCELLED`, `SCHEMA_VALIDATION_FAILED` |
| `apps/api/dynamism/services/security/policy.py` | New action `model:admin` |
| `apps/web/lib/types.ts`, `lib/api.ts` | Router types and client calls |
| `apps/web/app/models/page.tsx` | Real model page |
| `apps/web/components/assistant-workspace.tsx` | Streaming replies, provider labels |
| `models/registry.yaml` | Three reviewed entries and hardware limits |
| `pyproject.toml` | Test path adds `.` so the gateway package is importable |
| `.env.example` | Router settings, default provider `router` |

Removed: the `qwen3:4b` model tag (the hybrid reasoning variant that returned empty
answers). No project file was deleted.

---

## 4. Dependencies and storage

No Python package was added. The gateway uses what the project already had: FastAPI,
uvicorn, httpx, PyYAML, psutil, jsonschema-free validation, and (for the Transformers
adapter) torch and transformers.

Added on the machine:

| Item | Size | Purpose |
|---|---|---|
| Ollama 0.40.22 | 3.4 GB (program) | Local runtime, approved by the user |
| `qwen3:4b-instruct-2507-q4_K_M` | 2.5 GB | Chat, structured output |
| `nomic-embed-text` | 274 MB | Embeddings |
| Removed: `qwen3:4b` | −2.5 GB | Replaced; kept disk usage flat |

`models/` stays at 3.8 GB (Phase 04 media models). Router models live in
`%USERPROFILE%\.ollama\models` (2.6 GB). Disk free after the work: about 662 GB. No
dataset, checkpoint or evaluation file was downloaded.

---

## 5. APIs

Gateway (loopback only): `/health`, `/v1/models`, `/v1/capabilities`, `/v1/route`,
`/v1/infer`, `/v1/infer/stream`, `/v1/embed`, `/v1/metrics`, `/v1/requests`,
`/v1/models/{id}/enabled`, `/v1/models/{id}/unload`, `/v1/refresh`.

API: `GET /api/v1/models`, `/models/capabilities`, `/models/metrics`,
`/models/requests`; `POST /models/{id}/enabled`, `/models/{id}/unload`,
`/models/refresh`; `GET /api/v1/assistant/providers`; the existing message and stream
endpoints now run on the router.

No new event type. Inference is a synchronous request with an idempotency key; the
gateway log is the record. Contracts: `API_AND_EVENT_CONTRACTS.md` §14.

---

## 6. Security results

| Control | Result | Evidence |
|---|---|---|
| Loopback runtime endpoint only | PASS | `OllamaAdapter` raises `ENDPOINT_NOT_ALLOWED` for three remote forms |
| Gateway binds loopback only | PASS | `app.main()` refuses a non-loopback host |
| No hosted-AI SDK or endpoint in the tree | PASS | Import and string scan test |
| Mock runtime cannot be used silently | PASS | Refused without the test flag; `is_mock` on every response |
| No prompt or output text in the log | PASS | Canary absent from JSONL, metrics and request history; hashes present |
| Model administration authorisation | PASS | `model:admin`; read-only principal gets 403 |
| Malformed payloads | PASS | 422 on missing fields, oversized message, unknown capability |
| Gateway token | PASS | 401 without a bearer token when set |
| Cross-project isolation | PASS | No new project-scoped data; inference requests carry an optional project id only for attribution |

The remaining disclosure engine is Phase 10, as the specification requires.

---

## 7. Tests

Full suite, one command:

```text
199 passed in about 3.5 min
```

Phase 06 tests:

| File | Tests | Covers |
|---|---|---|
| `tests/unit/test_router_registry.py` | 16 | Registry validation, licence gate, capability filter, context refusal, enable state, resource admission, scheduler priority/queue/cancel, schema validator |
| `tests/integration/test_gateway_router.py` | 13 | Health, inference, idempotency, JSON validation and repair, streaming, fallback, timeout, disabled model, 404, log privacy, token gate, embeddings, missing capability |
| `tests/integration/test_api_router.py` | 6 | API to live gateway over HTTP, assistant through the router, streaming turn stored, admin authorisation, metrics privacy, gateway-down 503 |
| `tests/security/test_router_security.py` | 6 | Remote endpoint refusal, loopback acceptance, no cloud path, loopback bind, mock refusal, malformed payloads, log content |
| `tests/e2e/test_router_local_inference.py` | 8 | **Real inference**: health, chat, JSON, streaming, embeddings, missing capability, disable/enable, assistant reply not mock |

The 8 live tests skip with an explicit reason when the model is not installed; they ran
here with the model present, and all passed.

Earlier existing tests were not weakened. `tests/e2e/test_full_journey.py` needed one
key (`registered_count`) that the new model page keeps for compatibility.

---

## 8. Performance (measured on this machine)

`bash: PYTHONPATH=apps/api:. .venv/Scripts/python.exe benchmarks/run_router.py`

Second run, models warm, RTX 5060 Laptop 8 GB, Qwen3 4B Instruct Q4_K_M, 9 requests:

| Metric | Value |
|---|---|
| Cold request (includes load) | 7.7 s |
| Warm p50 | 1,639 ms |
| Warm min | 819 ms |
| Completion throughput (median) | 16.5 tokens/s |
| Time to first token (stream) | 443 ms |
| Stream total for 21 tokens | 1,059 ms |
| Embeddings, 8 inputs (warm) | 1,699 ms total, 212 ms per input, 768 dims |
| Request failures | 0 of 9 |

First run of the same script: cold 8.6 s, p50 1,765 ms, 20.9 tokens/s, TTFT 417 ms,
embeddings 10.8 s for 8 inputs (cold model load).

These numbers describe one laptop; they are not a comparison with any other product.

Resource observations: with the Phase 04 vision model resident in the test process and
Qwen3 loaded, `nvidia-smi` reported 7,876 of 8,151 MiB used. The router therefore refuses
to load an unloaded model when less than 256 MiB VRAM is free, and keeps a loaded model
routable. Estimates are labelled estimates; the measured figure above is what the machine
did.

---

## 9. Acceptance gates

| Gate | Result |
|---|---|
| 1. Existing architecture respected | PASS — same gateway process, same API, same events |
| 2. Hardware discovery | PASS — `HARDWARE_AND_MODEL_INVENTORY.md` |
| 3. Model and storage inventory | PASS — same document, before and after |
| 4. Runtime strategy justified | PASS — Ollama, ADR-044 |
| 5. Model registry | PASS |
| 6. Adapters against a real runtime | PASS — Ollama; live tests |
| 7. Centralised inference API | PASS |
| 8. Capability routing | PASS — deterministic filters, rejected reasons |
| 9. Resource constraints | PASS (bounded) — VRAM floor, one slot, queue limit; estimates advisory |
| 10. Lifecycle management | PASS (delegated) — unload endpoint; Ollama owns load and keep-alive |
| 11. Streaming and cancellation | PASS — SSE, live stream test; cancellation by deadline and disconnect |
| 12. Failure handling and fallback | PASS — retry once, fallback once, typed errors |
| 13. Existing modules use the router | PASS for the assistant; vision stays in the worker (ADR-042) |
| 14. Chatbot integration | PASS — real reply viewed in the UI |
| 15. Embedding integration | PASS — endpoint and live test; no index |
| 16. No cloud inference | PASS |
| 17. Security and authorisation | PASS |
| 18. Real inference tests | PASS — 8 live tests |
| 19. Benchmarks executed | PASS — §8 |
| 20. Storage and dependency audit | PASS — §4 |
| 21. Existing functionality intact | PASS — full suite green |
| 22. Documentation and traceability | PASS |
| 23. No unnecessary additions | PASS — no package, table or dataset; one stray tag removed |
| 24. Gates passed or documented | PASS — §11 |

---

## 10. Scope audit

Added: 10 gateway modules, one API module, one API response module change, one web
component, one benchmark, four test modules, three documents.

Rejected during the phase: a database table for requests (the JSONL log is enough and the
gateway has no database), Redis/Kubernetes (one machine, one process), a vector store
(no retrieval requirement yet), a second runtime (llama.cpp), a prompt cache (no measured
need), batch inference (no measured need), a plugin adapter system (no requirement), and a
separate model-server process per model (Ollama already manages this).

---

## 11. Known limitations and deferred work

1. **One runtime.** Only Ollama is installed. `llama.cpp` is approved in ADR-011 and listed
   in `approved_adapters`, but no adapter for it exists. Without Ollama the router refuses
   to serve chat.
2. **Vision stays in the Phase 04 worker (ADR-042).** Moondream 2 is registered and the
   Transformers adapter can serve it, but Phase 04 keeps its own worker-side adapter. No
   image is sent through the gateway. Wiring it would mean moving a working pipeline; the
   phase rules forbid that without a demonstrated reason.
3. **OCR, ASR and reranking have no registered model.** A request for them returns
   `NO_CAPABLE_MODEL`. The worker's deterministic media pipelines are unchanged.
4. **Memory admission is a floor, not a scheduler.** The router refuses an unloaded model
   only when VRAM is nearly gone. It does not evict another model to make room; eviction is
   left to the runtime.
5. **No prompt cache or KV tuning.** Nothing measured justified it.
6. **Model page not exercised in a browser test.** It was opened and read in the running
   preview; the model list, resources, status chips and a real assistant reply were
   visible. No automated browser test exists (ADR-041).
7. **Queue and throughput measured with one client.** Concurrent load was not benchmarked
   because the GPU serves one request at a time.

---

## 12. How to run and verify

```powershell
cd dynamism
winget install --id Ollama.Ollama -e            # once
ollama pull qwen3:4b-instruct-2507-q4_K_M      # once
ollama pull nomic-embed-text                   # once

$env:PYTHONPATH = "apps/api"
.\.venv\Scripts\python.exe -m services.model_gateway.app    # terminal 1
.\scripts\dev.ps1                                            # API + web + worker (terminal 2)

# UI: http://127.0.0.1:3000/models  and  http://127.0.0.1:3000/assistant
# API: http://127.0.0.1:8000/api/docs

.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pytest tests/e2e/test_router_local_inference.py -q
$env:PYTHONPATH = "apps/api;."
.\.venv\Scripts\python.exe benchmarks/run_router.py
```

Expected: the model page shows `AVAILABLE` for the chat model; the assistant answers from
`local model` with `is_mock: false`; stopping the gateway makes both report `UNAVAILABLE`
and the assistant return 503.
