# DYNAMISM — Risk Register

| Field | Value |
|---|---|
| Document | RISK_REGISTER.md |
| Version | 1.0.0 (Phase 01) |
| Status | Living register |

Scoring: Likelihood (L) and Impact (I) on 1–5. Score = L × I.
Severity: 20–25 Critical, 12–19 High, 6–11 Medium, 1–5 Low.

---

## 1. Register

| ID | Risk | L | I | Score | Mitigation | Owner | Status |
|---|---|---|---|---|---|---|---|
| RSK-001 | A confidential source reaches a lower audience through an output | 3 | 5 | 15 | Pre-generation filtering (not post-hoc summarising), fail-closed release gates, cross-audience leak tests | Security | Open |
| RSK-002 | Model hallucination creates a plausible but unsupported fact | 4 | 4 | 16 | Verbatim evidence, claim statuses, verification report, reviewer sees unsupported claims | AI | Open |
| RSK-003 | Prompt injection in fetched or uploaded content changes agent behaviour | 4 | 4 | 16 | Data delimiting, injection detector, schema validation, no tool grants from content, fixtures | Security | Open |
| RSK-004 | SSRF reaches an internal service despite validation | 2 | 5 | 10 | Resolve-then-connect, re-validate on redirect, blocked ranges, fake-resolver tests | Security | Open |
| RSK-005 | Local hardware cannot run models of useful quality | 4 | 4 | 16 | Hardware discovery first, capability tiers, small-model fallbacks, clear UX for limits | Infra | Open |
| RSK-006 | Hidden content (notes, metadata, comments) leaks on export | 3 | 4 | 12 | Parser findings, renderer inspection, blocking gate, fixture tests | Security | Open |
| RSK-007 | Audit hash chain is rewritten by a local attacker | 2 | 4 | 8 | Documented limit, off-machine backup option, OS permissions | Security | Accepted |
| RSK-008 | Parser vulnerability (malicious PDF/DOCX) compromises the worker | 3 | 4 | 12 | Process isolation, no network, limits, fuzzing, size caps | Infra | Open |
| RSK-009 | Review workload makes the product unusable (too many claims to check) | 3 | 3 | 9 | Grouped claim review, confidence ordering, section-level checks, bulk accept with reason | Product | Open |
| RSK-010 | Deliverable renderers produce broken or low-fidelity Office files | 4 | 3 | 12 | Golden tests, integrity reopen, honest fidelity statement, LibreOffice option | Eng | Open |
| RSK-011 | Unit and number normalisation errors create false contradictions | 3 | 3 | 9 | Unit registry, conversion tests, contradiction marked `UNRESOLVED` by default | Evidence | Open |
| RSK-012 | CES traversal performance degrades with many sources | 2 | 3 | 6 | Recursive CTEs, indexes, measured trigger for a graph store | Eng | Open |
| RSK-013 | Scope creep: 165+ deliverables attempted before the pipeline is solid | 4 | 4 | 16 | Phase gates, 25 active definitions before the rest, registry-first | Product | Open |
| RSK-014 | Model licence blocks distribution | 3 | 5 | 15 | Licence review field, no weights shipped, per-model gate | Legal | Open |
| RSK-015 | SQLite write contention stalls the API under long jobs | 3 | 3 | 9 | Short transactions, WAL, job table indexes, separate processes | Eng | Open |
| RSK-016 | Encryption enabled, key lost, all data lost | 2 | 5 | 10 | Explicit warning, recovery phrase option, backup includes wrapped key metadata | Product | Open |
| RSK-017 | Users trust AI output because it looks polished | 4 | 4 | 16 | Persistent "AI-generated, not reviewed" labels, claim chips, honest microcopy | Product | Open |
| RSK-018 | Cross-project data leakage through a missing filter | 3 | 4 | 12 | Mandatory project filter in the repository layer, lint rule, tests | Eng | Open |
| RSK-019 | Long media files exhaust memory or time | 3 | 3 | 9 | Duration caps, chunked ASR, worker limits | Infra | Open |
| RSK-020 | Security scanners cause false positives and block legitimate work | 4 | 3 | 12 | Reviewer-confirmed false positive with reason, audit trail, tuned patterns | Security | Open |
| RSK-021 | Windows path and process quirks break workers and packaging | 3 | 3 | 9 | Windows-first dev targets, path tests, CI on Windows | Infra | Open |
| RSK-022 | Definition bloat: 170 definitions with weak quality | 4 | 3 | 12 | Golden tests, `active` gate, deprecation policy | Product | Open |
| RSK-023 | Audit log grows without bound | 3 | 2 | 6 | Retention, metadata-only tombstones, indexes | Eng | Open |
| RSK-024 | Model runtime crash mid-workflow leaves inconsistent state | 3 | 3 | 9 | Per-step persistence, resume, idempotent requests | Eng | Open |
| RSK-025 | Documentation and code diverge | 4 | 3 | 12 | Docs updated in the same change, phase-gate doc review, traceability matrix | Eng | Open |

