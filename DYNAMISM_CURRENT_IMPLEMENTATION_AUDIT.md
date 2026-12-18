# DYNAMISM — Current Implementation Audit

| Field | Value |
|---|---|
| Date | 2026-12-17 |
| Scope | Repository, backend, frontend, database, model registry, Model Router, model files, pipeline, tests, prior docs |
| Method | Read code and prior reports; ran live API/gateway probes; ran focused tests; inspected the live SQLite database path and data directory |
| Rule | Status is based on observed behaviour, not on old completion reports |

## 1. Preservation baseline

- No existing model weights were deleted or overwritten.
- The existing database (`%LOCALAPPDATA%/Dynamism/dynamism.db`) and blob store were kept.
- Existing projects, tasks, transformations, benchmark results and prior reports were kept.
- The repository has no Git metadata (`git status` returned exit 128), so a branch checkpoint was not possible. Rollback is covered by `scripts/backup_restore.py` (consistent SQLite snapshot + blob store ZIP) and by retaining the changed file list in this document.
- No external AI inference API is called. All inference targets are loopback services.

## 2. Component classification

| Component | State | Evidence |
|---|---|---|
| Ingestion pipeline (files, URLs, text) | COMPLETE AND VERIFIED | Existing handlers; live uploads and ingestion jobs SUCCEEDED in this session |
| Conversion engine and renderers | COMPLETE AND VERIFIED (audio/video blocked) | Existing tests; 160 PRODUCTION_READY and 10 BLOCKED deliverables (blocked = TTS/FFmpeg) |
| Multimodal understanding (OCR, layout, vision, ASR, diarization) | PARTIALLY COMPLETE | PaddleOCR route added and live-tested; Moondream live-tested; Whisper/diarization stay worker-side adapters, not routed through the gateway |
| CES (claims/evidence) | COMPLETE AND VERIFIED | Transformation auto-built 11 evidence records from 11 observations; claims/citations validated |
| RAG (chunk, embed, search) | COMPLETE | Index + hybrid search live-tested with embeddings and reranking |
| RAG evaluation | COMPLETE | `POST /api/v1/rag/evaluate` returns real recall/precision/MRR/nDCG/citation accuracy/latency |
| Model Gateway / Model Router | COMPLETE AND VERIFIED | 5 registered models AVAILABLE; `/v1/infer`, `/v1/embed`, `/v1/rerank`, `/v1/ocr` live-tested |
| Model runtime management | COMPLETE | Lazy load, queue (max_concurrent 1), cross-runtime eviction, unload endpoint, worker vision unload after jobs |
| Deliverable engine (generation, validation, rendering) | COMPLETE AND VERIFIED | Live technical report: validation checks all passed; PDF and DOCX generated |
| Review / approval / export | COMPLETE AND VERIFIED | Live review approval returned APPROVED bound to content hash; export EXPORT_READY with valid ZIP |
| Security (policy, classification, disclosure, audit) | COMPLETE AND VERIFIED | Live security outcome NEEDS_REVIEW, release not blocked; INTERNAL/TECHNICAL_TEAM ALLOW; audit events recorded |
| Agent framework (single agents, skills) | COMPLETE AND VERIFIED | Existing tests; live agent tasks succeeded inside workflows |
| Multi-agent orchestrator | PARTIALLY COMPLETE | Live workflow: 3 of 5 tasks SUCCEEDED, 1 FAILED (schema validation), 1 BLOCKED by dependency; see test report |
| Assistant (Ask DYNAMISM) | COMPLETE AND VERIFIED | Prior live browser test; unchanged |
| Model Hub / Runtime / Router UI | COMPLETE | Reads live `/api/v1/models` and gateway status; includes new models from registry |
| Evaluations and Access UI | COMPLETE (API-backed) | New `/evaluations` endpoint + security principals endpoint wired in web; TypeScript and production build passed |
| TTS / audio and video rendering | BLOCKED BY DEPENDENCY | TTS model and FFmpeg are not installed |
| Whisper / diarization gateway routing | NOT IMPLEMENTED | Remain understanding adapters in the worker; documented gap |
| Image generation/editing | NOT IMPLEMENTED | Out of approved deliverable scope |

## 3. Four-workspace gap matrix (start of mission)

