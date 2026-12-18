# DYNAMISM — Phase 10 Completion Report

| Field | Value |
|---|---|
| Phase | 10 — Security, Privacy and Verification Engine |
| Date | 2026-12-16 |
| Status | **PHASE 10 COMPLETE** for the approved Phase 10 scope. Human review, editing and export (Phase 11) and account management (Phase 12) are outside this phase; no such API route exists to bypass the gate. |
| Baseline | Phase 09 (339 Python tests, 13 frontend tests) |
| Migrations | `b9c6d7e8f0a1` (security tables) and `c2d3e4f5a6b7` (project tenant boundary) |

---

## 1. Overall result

Phase 10 has one deterministic security path from generation to release:

```text
generated content + rendered bytes
  -> classification (max of content, cited evidence, inspection findings)
  -> sensitive detection (masked findings)
  -> audience disclosure decision
  -> full-file output inspection
  -> CES evidence verification
  -> release gate (PASS / FAIL / NEEDS_REVIEW / INCOMPLETE / BLOCKED)
  -> artifact security state + audit row + security event
  -> download refuses a blocked or stale decision
```

A model, agent, chatbot, skill, orchestrator task or frontend request cannot set a gate
outcome. A stored pass is valid only for the exact file hash, audience and policy version
that produced it. A principal reaches only its tenant's projects, only its allowed
actions, and only content at or below its clearance.

## 2. Remediation performed (all fixable blockers)

| Gap found by audit | Root cause | Fix | Test |
|---|---|---|---|
| The docs promised an `access.denied` audit row, but `PolicyEnforcer.enforce` only raised | The enforcer had no session and no audit call | The enforcer accepts a session; a refusal writes one identifier-only row before the 403 | `test_refused_action_writes_an_identifier_only_audit_row` |
| A stored PASS could be reused for another file, audience or policy | The download check trusted `artifact.security_status` alone | `release_block_reason` compares content hash, audience, policy version and gate id; a mismatch is `stale` and returns 409 | `test_release_is_bound_to_the_inspected_file_hash`, `test_scenario_7_...` |
| Roles existed only as prose | Only one hardcoded local principal | Seven role action sets, static registry with SHA-256 token digests; 401 on a missing/unknown token; invalid registry fails closed | `test_every_role_is_default_deny`, `test_token_registry_...` |
| No project list scoping | `/projects` returned every project to a scoped principal | List applies the effective project scope | `test_project_list_hides_projects_outside_the_principal_scope` |
| No tenant isolation | `project` had no tenant attribute | `project.tenant_id`; tenant scope resolved per request; project creation uses the caller's tenant | `test_tenant_principals_are_isolated` |
| A same-project reader saw content above its clearance | Reads checked project only | `ROLE_CLEARANCE` and `enforce_clearance` on evidence, claims, artifacts, previews, deliverable versions and the security detail route; lists omit higher classes | `test_evidence_and_artifacts_above_clearance_are_refused` |
| `/security/decisions` ignored the project filter and scope | The filter was checked but never applied | Scope and `project_id` are applied to both queries; rows expose `project_id` | `test_security_findings_are_project_scoped` |
| `/security/events` ignored project scope | No task-to-project filter | Events are filtered through the task's project scope | `test_security_findings_are_project_scoped` |
| No end-to-end proof for IDOR, stale reuse, evaluator failure, clearance or unsupported claims | Tests were engine- and single-path focused | Five real-pipeline acceptance tests | `tests/integration/test_security_acceptance.py` |
| No security latency measurement | Not measured | `benchmarks/run_security.py` with p50/p95 per stage | §8 |

Files changed:

- `services/security/policy.py` — roles, clearance, token principals, tenant field, audited denials.
- `services/security/service.py` — content hash in the decision, `release_block_reason`.
- `services/deliverables/service.py` — release binding, clearance, version classification, list filter.
- `api/deps.py` — principal and tenant resolution per request.
- `api/v1/{projects,deliverables,evidence,security}.py` — scope, clearance and filter fixes.
- `db/models.py`, `services/tasks/service.py`, `api/v1/serializers.py` — tenant field.
- `config.py`, `.env.example`, `docs/ENVIRONMENT_VARIABLES.md` — principal registry.
- New: `database/migrations/versions/c2d3e4f5a6b7_phase_10_tenant_scope.py`,
  `tests/security/test_security_remediation.py`,
  `tests/integration/test_security_acceptance.py`, `benchmarks/run_security.py`.
