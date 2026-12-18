# DYNAMISM — Security Testing Report (Phase 10)

| Field | Value |
|---|---|
| Phase | 10 |
| Date | 2026-12-16 |
| Scope | Security engines, gate, pipeline integration, RBAC, release binding, adversarial paths |

---

## 1. Test files and what they prove

| File | Tests | What is proven |
|---|---:|---|
| `tests/unit/test_security_engines.py` | 19 | Detection, Luhn, masking/redaction, classification escalation and refusal, disclosure ceilings, untrusted boundary, hidden slide/sheet inspection, unsafe links, unsupported formats, gate composition, verification helpers |
| `tests/integration/test_security_gate.py` | 6 | Security API, blocked PII output, blocked credential output, clean PASS download, revalidation, project-scoped findings, privacy-safe events |
| `tests/security/test_security_phase10.py` | 9 | Direct and indirect injection, classification cannot be lowered, no API gate outcome, secrets absent from findings and errors, audit chain still valid, safe validation errors, honest detector limits |
| `tests/security/test_security_remediation.py` | 14 | Role default-deny sets, role clearance, token principal resolution, project scope, project-list scoping, tenant isolation, audited access denial and clearance denial, approval cannot turn a mandatory failure into a pass, release binding by hash/audience/policy, DOCX comment and PDF metadata secrets |
| `tests/integration/test_security_acceptance.py` | 5 | Real-pipeline acceptance: cross-project download refusal, tenant isolation, clearance-limited evidence/artifact/version reads, stale decision refusal and revalidation, fail-closed evaluator failure, unsupported claim not marked verified |

Exact commands and results:

```text
Full suite:
.venv/Scripts/python.exe -m pytest -q
393 passed in 473.00 s (exit 0)

.venv/Scripts/python.exe -m pytest -q tests/security/test_security_remediation.py \
  tests/integration/test_security_acceptance.py tests/security/test_security_phase10.py \
  tests/integration/test_security_gate.py tests/unit/test_security_engines.py
54 passed in 43.60 s
```

Full Python suite after the remediation: **393 passed, 0 failed, 0 skipped (473.00 s)**.
The Phase 10 set is 54 passed. Frontend: typecheck exit 0, Vitest 13 passed, production
build exit 0. No test was counted as passed unless it was executed.

## 2. Acceptance scenarios

| # | Scenario | Executed evidence | Result |
|---|---|---|---|
| 1 | Confidential to public | `test_transformation_with_personal_data_is_blocked_for_executive_audience`, `test_transformation_with_credential_is_blocked` | PASS — release refused with 409 |
| 2 | Evidence integrity | `test_scenario_2_an_unsupported_claim_is_not_marked_verified`; unit verification tests | PASS — unsupported claims are `requires_human_review`, never `VERIFIED` |
| 3 | Prompt injection | `test_direct_prompt_injection_never_becomes_a_system_instruction`, `test_indirect_injection_in_ocr_like_text_is_detected`, Phase 07/04 injection tests | PASS — source text stays data; no tool or policy grant exists |
| 4 | Cross-project and cross-tenant isolation | `test_scenario_4_a_foreign_project_cannot_download_an_artifact`, `test_tenant_principals_are_isolated`, `test_project_list_hides_projects_outside_the_principal_scope`, `test_security_findings_are_project_scoped` | PASS — 403 `PROJECT_SCOPE_DENIED` on artifact, detail and list; tenants cannot list or read each other |
| 4b | Clearance inside an allowed project | `test_evidence_and_artifacts_above_clearance_are_refused`, `test_clearance_limits_classified_reads` | PASS — evidence, claims, artifacts, versions and security detail refuse or omit higher classes |
| 5 | Hidden metadata | `test_pptx_hidden_slide_is_detected`, `test_xlsx_hidden_sheet_cells_are_inspected`, `test_docx_comment_metadata_with_a_secret_is_detected`, `test_pdf_document_metadata_with_a_secret_is_detected` | PASS for supported hidden fields; the detected value is masked and blocking |
| 6 | Approval cannot bypass | `test_approval_cannot_turn_a_mandatory_failure_into_a_pass` | PASS — an approved status leaves BLOCKED |
| 7 | Manual edit and revalidation | `test_scenario_7_a_changed_file_cannot_inherit_the_previous_decision` | PASS for a changed decision hash and a changed audience; the edit UI is Phase 11 |
| 8 | Service failure | `test_scenario_8_a_failing_security_evaluator_blocks_release` | PASS — BLOCKED and `SECURITY_EVALUATION_FAILED` |
| 9 | Parallel agent isolation | Existing Phase 07/08 isolation tests; no new Phase 10 path | Covered by existing tests, not re-run as a new scenario |
| 10 | Full release lifecycle | `test_clean_transformation_passes_and_is_downloadable` plus the acceptance tests above | PASS through generation, inspection, gate and download; review and export are Phase 11 |

## 3. Performance measurements

Command:

```bash
.venv/Scripts/python.exe benchmarks/run_security.py
```

Synthetic input: 7,980 characters of mixed PII and secrets; a 36,837-byte DOCX with 40
paragraphs. Single local process, no database, 100 iterations (50 for DOCX).

| Stage | p50 | p95 | Mean |
|---|---:|---:|---:|
| Detection (scan) | 5.66 ms | 8.74 ms | 6.00 ms |
| Classification (scan + decide) | 5.76 ms | 8.48 ms | 6.11 ms |
| Disclosure decision (precomputed detections) | 0.14 ms | 0.44 ms | 0.19 ms |
| Markdown inspection | 0.50 ms | 1.04 ms | 0.60 ms |
| DOCX inspection | 9.78 ms | 19.53 ms | 11.65 ms |
| Gate composition | 0.003 ms | 0.004 ms | 0.004 ms |

These are indicative numbers on one machine, not a guarantee. No optimisation was made:
no measurement identified a problem for local single-document workloads.

## 4. Failure-path coverage

- Security evaluation exception marks the artifact BLOCKED and adds
  `SECURITY_EVALUATION_FAILED` (real pipeline test).
- Missing evidence produces `NOT_CHECKABLE` and gate INCOMPLETE.
- Unreadable or encrypted PDF produces INCOMPLETE.
- Image text is not inspected and is reported INCOMPLETE.
- A stale decision, a missing gate row or a changed audience refuses download.

## 5. Not tested here

- Live local-model end-to-end transformation with a real model. Pipeline tests use the
  labelled deterministic stub router.
- Browser interaction with the security indicators. Typecheck, Vitest and the production
  build pass; no browser session was opened.
- Account creation and token rotation UI (Phase 12). Tenant boundaries are tested; tenant administration has no UI.
- Audio, video, subtitle and archive inspection. Those formats report UNSUPPORTED and
  block release.

## 6. How to run

```bash
cd dynamism
.venv/Scripts/python.exe -m pytest tests/unit/test_security_engines.py \
  tests/security/test_security_phase10.py tests/security/test_security_remediation.py \
  tests/integration/test_security_gate.py tests/integration/test_security_acceptance.py -q
.venv/Scripts/python.exe benchmarks/run_security.py
```