| Workspace | Initial status | Main gaps found | Work done in this mission |
|---|---|---|---|
| Workspace | PARTIALLY IMPLEMENTED | Result editor/task detail not exercised interactively; no live evidence/citation report run; approval could not complete for public audience | Live PDF → technical report run with evidence/citations, review approval, export ZIP; existing editor/versioning APIs retained. See `DYNAMISM_WORKSPACE_COMPLETION_REPORT.md` |
| Intelligence | PARTIALLY IMPLEMENTED | No reranking model; playground had no rerank control; evaluation endpoint absent; evaluation page was a gap notice | BGE reranker installed and routed; RAG search reranks; real `/rag/evaluate` implemented; playground has rerank toggle and score display; evaluation UI runs real cases |
| AI Studio | PARTIALLY IMPLEMENTED | Existing consoles were only compiled/smoke-loaded; orchestrator live reliability on this small model not re-verified | Existing agents, skills, orchestrator APIs preserved; live workflow run performed, one governance task schema failure fixed by raising its output-token limit (re-test in end-to-end report) |
| Control Center | PARTIALLY IMPLEMENTED | Evaluations page was a gap notice; access page was read-only without a principals API | Added `GET /security/principals` and `GET /evaluations` (stored benchmark runs); wired Access and Evaluations pages; review/approval/export live-tested through API |

## 4. Changes made in this mission

### Model and runtime

- `models/registry.yaml`: added `mdl_bge_reranker_v2_m3` and `mdl_paddleocr_ppocrv5`; approved adapter `paddleocr`.
- `services/model_gateway/adapters/transformers_local.py`: reranking support; `loaded()` listing.
- `services/model_gateway/adapters/paddleocr.py`: isolated subprocess adapter for PaddleOCR.
- `services/model_gateway/router.py`: `rerank()` and `ocr()` endpoints, request logging, cross-runtime VRAM eviction before heavy calls.
- `services/model_gateway/schemas.py`, `app.py`: `RerankRequest`, `OcrRequest`, `/v1/rerank`, `/v1/ocr`.
- `services/model_gateway/adapters/ollama.py`: unchanged; used existing embed/chat/unload.
- `scripts/paddle_ocr_worker.py`: PaddleOCR worker (health, ocr, structure).
- `.venv-paddle/`: isolated Python environment (PaddleOCR 3.8.0, PaddlePaddle 3.3.1, PaddleX 3.8.0).
- `models/rerank/bge-reranker-v2-m3/`: new reranker weights.
- `models/paddleocr/`: PaddleOCR / PP-StructureV3 cached models.

### API and services

- `apps/api/dynamism/services/understanding/paddle.py`: shared PaddleOCR helper through the Model Router.
- `apps/api/dynamism/services/understanding/image.py`, `pdf_pages.py`: prefer PaddleOCR via router, fall back to RapidOCR.
- `apps/api/dynamism/services/understanding/vision.py`: `unload()` to free GPU after a worker job.
- `apps/api/dynamism/models/client.py`, `models/router.py`: `rerank()` and `ocr()` calls.
- `apps/api/dynamism/services/rag/service.py`: cross-encoder rerank in search; `evaluate()`; index transaction fix (embedding call no longer runs while a SQLite write lock is held).
- `apps/api/dynamism/api/v1/rag.py`: `/rag/evaluate`, `rerank` flag.
- `apps/api/dynamism/api/v1/security.py`: `GET /security/principals`.
- `apps/api/dynamism/api/v1/evaluations.py` (new), `main.py`: stored benchmark summaries.
- `apps/api/dynamism/db/session.py`: `busy_timeout` 5000 → 15000 ms.
- `apps/api/dynamism/worker.py`: heartbeat no longer dies on a busy SQLite write; unload vision model after each job.
- `agents/governance.evidence_review.yaml`: output token limit 700 → 1600 to fit its JSON schema.

### Web

- `apps/web/lib/api.ts`: `ragEvaluate`, `securityPrincipals`, `evaluations`, rerank flag.
- `apps/web/components/intelligence/intelligence-pages.tsx`: playground rerank checkbox/scores; Knowledge Evaluation page runs real evaluation.
- `apps/web/components/control/control-pages.tsx`: Access page principals table; Evaluations page shows stored runs.

### Verification scripts and tests

- `scripts/verify_model_ecosystem.py`: live OCR + RAG + control-center verification.
- `scripts/verify_live_workflows.py`: live scanned PDF → technical report → review → export + multi-agent workflow.
- `tests/integration/test_model_ecosystem.py`: 6 tests.
- Checks passed during this mission: `npx tsc --noEmit` exit 0; `npm run build` exit 0; `pytest tests/integration/test_gateway_router.py tests/integration/test_model_ecosystem.py` 20 passed; earlier `test_conversions_and_rag.py + test_gateway_router.py` 21 passed.

## 5. Rollback procedure

1. Stop services (`scripts/stop-prod.sh` or stop the tracked PIDs in `.run/`).
2. Restore data from the latest backup if needed:
   `python scripts/backup_restore.py restore --backup <backup.zip> --target %LOCALAPPDATA%/Dynamism`
3. To revert this mission, remove the two registry entries and adapter `paddleocr` from `models/registry.yaml`, revert the listed files, and optionally delete `.venv-paddle`, `models/paddleocr`, `models/rerank/bge-reranker-v2-m3` (only those new weights were added by this mission; existing weights were not changed).