- Updated: access control, gate, audit, API contract, traceability, risk register, README
  and this report.

No library, model, dataset or download was added.

## 3. Dependency status (audited)

| Dependency | Status | Evidence |
|---|---|---|
| Phase 02 identity, policy, audit, file store | Implemented and tested | `tests/security/test_security_foundation.py` |
| Phase 03 ingestion and URL security | Implemented and tested | Existing ingestion and URL security tests |
| Phase 04 multimodal extraction, untrusted signals | Implemented and tested | Existing Phase 04 security tests |
| Phase 05 CES claims, evidence, contradictions | Implemented and tested | Existing CES tests; verification reads these rows |
| Phase 06 Model Router | Implemented and tested | Existing router security tests |
| Phase 07 agents and skills permissions | Implemented and tested | Existing agent security tests |
| Phase 08 orchestration | Implemented and tested; a documented parallel audit-chain race remains | Existing workflow tests |
| Phase 09 deliverable generation | Implemented and tested | 339-test baseline; Phase 10 hooks into `finalize_request` |
| Review, editing, export | Not started (Phase 11) | No route exists; nothing to bypass |
| Accounts, password sessions, token rotation UI | Not started (Phase 12) | Static registry is enforced |

## 4. Files (cumulative Phase 10)

**Created:** `services/security/{classification,detection,disclosure,inspection,verification,gate,service}.py`,
`db/security_models.py`, `api/v1/security.py`, both Phase 10 migrations, the three Phase 10
test files, `benchmarks/run_security.py`, and the Phase 10 documents.

**Modified:** `services/security/policy.py`, `services/security/audit.py`,
`services/deliverables/service.py`, `db/deliverable_models.py`, `db/models.py`,
`db/session.py`, `services/tasks/service.py`, `services/events/service.py`, `errors.py`,
`config.py`, `api/deps.py`, `api/v1/{projects,deliverables,evidence,security,serializers}.py`,
`main.py`, `database/migrations/env.py`, `apps/web/lib/deliverable-types.ts`,
`components/deliverables/deliverable-console.tsx`,
`components/deliverables/artifact-library.tsx`, `README.md`, `docs/README.md`,
`docs/API_AND_EVENT_CONTRACTS.md`, `docs/REQUIREMENT_TRACEABILITY_MATRIX.md`,
`docs/RISK_REGISTER.md`, `docs/ACCESS_CONTROL_SPECIFICATION.md`,
`docs/SECURITY_GATE_AND_RELEASE_POLICY.md`, `docs/SECURITY_AUDIT_AND_RETENTION_POLICY.md`,
`.env.example`.

**Deleted:** none.

## 5. Database

- `b9c6d7e8f0a1` creates `security_finding`, `security_gate_result`,
  `classification_assignment` and `disclosure_decision`, and adds
  `artifact.security_status` and `artifact.security_json`.
- `c2d3e4f5a6b7` adds `project.tenant_id` (default `tnt_local`) and its index.

No existing column is dropped. The migration test runs upgrade, downgrade to base and
upgrade again successfully.

## 6. Dependencies and models

No new library, model or download. Inspection reuses `pypdf`, `python-docx`,
`python-pptx`, `openpyxl` and `Pillow`, already used by Phases 04 and 09. Authentication
uses the Python standard library (`hashlib`, `hmac`). No network or cloud service.

## 7. Tests executed

| Suite | Result |
|---|---|
| Phase 10 security set (unit, integration, adversarial, remediation, acceptance) | **54 passed** |
| Full Python suite | **393 passed, 0 failed, 0 skipped (473.00 s)** |
| Migration upgrade/downgrade/upgrade | Passed in the full suite |
| Frontend typecheck | Passed (exit 0) |
| Frontend Vitest | 13 passed |
| Frontend production build | Passed (exit 0) |
| Security benchmark | Completed; numbers in §8 |