---

## 2. Top five risks and what would reduce them

| Risk | Why it is top | Concrete next step |
|---|---|---|
| RSK-001 Leak to wrong audience | The product promise is disclosure control | Build the public projection property test before any content agent exists (Phase 05) |
| RSK-002 Hallucination | Trust depends on it | Make `SUPPORTED` unsettable by agents at the database level (Phase 05) |
| RSK-003 Prompt injection | Attack surface is every document | Ship the 20-fixture injection suite with the first content agent (Phase 07/09) |
| RSK-005 Hardware limits | Decides the model plan | Run the hardware checklist before Phase 06 starts |
| RSK-017 Undue trust | Harm comes from users believing polished text | Show claim chips and "not reviewed" state from the first review screen |

---

## 3. Accepted limitations (stated, not hidden)

1. **Local app, local risk.** A compromised OS account defeats the app's protections.
2. **No zero-leak claim.** Detectors miss things; the design uses layers and fail-closed
   gates.
3. **Audit chain is tamper-evident, not tamper-proof** against a full local rewrite.
4. **Model quality is hardware-bound.** A small model will miss nuance.
5. **Office fidelity is approximate** unless LibreOffice is used.
6. **No benchmarks exist yet.** Performance numbers in these docs are targets.

---

## 4. Risk review process

- Review at every phase gate.
- A new risk gets an ID, an owner and a mitigation before the phase can exit.
- A risk that becomes an S1/S2 defect blocks release (TESTING_AND_ACCEPTANCE_STRATEGY §12).
- Closed risks stay in the register with a closure note; they are not deleted.

---

## 5. Open questions that are also risks

| Question | Risk if unanswered |
|---|---|
| Q-001 single vs multi-user | Identity work may be redone (RSK-026, not yet scored) |
| Q-003 licence | Cannot distribute (RSK-014) |
| Q-004 target OS set | Packaging effort misallocated (RSK-021) |
| Q-049 encryption default | Either poor defaults or slow app |
| Q-061 target hardware class | Model plan is guesswork (RSK-005) |

---

## 6. Phase 10 security risks (open)

| ID | Risk | Status | Mitigation |
|---|---|---|---|
| RSK-060 | Pattern detectors miss paraphrased personal data | Open | Layers: classification, human review, documented limitation |
| RSK-061 | Image text is not OCR-inspected by the security inspector | Open | Image artifacts report INCOMPLETE; strict blocking setting available |
| RSK-062 | A changed file, audience or policy reuses an earlier pass | Mitigated in Phase 11 edit and export paths | Edits re-render new artifacts and re-run security checks; approval/export revalidate the gate decision against hash/audience/policy; stale decisions are refused; `test_review_export.py` |
| RSK-063 | No account management; a shared static token could be reused | Partially mitigated | Static role principals with hashed tokens, tenant boundary, project scope and clearance; account creation and token rotation UI are Phase 12 |
| RSK-066 | A same-project reader sees content above its clearance | Mitigated | `enforce_clearance` on evidence, claims, artifacts, previews, versions and security detail; lists omit higher classes; test `test_evidence_and_artifacts_above_clearance_are_refused` |
| RSK-065 | A static token is shared or not rotated | Open | Token digests only in configuration; rotation means editing the registry. Phase 12 adds account sessions and revocation |
| RSK-064 | Audit chain is tamper-evident, not tamper-proof | Open | Local file permissions; document does not claim more |
| RSK-065 | Sanitisation is available but the pipeline blocks instead of auto-redacting | Open | A blocked artifact cannot leak; a sanitised regeneration path is future work |

## 7. Phase 11 risks (open)

| ID | Risk | Status | Mitigation |
|---|---|---|---|
| RSK-067 | Section regeneration replaces more than the requested section | Open (documented limit) | Regeneration is request-level through the existing pipeline; other sections are requested unchanged but not byte-identical; UI and docs state this limit |
| RSK-068 | Frontend review complexity causes an unnoticed UI regression | Open | Component/API tests and production build pass; browser E2E and visual/responsive review are not done (ADR-041), so regressions only a browser catches remain possible |
| RSK-069 | Reviewer approval is still bound to a single approval; role separation does not protect against the local OS user | Accepted for Phase 11 | Backend enforces latest version, `release:approve`, clearance and gates; account isolation and quorum remain Phase 12 |
| RSK-070 | Default local principal clearance (`RESTRICTED`) blocks review of `CREDENTIALS_SECRETS` content | Accepted (documented) | API returns clearance-denied and withheld markers honestly; a configured principal with sufficient clearance is required; no silent downgrade |
| RSK-071 | Audio/video/subtitle/archive/STIX/SQL/notebook/script outputs cannot be exported | Open (deferred renderers) | UI only offers operational rendered formats; blocked definitions stay blocked; not claimed as exportable |
| RSK-072 | Section/claim comments lack character-range anchors | Accepted (implemented scope) | Comments are version+section anchored; revision history preserved; claim-level/char-range anchoring is future work |
