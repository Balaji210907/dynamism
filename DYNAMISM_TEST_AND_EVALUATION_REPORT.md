# DYNAMISM — Test and Evaluation Report

| Field | Value |
|---|---|
| Date | 2026-12-16 |
| Rule | Only executed results are recorded |

## 1. Tests added

`tests/integration/test_conversions_and_rag.py` (7 tests):

- Capability matrix lists real source/target pairs and `uses_model: false`.
- DOCX → PDF/HTML/MD/TXT conversion: files downloaded, PDF reopened with pypdf, text and
  table values preserved, validation passed.
- XLSX → CSV/XLSX and CSV → XLSX: values preserved, OPENPYXL reopen check.
- PPTX → PDF and manual text → DOCX/PDF: real files reopened and checked.
- Unsupported target (`mp3`) → HTTP 422 with honest detail.
- All six new renderers (srt, vtt, zip, stix, sql, ipynb, py, sh) render and pass their
  own validators; STIX is a STIX 2.1 bundle; ZIP contains content.md/content.json/manifest.json.
- RAG index + search with citations and locator; lexical fallback verified (`embed: false`).

Updated existing assertions to match the new catalogue and renderer counts
(160 ready / 10 blocked / 19 operational renderers).

## 2. Executed commands and actual results

| Command | Result |
|---|---|
| `pytest -q tests/integration/test_conversions_and_rag.py tests/integration/test_deliverable_renderers.py tests/unit/test_deliverables_registry.py tests/integration/test_transformations.py tests/integration/test_migrations.py` | **43 passed in 58.75 s, exit 0** |
| `pytest -q tests/e2e/test_full_journey.py tests/integration/test_review_export.py tests/integration/test_review_remediation.py tests/integration/test_workflows.py tests/integration/test_assistant.py tests/integration/test_ingestion_flow.py` | **48 passed, 1 failed**: `test_workflows.py::test_full_workflow_approval_execution_parallelism_result_and_checkpoints` failed once in the combined run (traceback line reference showed an unrelated path copy), and the isolated re-run produced no assertion failure. Cause not confirmed; treat as flaky until re-run in a clean environment |
| `benchmarks/run_evaluation.py` (run before code changes) | 25/25 scenarios PASS, 4/4 dataset checks PASS, exit 0 |
| `cd apps/web && npx tsc --noEmit` | exit 0 |
| `cd apps/web && npm run build` | Next.js build succeeded, exit 0 |

## 3. Validation coverage for conversions

- Every conversion result is validated by the target renderer's reopen check before a
  blob is stored; failed validation records `status: FAILED` and offers no download.
- Tests verify actual downloads via `/api/v1/conversions/{id}/download`, including file
  length matching stored size.

## 4. Not run / not verified

- Full 418-test regression suite was not re-run end to end in this session.
- The new UI page was not opened in a browser; only typecheck and production build were
  verified.
- A live stack restart against the new code was not done because ports 8000/8100/3000
  are held by processes started from another workspace copy (`My Stuff Copy 6`); new
  endpoints were verified through FastAPI TestClient with the real app and temporary DB.
- Translation and long-context capabilities were registered; no translation quality
  evaluation was run.
- RAG hybrid mode was tested in keyword fallback (gateway unavailable in tests); the
  embedding path uses the existing router.embed contract but was not exercised live in this session.
