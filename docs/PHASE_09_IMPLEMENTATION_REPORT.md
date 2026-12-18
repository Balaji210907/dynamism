# DYNAMISM — Phase 09 Implementation Report

| Field | Value |
|---|---|
| Phase | 09 — Universal Content Transformation Engine |
| Date | 2026-12-15 |
| Status | **COMPLETE** — catalogue, pipeline, renderers, validation, storage, API, chatbot route, UI, tests, benchmark and documentation pass. Full Python suite: 339 passed. The new UI was built and typechecked but not opened in a browser in this session (see §12). |
| Specification | `PHASE_ROADMAP.md` Phase 09, `DELIVERABLE_CATALOGUE_SPECIFICATION.md` §5, `API_AND_EVENT_CONTRACTS.md` |
| Runtime | Existing FastAPI app, SQLite (WAL, write lock), Phase 03–08 services, Model Router, agent runtime and orchestrator |
| Baseline | 3 new tables (`transformation_request`, `transformation_output`, `artifact`), reuses `deliverable` and `deliverable_version`, 1 migration `f6a3b4c5d7e8` |

---

## 1. Overall result

Phase 09 turns task sources into real deliverable files through one pipeline. The catalogue
is generated from the specification and holds 170 deliverable definitions in 12 families
with 13 templates. Capability state is computed from real renderers, so the system never
offers a format it cannot produce:

| Capability state | Count | Meaning |
|---|---:|---|
| `PRODUCTION_READY` | 49 | Active definition and all declared formats have an operational renderer; selectable |
| `DEFINED` | 100 | Active definition, but at least one declared format has no operational renderer yet; shown, not selectable |
| `BLOCKED` | 21 | Requires a deferred renderer (audio, video, subtitle, archive, STIX, SQL, notebook, script); shown with a blocked reason, not selectable |

Operational renderers: 13, covering 15 formats: `md`, `txt`, `html`, `json`, `yaml`, `csv`,
`xlsx`, `xml`, `pdf`, `docx`, `pptx`, `svg`, `png`, `jpg`, `jpeg`. Eight renderer entries
are deferred to Phase 11: `wav_mp3`, `mp4`, `srt_vtt`, `archive_zip`, `stix`, `sql`,
`notebook`, `code_script`.

A request selects deliverable definitions and formats (or names them in natural
language). The backend validates the request, resolves sources through Phase 03/04 data,
builds one backend-owned task per deliverable and runs it through the existing Phase 08
orchestrator, Phase 07 runtime and Phase 06 Model Router with the registered agent
`content.deliverable_generation`. After the workflow ends, the service validates the
structured content deterministically, renders each requested format, reopens and validates
each file, stores a content version and the artefact bytes locally, and records artefact
metadata. Each output is isolated: one failure never removes another output.

Generation is not approval. Human review and export stay in Phase 10/11.

---

## 2. Catalogue and registry

- Generator: `scripts/build_deliverable_catalogue.py` parses
  `docs/DELIVERABLE_CATALOGUE_SPECIFICATION.md` §5 and writes 170 YAML definitions to
  `catalog/outputs/`, 170 JSON schemas to `schemas/deliverables/`, and `catalog/templates.yaml`
  (13 templates).
- Registry: `services/deliverables/registry.py` loads definitions and schemas, reports
  `load_errors`, resolves natural language (explicit ids, exact names, aliases), and
  exposes `counts()`, `filter()`, `get()`, `resolve_from_text()`.
- `content_schema_document` is exposed by `GET /deliverables/{id}`.
- Unit tests: `tests/unit/test_deliverables_registry.py` (12 tests) cover 170 unique ids,
  12 families, 13 templates, capability states, invalid definitions, deprecated items,
  content validation and renderer metadata.

---

## 3. Pipeline

1. **Request validation** — `normalize_config` checks audience, tone, language, detail
   level, objective and style against closed lists. Only `en` is operational.
