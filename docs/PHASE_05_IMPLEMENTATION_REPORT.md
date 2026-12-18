# DYNAMISM — Phase 05 Implementation Report

| Field | Value |
|---|---|
| Phase | 05 — Canonical Evidence State |
| Date | 2026-12-14 |
| Status | **COMPLETE** (see §10 for the two deferred specification items) |
| Specification | `EVIDENCE_AND_DATA_MODEL.md`, `docs/CANONICAL_EVIDENCE_STATE.md` |
| Migration head | `c1b8f30d4a62` |

---

## 1. What was built

- A CES data model of 12 tables, versioned and auditable, on the existing SQLite database.
- A build that turns Phase 04 observations into evidence, claims, entities, relationships,
  quantities, dates, events and contradictions, idempotently.
- A deterministic verification rule that never promotes AI inference, plus a separate
  human review path with closed transitions.
- Contradiction detection with both sides retained, and a reviewer decision path.
- Human corrections that create new evidence rows; edits that create new claim rows.
- 23 REST endpoints under `/api/v1`, 8 event types on the existing durable log.
- A CES panel on the task page.
- 29 automated tests, including one five-modality end-to-end acceptance scenario.
- A measured benchmark at three project sizes.

Nothing was mocked. Every test runs the real API, SQLite database, worker, Phase 03
extraction and Phase 04 adapters.

---

## 2. Files

Created:

| File | Purpose |
|---|---|
| `apps/api/dynamism/db/ces_models.py` | 12 CES tables |
| `apps/api/dynamism/services/ces/__init__.py` | Package |
| `apps/api/dynamism/services/ces/types.py` | Statuses, transitions, classification, mapping |
| `apps/api/dynamism/services/ces/units.py` | Deterministic number and date normalisation |
| `apps/api/dynamism/services/ces/service.py` | Build, link, verify, correct, detect, read |
| `apps/api/dynamism/api/v1/evidence.py` | CES endpoints |
| `apps/api/dynamism/api/v1/ces_serializers.py` | CES response shapes |
| `database/migrations/versions/c1b8f30d4a62_phase_05_canonical_evidence.py` | Schema + immutability trigger |
| `apps/web/components/evidence/evidence-panel.tsx` | Evidence inspection and review |
| `apps/web/lib/ces-types.ts` | CES types |
| `benchmarks/run_ces.py` | Build and read latency benchmark |
| `tests/unit/test_ces_rules.py` | Unit rules |
| `tests/integration/test_ces_flow.py` | API and database integration |
| `tests/security/test_ces_security.py` | Scope, authorisation, immutability, audit |
| `tests/e2e/test_ces_acceptance.py` | Five-modality acceptance |
| `docs/CANONICAL_EVIDENCE_STATE.md` | Architecture and data model |
| `docs/PHASE_05_IMPLEMENTATION_REPORT.md` | This report |

Modified:

| File | Change |
|---|---|
| `apps/api/dynamism/db/models.py` | Registers the CES models with `Base.metadata` |
| `apps/api/dynamism/main.py` | Mounts the evidence router, phase string |
| `apps/api/dynamism/errors.py` | `CesRuleError` → `409` problem details |
| `apps/api/dynamism/services/events/service.py` | 8 CES event types |
| `apps/api/dynamism/services/security/policy.py` | `evidence:read`, `evidence:write`, `claim:review` |
| `apps/web/lib/api.ts` | CES client calls |
| `apps/web/app/tasks/[id]/page.tsx` | Renders the evidence panel |
| `docs/API_AND_EVENT_CONTRACTS.md` | §13 CES contracts |
| `docs/REQUIREMENT_TRACEABILITY_MATRIX.md` | §10.5 Phase 05 status |
| `docs/ARCHITECTURE_DECISION_RECORDS.md` | ADR-043 |
| `docs/PHASE_ROADMAP.md` | Phase 05 status |

Removed: nothing. No file from Phases 02–04 was deleted or replaced.

---

## 3. Dependencies and storage

- **Dependencies added: none.** The CES uses FastAPI, Pydantic, SQLAlchemy, Alembic and
  SQLite, which the project already has. No model, dataset or package was downloaded.
- **New database objects:** 12 tables, 26 indexes, 1 unique constraint, 1 trigger.
- **Generated artifacts:** none committed. The benchmark creates its database in the
  system temp directory and removes it.
- **Existing data:** untouched. CES rows reference sources and observations; original
  bytes stay in the content-addressed store.

