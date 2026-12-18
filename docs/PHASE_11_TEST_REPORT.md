# DYNAMISM — Phase 11 Test Report

| Field | Value |
|---|---|
| Date | 2026-12-16 |
| Status | **PHASE 11 — COMPLETE** |

## 1. Executed commands and results

Working directory `dynamism/` unless noted.

| Command | Result |
|---|---|
| `PYTHONPATH=apps/api .venv/Scripts/python.exe -m pytest tests/integration/test_review_export.py tests/integration/test_migrations.py::test_upgrade_downgrade_upgrade -q` | **8 passed** (7 review/export + migration round-trip) |
| `PYTHONPATH=apps/api .venv/Scripts/python.exe -m pytest tests/integration/test_review_remediation.py -q` | **9 passed** |
| `PYTHONPATH=apps/api .venv/Scripts/python.exe -m pytest tests/e2e/test_review_export_e2e.py -q` | **3 passed** |
| `PYTHONPATH=apps/api .venv/Scripts/python.exe -m pytest tests/integration/test_assistant.py tests/integration/test_review_remediation.py -q` | **17 passed, 1 failed** initially (test read suggested actions from wrong response field); fixed test, then `test_mock_reply_explains_real_review_and_export_workflow` and `test_registry_marks_review_available` **2 passed** |
| `PYTHONPATH=apps/api .venv/Scripts/python.exe -m pytest -q --ignore=tests/e2e/test_agents_local_inference.py` | See §6 (full regression run without the known live-model gateway test) |
| `npm run typecheck` (`apps/web`) | Passed (`tsc --noEmit`) |
| `npx vitest run` (`apps/web`) | **4 files, 20 tests passed** (api 3, workflows 3, components 7, review 7) |
| `npm run build` (`apps/web`) | Passed; `/review` 3.34 kB (117 kB first load), `/review/[versionId]` 12.2 kB (125 kB first load) |
| Headless Edge visual verification | Screenshots reviewed for `/`, `/review`, `/review/dvr_...`; all 15 module routes returned HTTP 200 |

Earlier recorded baseline: full Python suite was 399 passed + 1 environment error
(`tests/e2e/test_agents_local_inference.py` live local model gateway `/health` ReadTimeout).
That test is excluded from the regression run because it depends on a running local model
gateway, not Phase 11 code.

## 2. Test coverage by category

### A. Unit / component
- Frontend: status labels, workspace render/approve/export gating, blocked security/read-only
  permissions, reject reason requirement, security revalidation action, blocked-format
  disabling, authenticated download helper call, queue empty/activity state, existing API/
  workflow/component suite.
- Backend units via full regression run: security engines, deliverables registry/renderers,
  router registry, assistant registries, orchestration.

### B. Integration
- `test_review_export.py`: generate→workspace→edit v2→approve→export/download/ZIP/manifest;
  blocked security; reject; invalid/identical edit; regeneration request; classification
  drift revocation; role/scope permissions.
- `test_review_remediation.py`: section/full regeneration lineage and byte preservation;
  approval/export refusal for superseded versions; pending-regeneration guards; rejected
  version closed; source deletion revocation; audience change + revalidate; security policy
  version change blocking new and existing export jobs; hash tampering; all active
  operational formats export integrity; incomplete image block/revalidate.
- `test_assistant.py`: conversation persistence, streaming transport, mock determinism,
  real review/export explanation + `/review` navigation, registry availability, assistant
  cannot approve/export.
- `test_migrations.py`: schema round trip including both Phase 11 migrations.

### C. Security
Covered by `test_review_remediation.py`, `test_review_export.py`,
`tests/security/*` and `test_assistant.py`: direct approval bypass, unapproved export,
stale/superseded approval, tampered content hash, revoked approval after source deletion,
policy/audience drift, incomplete security inspection, role/scope denial, assistant has no
approve/export routes.

### D. End-to-end scenarios (16 required)