2. **Source resolution** — counts Phase 03 ingestion rows and active Phase 04/05 evidence
   for the task; fails with `VALIDATION_FAILED` when the task has no source material.
3. **Deliverable and format resolution** — rejects unknown ids (404), blocked or defined
   definitions (422 with the state and reason), undeclared formats, missing renderers,
   template/objective/style mismatches and audience mismatches.
4. **Planning and execution** — `service.create_transformation` creates the request, one
   `transformation_output` row per deliverable and one Phase 08 workflow task per
   deliverable via `extra_constraints.deliverable_tasks`. The planner validates the plan
   with the existing closed validator and sets `planner_mode="transformation"`. Requests
   with more than three model tasks return `AWAITING_APPROVAL`; `POST
   /transformations/{id}/approve` releases them. A monitor thread observes the workflow
   terminal state and calls `finalize_request`.
5. **Content validation** — `services/deliverables/content.py` checks schema, required
   sections, block shapes, evidence linkage against the permitted evidence set, number
   preservation against cited evidence text, requested language, duplicates and section
   contract. It never calls a model.
6. **Rendering** — `services/deliverables/renderers.py` maps structured content to bytes
   by format. Renderers do not read the database or write files.
7. **Artefact validation** — each renderer reopens the rendered bytes (pypdf,
   python-docx, python-pptx, openpyxl, Pillow, XML/JSON/YAML parsers or text checks) and
   reports a validation result.
8. **Persistence** — validated content is stored in `deliverable`/`deliverable_version`
   with a canonical SHA-256 hash; file bytes go to the existing content-addressed
   `LocalFileStore`; an `artifact` row stores format, renderer id/version, template id,
   size, hash, validation, `is_mock` and storage reference.
9. **Presentation** — API returns request status, per-output status, validation checks,
   renderer failures, warnings, timings, source references, timeline, events, previews
   and download links.

Outcome rules: a single output with some formats failed is `PARTIALLY_GENERATED` and its
request is `GENERATED_WITH_WARNINGS`; if some outputs fail and others succeed the request
is `PARTIALLY_GENERATED`; if all fail it is `FAILED`; warnings accumulate as codes such
as `RENDER_FAILED:pdf` and `MOCK_RUNTIME_USED`.

Approval policy: in transformation mode, the confidential evidence grant alone does not
require approval (the plan shows one task per deliverable). The model task limit (more
than three deliverables) and the agent's own approval requirement still apply.

---

## 4. New agent, skill and permissions

- Agent `agents/content.deliverable_generation.yaml`: returns structured content only;
  required skills `evidence.retrieval`, `deliverable.composition`, `citation.attach`;
  tools `evidence.list`, `claims.list`; allowed classifications `PUBLIC`, `INTERNAL`,
  `CONFIDENTIAL`; `human_approval_required: false`; output schema strict.
- Skill `skills/deliverable-composition/` (`deliverable.composition`).
- Actions `DELIVERABLE_READ` and `DELIVERABLE_WRITE` in `services/security/policy.py`.
- Event types `transformation.created`, `transformation.status`,
  `transformation.output.completed`, `transformation.artifact.created`,
  `transformation.completed`.
- All routes enforce policy and project scope; artefact bytes are verified against the
  stored SHA-256 on every read.

---

## 5. API surface