---

## 4. Tests executed

Command: `.venv/Scripts/python.exe -m pytest -q`

Result: **149 passed** in 136 s. This is the whole suite, so Phase 02–04 functionality is
intact. Of these, 29 are new Phase 05 tests:

| File | Tests | Covers |
|---|---|---|
| `tests/unit/test_ces_rules.py` | 12 | Unit normalisation, date precision, status transitions, classification, deterministic rule |
| `tests/integration/test_ces_flow.py` | 10 | Build, provenance, locations, source context, idempotent rebuild, contradictions, review guard, link/unlink/history, correction, graph/timeline, events, duplicates |
| `tests/security/test_ces_security.py` | 6 | Cross-project denial, read-only principal, cross-task link refusal, malformed payloads, span immutability, audit chain and no text in audit |
| `tests/e2e/test_ces_acceptance.py` | 1 | Document + spreadsheet + image + audio + video, contradiction, correction, review, final state |

Frontend: `npx tsc --noEmit` passed; `npx vitest run` passed 10 tests; `npx next build`
passed.

Adversarial cases covered by those tests: two sources with conflicting values, similar
names kept separate, an AI claim that cannot be supported without evidence, missing
provenance reported as unavailable, a wrong association removed, uncertain dates kept
`uncertain`, duplicate builds, repeated events on the durable log, a cancelled/failed
upstream source that produces no claims.

---

## 5. Acceptance results

| ID | Test | Result |
|---|---|---|
| CES-01 | Build from a document; every claim has evidence or is insufficient | PASS (`test_ces_build_claims_evidence_and_provenance`) |
| CES-02 | An agent/AI path cannot set `supported` | PASS (`test_ai_inference_cannot_be_marked_supported_without_evidence`, unit rule) |
| CES-03 | Same number in different units normalises equal and does not false-positive | PASS (`test_same_quantity_in_different_units_normalises_equal`) |
| CES-04 | Conflicting values in two sources create one contradiction with both evidence ids | PASS (`test_conflicting_values_make_a_potential_contradiction`) |
| CES-05 | Public projection | Not applicable — no projection exists in Phase 05 (Phase 10) |
| CES-06 | Citation/anchor round-trip: claim → evidence → source context | PASS (`source-context` returns segments; traceability test) |
| CES-07 | Evidence span immutability at the database level | PASS (`test_evidence_span_update_is_blocked_by_the_database`) |
| CES-08 | Human correction supersedes, links, audits, flags dependents | PASS (`test_evidence_correction_supersedes_and_keeps_the_original`) |
| CES-09 | Reproducibility of a snapshot | PARTIAL — builds are idempotent and each build records counts; a full re-verification replay is not implemented |

---

## 6. Performance (measured)

`PYTHONPATH=apps/api .venv/Scripts/python.exe benchmarks/run_ces.py`, run 2026-12-14 on
the local Windows machine, SQLite in WAL mode, 10 observations per source, 60 read
iterations:

| Size | Sources | Observations | Evidence | Claims | Conflicts | Build ms | List p50/p95 ms | Summary p50/p95 ms | Claim p50/p95 ms |
|---|---|---|---|---|---|---|---|---|---|
| small | 3 | 30 | 30 | 30 | 1 | 323.5 | 1.22/1.92 | 2.22/3.57 | 1.53/2.37 |
| medium | 20 | 200 | 200 | 200 | 1 | 782.8 | 1.79/2.52 | 2.40/3.83 | 1.57/2.25 |
| large | 100 | 1000 | 1000 | 1000 | 1 | 3800.2 | 1.98/3.02 | 3.89/5.33 | 1.80/2.66 |

Reading is paged and does no graph load: list, summary and claim detail stay around 2–5 ms
p95 at 1,000 evidence records. Build cost is linear (about 3.8 ms per observation,
including its claim, link, revision and event). An earlier run on the same machine gave
270.8/677.1/3475.3 ms build times; the difference is normal cache and disk variance. These
numbers describe the CES layer, not OCR or ASR. Memory was not profiled; no claim is made
about it.

---

## 7. Security results