| # | Scenario | Evidence |
|---|---|---|
| 1 | Create task using manual text | `tests/e2e/test_full_journey.py` prompt source; E2E file/prompt task |
| 2 | Create task using supported URL | `tests/integration/test_url_ingestion.py` (real local HTTP test server) |
| 3 | Create task using uploaded document | `test_review_export_e2e.py::test_e2e_task_create_file_upload...`; `test_full_journey.py` |
| 4 | Configure transformation settings and submit | `test_review_export_e2e.py` config fields + transformation submission; existing `test_transformations.py` |
| 5 | Monitor real task execution | E2E task worker/events assertions; existing SSE/status tests |
| 6 | Open generated output for human review | E2E workspace `GET /reviews/{id}`, status/version assertions |
| 7 | Inspect evidence and verification results | E2E evidence/verification/security assertions |
| 8 | Edit output and verify new version | E2E edit v1→v2, history latest flags |
| 9 | Reject output and verify lifecycle | E2E reject empty 422, reason required 200, closed status, approval refused |
| 10 | Approve valid version and export | E2E approve v2, export md/pdf, hash headers, ZIP |
| 11 | Export unapproved version refused | E2E unapproved export 409 |
| 12 | Export modified version with stale approval refused | E2E approve v1 before edit v2; export v1 409 latest-version guard |
| 13 | Export after approval revocation refused | E2E hash tamper revokes; remediation source-deletion/classification tests |
| 14 | Mandatory security failure blocks release | E2E PNG incomplete: approve 409, export 409, eligibility reasons |
| 15 | Navigate required application modules | All 15 routes HTTP 200; registry route contracts asserted in E2E; live screenshots |
| 16 | Chatbot understands/navigates task review | E2E assistant explanation + registry; `test_assistant.py`; live UI page HTTP 200 |

### E. Regression
Full suite excluding only the known environment-dependent live-model gateway test; see §6.
No tests were removed, skipped or weakened to get green results.

## 3. Formats exercised

Through the actual Phase 11 approval/export flow in `test_all_operational_non_image_formats_export_with_matching_hashes`:
**md, pdf, docx, html, txt, csv, xlsx, json, yaml, pptx, svg** (single entries and ZIP
manifest SHA-256 verification). Incomplete image inspection (`png`) is verified to block
approval/export. XML/JPEG definitions are draft and deferred renderers (audio/video/subtitle/
archive/STIX/SQL/notebook/script/RTF) remain unavailable and are not offered as export formats.

## 4. Browser verification

Using installed Edge (`msedge.exe --headless=new --screenshot ...`) against the production
build `next start` and a temporary data directory:
- `/` dashboard rendered: dark navy sidebar with DYNAMISM branding, hero, composer,
  workspace stats, live pipeline, AI assistant, recent activity, key features.
- `/review` rendered real queue items (`Export ready`, `Awaiting human review`), filters and
  real activity feed.
- `/review/[versionId]` rendered title/version/task context, lifecycle strip, content preview,
  tabs, approval/rejection controls, regeneration panel, artifacts with security PASS.
- All module routes (`/`, `/tasks/new`, `/tasks`, `/projects`, `/library`, `/skills`,
  `/templates`, `/models`, `/assistant`, `/settings`, `/help`, `/review`, `/deliverables`,
  `/agents`, `/workflows`) returned HTTP 200.
Screenshots were viewed and then removed from OS temp. Error handling for live downloads was
exercised via component tests and API integration tests; a real browser click-download was
not automated (no Playwright dependency).

## 5. Performance/reliability observations

Production build sizes are recorded above; no benchmark or speedup claim is made. UI guards
busy actions (`busy`/per-action `downloading`), disables approval/reject/edit based on backend
permissions/eligibility, and exposes retry via Refresh/Revalidate. SSE/event ordering and
reconnect behaviour remain covered by existing Phase 02–10 tests.

## 6. Full regression result

Command:

```bash
PYTHONPATH=apps/api .venv/Scripts/python.exe -m pytest -q --ignore=tests/e2e/test_agents_local_inference.py
```

Result: **413 passed in 500.09s (8:20), exit 0**. This includes unit, integration,
security and E2E tests across Phases 01–11, the new Phase 11 remediation tests, the new
review/export E2E journeys, and the assistant tests. Only
`tests/e2e/test_agents_local_inference.py` (live local-model gateway `/health` ReadTimeout)
was excluded as an environment-dependent test outside Phase 11 scope.