| Method and path | Purpose |
|---|---|
| `GET /deliverables` | Catalogue list with filters (`family`, `state`, `search`, `selectable`) and counts |
| `GET /deliverables/meta` | Options, templates, renderers and counts |
| `GET /deliverables/{id}` | One definition with `content_schema_document` |
| `GET /deliverables/versions/{version_id}` | Stored validated content version |
| `GET /deliverables/{deliverable_id}/versions` | Versions for a definition (project-scoped) |
| `GET /renderers` | Renderer registry with status |
| `POST /transformations` | Create a transformation (idempotency key supported) |
| `GET /transformations` | List transformations |
| `GET /transformations/{id}` | Request, outputs, artifacts, timings, timeline, source refs |
| `POST /transformations/{id}/approve` | Approve an `AWAITING_APPROVAL` request |
| `POST /transformations/{id}/cancel` | Cancel an active request |
| `GET /transformations/{id}/events` | Transformation events |
| `GET /transformations/{id}/artifacts` | Artifacts for the request |
| `GET /artifacts` | Artefact list (filters: project, task, transformation, deliverable) |
| `GET /artifacts/{id}` | Artefact detail with validation and preview |
| `GET /artifacts/{id}/preview` | Text preview (text formats only) |
| `GET /artifacts/{id}/download` | Real file download |
| `POST /assistant/conversations/{id}/transformations` | Chat request surface (same pipeline and checks) |

---

## 6. Storage and dependencies

- New tables in `database/migrations/versions/f6a3b4c5d7e8_phase_09_deliverables.py`
  (revises `e5f2a3b4c6d7`): `transformation_request`, `transformation_output`, `artifact`.
  Existing `deliverable` and `deliverable_version` tables are reused for content versions.
- No new library was added. PDF is written by a standard-library writer in
  `renderers.py`. Existing dependencies are reused for rendering validation and tests
  (`pypdf`, `python-docx`, `python-pptx`, `openpyxl`, `Pillow`, `PyYAML`).
- Artefact files use the existing `LocalFileStore` content-addressed layout; no source
  content is copied into events, checkpoints or audit payloads (identifiers and counts
  only).

---

## 7. Frontend

- `/deliverables` (`components/deliverables/deliverable-console.tsx`): catalogue browser
  with search, family filter and selectable-only filter; definition detail; multi-deliverable
  selection with per-deliverable format checkboxes; configuration controls; submit,
  poll, approve, cancel; output list with validation state, preview and download; recent
  transformations.
- `/library` (`components/deliverables/artifact-library.tsx`): generated files with
  format, validation, mock label, preview and download.
- `/templates` (`components/deliverables/templates-catalog.tsx`): templates with version,
  preferred format and bound deliverable counts.
- Navigation adds `Deliverables`. The chat workspace adds an explicit transformation panel
  (`runChatTransformation`).
- API client additions in `lib/api.ts`; types in `lib/deliverable-types.ts`.

Checks: `npm run typecheck` passes; `npx vitest run` passes (13 tests); `npm run build`
passes and lists `/deliverables`, `/library`, `/templates`.

---

## 8. Performance measurement

`benchmarks/run_deliverables.py` ran with the real API, SQLite schema, orchestrator, agent
runtime and renderers. The Model Router is the labelled deterministic stub with no
simulated latency, so these numbers measure pipeline overhead, not model inference.
Results are stored in `benchmarks/results/deliverables-latest.md`.

Single deliverable (executive brief: md, pdf, docx), 5 runs, status
`GENERATED_WITH_WARNINGS` (mock runtime warning):

| Stage | p50 ms | min ms | max ms |
|---|---:|---:|---:|
| source_resolution_ms | 1.0 | 0.6 | 2.3 |
| planning_ms | 6.7 | 5.3 | 20.0 |
| workflow_generation_ms | 45.6 | 43.2 | 56.7 |
| content_validation_ms | 0.1 | 0.1 | 0.1 |
| rendering_ms | 22.7 | 21.4 | 126.0 |
| artifact_validation_ms | 10.3 | 7.8 | 146.9 |
| persistence_ms | 15.6 | 8.0 | 22.5 |
| total_ms | 123.8 | 112.8 | 384.6 |

Four deliverables with approval (brief, technical report, management review, risk matrix;
9 files), 3 runs, all `GENERATED_WITH_WARNINGS`:

| Stage | p50 ms | min ms | max ms |
|---|---:|---:|---:|
| source_resolution_ms | 0.6 | 0.5 | 0.9 |
| planning_ms | 6.9 | 5.7 | 7.4 |
| workflow_generation_ms | 151.8 | 104.8 | 220.1 |
| content_validation_ms | 0.3 | 0.3 | 0.4 |
| rendering_ms | 104.5 | 85.1 | 473.0 |
| artifact_validation_ms | 43.6 | 40.3 | 44.3 |
| persistence_ms | 38.9 | 38.6 | 44.4 |
| total_ms | 471.6 | 379.9 | 717.9 |

No speedup claim is made; these are single-machine stub measurements.

---

## 9. Tests

- `tests/unit/test_deliverables_registry.py`: 12 passed.
- `tests/integration/test_deliverable_renderers.py`: all 49 active definitions validate
  structured content and render and validate every declared format (golden renders for
  all 49 active definitions, real reopen checks); PDF pagination, PPTX notes, DOCX/XLSX/
  XML/YAML/JSON/CSV structure, HTML escaping, SVG/raster drawing, timeline/chart visuals
  and tamper detection.
- `tests/integration/test_transformations.py`: 13 passed — catalogue API, single
  deliverable end to end, four-deliverable approval flow, invalid requests, natural
  language guards, altered-number failure isolation, renderer failure isolation, missing
  required section, unknown citation rejection, prompt-injection handling, cross-project
  access denial, chat transformation route, and honest blocked-format reply.
- Other suites affected by the new agent and skill were updated:
  `tests/integration/test_agents_api.py`, `tests/unit/test_agents_unit.py` (baseline agent
  and skill lists now include `content.deliverable_generation` and
  `deliverable.composition`).
- Final full Python suite: 339 passed, 0 failed, 0 errors (456.62 s).
- Frontend: `npm run typecheck` pass; Vitest 13 passed; `npm run build` pass.

---

## 10. Known failure and its status

`tests/integration/test_workflows.py::test_full_workflow_approval_execution_parallelism_result_and_checkpoints`
failed on the final audit-chain assertion (`audit chain broken at 11`) in two earlier
full-suite runs and passed alone, in the integration suite (155 tests) and in the final
full-suite run (339 passed). The test uses the Phase 08 parallel workflow executor and
is not a Phase 09 test. The intermittent failure points to a latent Phase 08 audit-chain
race under parallel workflow execution. It is recorded here as a residual risk, not
hidden. The test assertion now prints the audit rows when the chain check fails.

---

## 11. Limitations and deferred scope

- Audio, video, SRT/VTT, archive ZIP, STIX, SQL, notebook, Python/shell script outputs are
  deferred to Phase 11; their definitions stay blocked.
- 100 definitions are shown as `DEFINED` and cannot be selected because at least one
  declared format has no renderer yet.
- Only `en` is accepted; other languages return `VALIDATION_FAILED`.
- No live local-model end-to-end transformation test was run in this session; pipeline
  tests use the labelled deterministic stub router and report `MOCK_RUNTIME_USED`.
- Human review, content approval, editing and export are Phase 10/11.
- No browser E2E suite exists (ADR-041). The new pages were not opened in a browser.

---

## 12. Browser/UI status

`/deliverables`, `/library` and `/templates` build and appear in the production route
list. They were not opened in a browser in this session, so layout, live polling,
preview rendering and the chat transformation panel are visually unverified. Recommended
manual check: start the API and web dev server, open `/deliverables`, select
`writ.executive_brief` with md/pdf/docx, submit on a task with evidence, watch the status
reach a terminal state, preview and download files, then open `/library` and `/templates`.

---

## 13. Run instructions

```bash
# from dynamism/
.venv/Scripts/python.exe -m pytest -q
PYTHONPATH="apps/api;.;tests" .venv/Scripts/python.exe benchmarks/run_deliverables.py
cd apps/web && npm run typecheck && npx vitest run && npm run build
```

Environment: Phase 09 uses existing settings (`DYNAMISM_ORCHESTRATOR_*`,
`DYNAMISM_DATA_DIR`, `DYNAMISM_DATABASE_URL`). No new environment variable is required.