| Check | Result |
|---|---|
| Project isolation | PASS — a principal scoped to another project gets `403 PROJECT_SCOPE_DENIED` on claim read, evidence list and build |
| Action authorisation | PASS — a read-only principal can read but cannot create a claim or verify |
| Cross-task evidence link | PASS — refused with `403` |
| Classification | Inherited from the source, maximum of supporting evidence, returned on every record |
| Immutable span | PASS — database trigger aborts an UPDATE of the quoted text |
| Audit integrity | PASS — hash chain valid after reviews and unlinks |
| No source text in audit/events | PASS — payloads carry ids, statuses and counts only |
| Malformed payload | PASS — `422` from validation, `404` for unknown ids, `409` for rule violations |
| Input validation | Pydantic bounds on every field; closed literals for statuses and roles |

---

## 8. Scope audit

| Addition | Reason | Verdict |
|---|---|---|
| 12 CES tables | Required by `EVIDENCE_AND_DATA_MODEL §3–§4` | Keep |
| `ces_snapshot` | Reproducibility requirement §9 | Keep |
| `ces_revision` | Versioning and audit requirement §9, §6 | Keep |
| `ces_entity_attribute` | Spec §3.3 | Keep |
| `ces_temporal`, `ces_quantity` | Spec §3.7, CES-03 | Keep |
| `units.py` | Needed to compare values across units (CES-03) | Keep |
| Immutability trigger | CES-07 | Keep |
| Benchmark script | Performance gate §13 | Keep |
| FTS5 / sqlite-vec | Spec §8 but no Phase 05 consumer | **Deferred, not added** |
| Embedding model | No requirement in this phase | **Not added** |
| New Python/Node packages | None available requirement | **None added** |
| New worker job type | Build is bounded and synchronous | **Not added** |

No duplicate implementation of Phase 03 extraction or Phase 04 adapters exists. CES
consumes their rows.

---

## 9. Known limitations

1. **Claim granularity is per observation, not per sentence (Q-023).** A sentence-level
   splitter is not implemented.
2. **Cross-source dedupe is not implemented (Q-024).** The same file uploaded twice
   produces two evidence sets.
3. **Contradiction detection covers numeric and date subjects only.** Free-text
   contradictions rely on the Phase 04 `discrepancy_candidate` observation, which is
   carried as a claim but not classified as a contradiction.
4. **No local search index.** See §8.
5. **No full snapshot replay (CES-09 partial).** Each build records counts, not the exact
   statuses it produced.
6. **The interface was type-checked, built and covered by client tests, but I did not
   click through it in a browser.** The user should open a task with observed sources and
   check the evidence panel.
7. **Vision/OCR/ASR availability varies by machine.** The acceptance test skips the OCR
   box assertion when no OCR block exists; it did produce OCR evidence on this machine.

---

## 10. Outstanding specification items

| Item | Spec | Status | Why |
|---|---|---|---|
| SQLite FTS5 full-text index | EVIDENCE §8 | Deferred | No Phase 05 endpoint needs it; the vector half needs Phase 06's embedding route. Adding both now is unmeasured scope. |
| CES-05 public projection | EVIDENCE §11 | Deferred to Phase 10 | The disclosure engine is explicitly out of Phase 05 scope. |
| CES-09 exact replay | EVIDENCE §11 | Partial | Idempotent builds and snapshot counts exist; a status replay service does not. |

These do not block the Phase 05 objective: the CES is real, traceable, versioned,
protected and usable by later phases. They are listed so the phase is not described as
more complete than it is.

---

## 11. How to run and verify

```bash
# 1. Database to head (also happens on API start)
cd dynamism
.venv/Scripts/python.exe -m pytest tests/integration/test_migrations.py -q

# 2. All tests
.venv/Scripts/python.exe -m pytest -q

# 3. CES only
.venv/Scripts/python.exe -m pytest tests/unit/test_ces_rules.py tests/integration/test_ces_flow.py \
  tests/security/test_ces_security.py tests/e2e/test_ces_acceptance.py -q

# 4. Benchmark
PYTHONPATH=apps/api .venv/Scripts/python.exe benchmarks/run_ces.py

# 5. Web
cd apps/web && npx tsc --noEmit && npx vitest run && npx next build
```

Manual walk-through:

1. Start the API and a worker, then the web app (see `docs/DEVELOPMENT_SETUP.md`).
2. Create a project and a task with two contradictory text sources and one file.
3. Start the task, run understanding, then open the task page.
4. Press **Build evidence state**. Claims appear with their status and origin.
5. Open **Evidence** on a claim: text, location, extractor and model are shown.
6. Remove a wrong association with a reason; the history shows `unlink`.
7. Confirm support with a reason; the claim becomes `supported` with `human reviewed`.
8. Check the contradiction block. Confirming it marks both claims `contradicted`.
