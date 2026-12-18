# DYNAMISM — Phase 11 Testing Report

| Field | Value |
|---|---|
| Document | PHASE_11_TESTING_REPORT.md |
| Date | 2026-12-16 |
| Scope | Earlier Phase 11 snapshot — superseded by PHASE_11_TEST_REPORT.md (final results and remediation tests) |

## 1. Commands and exact results

| Command | Working dir | Result |
|---|---|---|
| `PYTHONPATH=apps/api .venv/Scripts/python.exe -m pytest tests/integration/test_review_export.py -q` | `dynamism/` | **7 passed in 24.91s** |
| `PYTHONPATH=apps/api .venv/Scripts/python.exe -m pytest -q` | `dynamism/` | **399 passed, 1 warning, 1 error in 1326.46s (22:06)** |
| `PYTHONPATH=apps/api .venv/Scripts/python.exe -m pytest tests/integration/test_migrations.py::test_upgrade_downgrade_upgrade -q` | `dynamism/` | Passed (earlier targeted run) |
| `npm run typecheck` | `dynamism/apps/web` | Passed (`tsc --noEmit`, exit 0) |
| `npx vitest run` | `dynamism/apps/web` | **4 files, 18 tests passed** (api 3, workflows 3, components 7, review 5) |
| `npm run build` | `dynamism/apps/web` | Passed; `/review` 3.34 kB (116 kB first load), `/review/[versionId]` 11.4 kB (124 kB first load) |

### Full-suite error (environment, not Phase 11)

`tests/e2e/test_agents_local_inference.py::test_research_and_governance_agents_run_on_the_real_local_model`
errored with `RuntimeError: The live gateway did not answer /health: ReadTimeout`.
This is a pre-existing live local-model E2E test that needs the model gateway and local
model running. It is not a Phase 11 test. All other 399 collected tests passed, including
the 7 Phase 11 integration tests and all earlier-phase regression tests.

### Earlier targeted checks

- `tests/integration/test_transformations.py::test_single_deliverable_transformation_end_to_end`
  passed (8.28s) after generation status changed to `AWAITING_HUMAN_REVIEW`.
- `py_compile` passed for changed backend modules.
- `test_migrations.py::test_foreign_keys_are_enforced` fails only when run in isolation
  because engine initialisation order is pre-existing; it passes in the full suite.

## 2. Phase 11 integration tests (`tests/integration/test_review_export.py`)

All 7 passed in both the focused run and the full suite:

1. Full flow: generate → workspace read → edit creates new version → re-render/recheck →
   approve exact version → export md/pdf/docx → download files with sha256 headers →
   ZIP contains `MANIFEST.json` and `README.txt` with matching hashes → activity/download
   records present.
2. Blocked security version cannot be approved or exported; refusal names the blocker.
3. Rejection requires a reason and closes the version.
4. Invalid edit returns 422 and creates no version; identical edit returns 409.
5. Regeneration creates a real transformation request through the existing pipeline.
6. Evidence classification change revokes the approval (committed audit) and export is
   refused with 409 `APPROVAL_REVOKED`.
7. Role/scope permissions block unauthorised review/export attempts.

## 3. Formats actually exercised

- Through the Phase 11 export flow: **md, pdf, docx** (single-file download and ZIP).
- Other operational renderer formats from Phase 09 (txt, html, json, yaml, csv, xlsx,
  xml, pptx, svg, png, jpg/jpeg) are not each run through the Phase 11 export job test.
  They remain available through the same artifact/export path because export serves
  stored rendered artifacts.
- Audio, video, subtitles, archive, STIX, SQL, notebook, script and RTF are not
  implemented renderers and are not exportable.

## 4. Frontend tests (`apps/web/tests/review.test.tsx` + existing)

- Review status labels resolve to readable words.
- `ReviewWorkspace` renders stored content preview; blocks export before approval;
  calls `approveReview` and then shows export package action.
- Blocked eligibility and read-only permissions disable approval and hide editing.
- Reject is disabled until a reason is entered.
- `ReviewQueue` shows an honest empty state and the real activity list.
- Existing 13 tests for API client, workflow helpers, status helpers, `EmptyState`,
  `PlanPreview`, `StatusBadge` and theme persistence remain green.

## 5. Not run / limitations

- No browser E2E suite (ADR-041); no Playwright install.
- No visual, responsive, keyboard or screen-reader pass in a live browser. UI changes are
  typechecked, component-tested and built, but not visually reviewed.
- No live local-model full-journey run for Phase 11; integration tests use the existing
  labelled test/stub runtime path.
- No performance benchmark run for Phase 11. Only build size was observed.
