# DYNAMISM — Baseline Audit

| Field | Value |
|---|---|
| Date | 2026-12-16 |
| Audit scope | Repository `My Stuff Copy 7/dynamism`, local runtime, models, tests, conversions |
| Method | File inspection, code search, live API smoke against the local stack, existing test runs |

## 1. Repository state found

The repository is a 12-phase FastAPI + Next.js + SQLite + Ollama local application.
Important components found:

- API (`apps/api/dynamism`), worker (`worker.py`), model gateway (`services/model_gateway`).
- Ingestion (`services/ingestion`), understanding (`services/understanding`), CES (`services/ces`).
- Agents/skills (`agents/`, `skills/`, `services/agents`), orchestration (`services/orchestration`).
- Deliverables (`services/deliverables`), review/export (`services/review`, `api/v1/review.py`), security (`services/security`).
- 170 deliverable definitions in `catalog/outputs`, 13 templates, 19 renderer entries (13 operational before this work).
- Data, logs, blobs and a migrated SQLite database under `data/`.

The running processes on ports 8000/8100/3000 point to a different workspace copy
(`My Stuff Copy 6`). This audit and the changes were kept in the current workspace and
did not stop or alter those processes.

## 2. Requirement-to-implementation matrix (baseline findings)

| Requirement | Found implementation | Baseline status | Root cause found | Remediation |
|---|---|---|---|---|
| Local text model, embeddings, vision | Ollama `qwen3:4b-instruct-2507-q4_K_M`, `nomic-embed-text`; `models/vision/moondream2` | Working | — | Registered capabilities extended (`translation`, `long_context`) |
| Speech / diarization / OCR | Whisper tiny.en + diarization ONNX on disk; RapidOCR bundled | Working locally but outside gateway registry | Phase 04 adapters run in-process, not through Model Router | Documented as a remaining gap; model inventory records exact paths/licences |
| Deterministic file-format conversion (Operation A) | None | **Missing** | Deliverable engine only transforms content; no file-to-file conversion existed | New conversion engine, table, API, UI, tests |
| Content transformation (Operation B) | Deliverable pipeline + agents + renderers | Partly working | Live smoke produced outputs with `NO_EVIDENCE_AVAILABLE` and `AGENT_PARTIAL` when CES was never built | Auto-build CES when observations exist in transformation start |
| Deliverable catalogue coverage | 49 active definitions; 21 blocked; 100 defined but not selectable | **Incomplete** | 8 renderers deferred; 121 definitions left `draft` | 6 renderers implemented; 111 renderable definitions activated (160 ready, 10 blocked) |
| RAG / local retrieval index | No RAG module; embedding model note said "No vector index exists yet" | **Missing** | Never implemented in earlier phases | New local RAG service, tables, API, tests |
| CES evidence grounding | CES service and API exist with manual build | Working, but manual-only step caused empty evidence in transformations | Transformations did not build CES from existing observations | Auto-build hook added |
| Model Router | Central router + gateway with capability planning | Working | — | Capability list extended |
| Review / approval / export | Phase 11 implementation present | Working (targeted tests pass) | — | Unchanged |
| Frontend | Next.js app with 18 routes | Working build | No conversion screen | `/conversions` page + nav + API client |
| Automated tests | 418-test suite documented in Phase 12 | Regression subset re-run | Old tests asserted fixed deliverable counts | Updated count assertions; new tests added |

## 3. Live smoke baseline (before changes)

- Upload of a text source, task creation and start worked.
- A deliverable transformation for `writ.executive_brief` (pdf, docx, md) ran with the real local model and rendered valid files.
- Result status was `GENERATED_WITH_WARNINGS` with `NO_EVIDENCE_AVAILABLE`, `NO_PERMITTED_EVIDENCE`, `NO_VALIDATED_CITATIONS`, `EXECUTION_PARTIAL`, `AGENT_PARTIAL`, `SECURITY_GATE_INCOMPLETE:*`.
- Cause: the task had 0 CES evidence because understanding/CES are separate manual steps in the UI.
- `benchmarks/run_evaluation.py` (deterministic router) passed 25/25 scenarios as previously documented.

## 4. Authoritative output

The remediations delivered in this session are described in
`DYNAMISM_FINAL_ACCEPTANCE_REPORT.md`. Overall outcome: **PARTIALLY COMPLETE / BLOCKED**.
