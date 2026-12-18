# DYNAMISM — Workflow Integration Report

| Field | Value |
|---|---|
| Date | 2026-12-16 |
| Scope | End-to-end workflow, RAG, CES, API, frontend |

## 1. End-to-end user workflow (current state)

1. Project create/select — working (`POST /projects`).
2. Upload / URL / text input — working (`POST /uploads`, task inputs, ingestion).
3. Validation and extraction — working (ingestion pipeline, per-source status).
4. Understanding (OCR/VLM/ASR/document structure) — working, started by explicit action
   (`POST /tasks/{id}/understand`), queued to the worker.
5. CES build — working (`POST /tasks/{id}/ces/build`); **now also auto-runs inside
   transformation creation when observations exist but CES is empty**.
6. Deliverable selection and configuration — working; 160 selectable definitions.
7. Orchestrator/agents generate structured content through the Model Router — working.
8. Deterministic render and artifact validation — working for 19 renderer entries.
9. Review, approval bound to content hash, secure export/download — existing Phase 11
   flow, tests pass.
10. File-format conversion — **new** `/conversions` page + API; upload/text → targets →
    validated record → download.
11. Local RAG — **new** index/search API over extracted segments with structure-aware
    locators.

## 2. New integration points added

- New tables `conversion_record` and `rag_chunk` (migration `a1b2c3d4e5f6`, revising
  `e9f0a1b2c3d4`). Migration up/down/up verified by `test_migrations.py`.
- Routers registered in `apps/api/dynamism/main.py`: `/api/v1/conversions/*`,
  `/api/v1/rag/*`.
- `create_transformation` now calls `ces_service.build_task_ces` when a task has
  observations and zero evidence, idempotently.
- Frontend navigation adds **Conversions**; new page `/conversions` with file/text input,
  format selection, result validation and download. `catalog/ui/routes.yaml` and
  `features.yaml` updated. Typecheck and production build pass.
- Model registry gains `translation` and `long_context` capabilities for qwen3 4B.

## 3. RAG implementation details

- `services/rag/service.py`: indexes extracted segments into ≤900-character chunks,
  preserving page, slide, sheet, row and section-path locators.
- Embeddings come only from the local router (`/v1/embed` → nomic-embed-text). When the
  gateway is unavailable the service returns `retrieval_mode: "keyword"`,
  `embedding_used: false` and the error string; it never invents vectors.
- Hybrid search fuses normalised BM25 and cosine similarity with a deterministic phrase
  bonus; results carry source citations and locators.
- Product-knowledge scope searches `docs/*.md` headings/paragraphs locally.
- Permissions: project and task scope enforced by the policy enforcer before retrieval;
  chunks never cross projects.

## 4. Remaining integration limits

- RAG results are not yet injected into the deliverable agent's citation set. CES remains
  the citation authority for generated deliverables; RAG is available as a retrieval API
  for future agent/tool integration.
- Understanding and CES remain explicit actions in the normal UI; they are not queued
  automatically at ingestion completion. The transformation hook closes the CES gap only
  when observations already exist.
- ASR, diarization and OCR perception adapters still do not run through the Model Router.
- The conversions page was not opened in a browser in this session (typecheck and
  production build only).
