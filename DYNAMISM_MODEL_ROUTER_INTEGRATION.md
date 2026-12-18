# DYNAMISM — Model Router Integration

| Field | Value |
|---|---|
| Date | 2026-12-17 |
| Components | Model Gateway on 127.0.0.1:8100, API InferenceRouter, `models/registry.yaml` |
| Rule | Application services request capabilities from the router; agents never read weight paths |

## 1. Architecture

```
Web / Agents / Deliverables / RAG / Understanding
        │  (API InferenceRouter: capability requests)
        ▼
DYNAMISM API (127.0.0.1:8000)  ── HTTP loopback ──►  Model Gateway (127.0.0.1:8100)
                                                    ├─ ollama adapter  → Ollama 127.0.0.1:11434
                                                    ├─ transformers adapter → Moondream 2 / BGE reranker (local files)
                                                    └─ paddleocr adapter → .venv-paddle worker subprocess (CPU)
```

## 2. Registered capabilities and models

| Capability | Model | Adapter | Endpoint used |
|---|---|---|---|
| `chat`, `text_generation`, `reasoning`, `summarisation`, `classification`, `information_extraction`, `translation`, `long_context` | `mdl_qwen3_4b_instruct` | Ollama | `POST /v1/infer`, `/v1/infer/stream` |
| `embeddings` | `mdl_nomic_embed` | Ollama | `POST /v1/embed` |
| `vision` | `mdl_moondream2_2025_06_21` | Transformers | `POST /v1/infer` (capability `vision`); Phase 04 worker adapter remains for understanding |
| `reranking` | `mdl_bge_reranker_v2_m3` | Transformers | `POST /v1/rerank` |
| `ocr` | `mdl_paddleocr_ppocrv5` | PaddleOCR (isolated) | `POST /v1/ocr` (modes `ocr`, `structure`) |

## 3. Routing behaviour

- Registry-driven capability-to-model selection with model hint, exclusion list, fallback list and licence review gate.
- Installed/availability validation: each model must be present in its runtime and runtime health must be `ok`.
- Queue and priority: gateway scheduler limits concurrent execution to `max_concurrent: 1` (interactive deadline 90 s, normal 180 s, batch 600 s, queue depth 16).
- Timeout and cancellation: request deadlines; stream cancellation supported; API timeout `inference_timeout_seconds` = 120 s.
- Retry: gateway retries safe adapter errors once; agent runtime repairs one invalid schema attempt.
- Telemetry: `/v1/requests`, `/v1/metrics`, request log records request ID, capability, model ID, runtime, status, error code, queue/load/total times. Source prompt text is not logged by the API by default.
- Resource management:
  - Lazy loading in adapters.
  - Gateway `_evict_other_runtimes()` unloads other loaded runtimes (for example BGE reranker or Ollama models) before a heavy call so the 8 GB VRAM is not overcommitted.
  - `POST /v1/models/{model_id}/unload` exists for explicit unload; Ollama requests use default Ollama keep-alive.
  - Worker unloads Moondream 2 after each understanding job.

## 4. API client methods added

`apps/api/dynamism/models/client.py` and `router.py`:

- `rerank(query, documents, top_n)` → `POST /v1/rerank`
- `ocr(image_base64, filename, mode, lang)` → `POST /v1/ocr`

RAG service (`services/rag/service.py`) calls `router.embed` and `router.rerank`. Understanding (`services/understanding/paddle.py`) calls `router.ocr` for image OCR and scanned PDF pages with RapidOCR fallback.

## 5. Live verification observed

| Check | Result |
|---|---|
| Gateway `/health` | 5 models AVAILABLE; runtimes ollama/transformers/paddleocr ok |
| `POST /v1/rerank` | top result index 1, score 0.995652 (first call ~13 s cold start) |
| `POST /v1/ocr` text mode | "DYNAMISM OCR test 2026\nRevenue: 120 units" |
| `POST /v1/ocr` structure mode | PP-StructureV3 + PP-DocLayout, 1 block, 3 layout regions, no warnings |
| Gateway `/v1/embed` | 200, used by `/rag/index` with `embedding_model: mdl_nomic_embed` |
| `pytest tests/integration/test_gateway_router.py tests/integration/test_model_ecosystem.py` | 20 passed |
| RAG reranked search | `rerank_applied: true`, `rerank_model: mdl_bge_reranker_v2_m3`, score 0.977671 |
| RAG evaluation | precision 0.6667, recall 0.6667, MRR 0.6667, nDCG 0.6667, citation accuracy 1.0 (3 cases), mean latency 3153.35 ms |

## 6. Known gaps

- Whisper tiny.en, diarization ONNX models and the RapidOCR fallback are still worker-side adapters, not registered gateway capabilities. They are not visible as router models for `audio.transcribe` or fallback OCR.
- Reranker and PaddleOCR are not routed through `Audio/Video` deliverable workflows (audio/video renderers are blocked by missing TTS/FFmpeg).
- `mdl_paddleocr_ppocrv5` is the internal ID; the runtime reports PP-OCRv6 from PaddleOCR 3.8.0. The ID was kept to avoid a breaking registry rename.