Commands:

```text
.venv/Scripts/python.exe -m pytest -q
393 passed in 473.00 s

.venv/Scripts/python.exe -m pytest -q tests/unit/test_security_engines.py \
  tests/security/test_security_phase10.py tests/security/test_security_remediation.py \
  tests/integration/test_security_gate.py tests/integration/test_security_acceptance.py
54 passed
```

## 8. Performance

`benchmarks/run_security.py`, synthetic 7,980-character text and a 36,837-byte DOCX:

| Stage | p50 | p95 |
|---|---:|---:|
| Detection | 5.66 ms | 8.74 ms |
| Classification | 5.76 ms | 8.48 ms |
| Disclosure | 0.14 ms | 0.44 ms |
| Markdown inspection | 0.50 ms | 1.04 ms |
| DOCX inspection | 9.78 ms | 19.53 ms |
| Gate composition | 0.003 ms | 0.004 ms |

Single local process, no database. These numbers are indicative, not a guarantee.

## 9. Acceptance gates

| Gate | Result | Evidence |
|---|---|---|
| A — Access control, RBAC, ABAC, clearance | Pass | Roles, token principals, tenant scope, project scope, clearance; IDOR and list tests |
| B — Classification | Pass | Unit tests, `classification_assignment` rows |
| C — Disclosure | Pass | Ceilings, actions, previews, pipeline tests |
| D — Prompt injection | Pass | Untrusted boundary in ingestion, understanding, runtime; adversarial tests |
| E — Output inspection | Pass for supported formats | Full-file inspectors; unsupported formats UNSUPPORTED and block |
| F — Evidence verification | Pass | CES-backed checks; contradicted claims FAIL |
| G — Release gate | Pass | FAIL/BLOCKED/PENDING/stale refused; 409 evidence |
| H — Approval cannot bypass | Pass | Gate test with APPROVED and a credential |
| I — Audit and privacy | Pass | `security.gate.evaluated`, `access.denied`, masked findings, hash chain |
| J — Integration | Pass | Deliverable pipeline, download, ingestion, agent runtime, assistant policy, tenant and clearance reads |
| K — Quality and regression | Pass | 393 passed, 0 failed, 0 skipped |

## 10. Known limitations and residual risks

- Pattern detection has false positives and false negatives; no detection claim is absolute.
- Image text is not OCR-inspected; image artifacts are INCOMPLETE.
- Audio, video, subtitle and archive inspection is not implemented. Those formats report
  UNSUPPORTED and block release.
- INCOMPLETE does not block download by default. Set
  `DYNAMISM_SECURITY_BLOCK_ON_INCOMPLETE=true` for strict local policy.
- NEEDS_REVIEW artifacts can be downloaded for review; the final export gate is Phase 11.
- Static tokens have no rotation UI, revocation list or session expiry.
- The audit hash chain is tamper-evident, not tamper-proof.
- The UI indicators were typechecked, unit-tested and built, but not opened in a browser.

## 11. How to run and verify

```bash
cd dynamism
.venv/Scripts/python.exe -m pytest -q
.venv/Scripts/python.exe benchmarks/run_security.py
```

Manual checks:

1. Generate a deliverable with an email address in the title. The artifact is FAIL or
   BLOCKED and its download returns 409.
2. Set `DYNAMISM_SECURITY_PRINCIPALS_JSON` and call an endpoint without a token. The
   response is 401.
3. Change the transformation audience after a pass. The download returns 409 until
   `/security/artifacts/{id}/revalidate` runs.
4. Configure a viewer with `clearance: INTERNAL` and open a CONFIDENTIAL evidence record.
   The response is 403 "Clearance denied".
5. Insert an audit row change; `verify_chain` reports the first bad sequence.

## 12. Work outside Phase 10

1. Phase 11: review, edit, approval and export routes. They must call
   `evaluate_artifact` and revalidate after each change.
2. Phase 12: account management, token rotation, role administration and tenant
   administration UI.
3. Audio, video, subtitle and archive inspection before those formats can be released.
4. Browser-level check of the security indicators.
