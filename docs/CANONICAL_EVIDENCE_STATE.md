# DYNAMISM — Canonical Evidence State (Phase 05)

| Field | Value |
|---|---|
| Document | CANONICAL_EVIDENCE_STATE.md |
| Version | 1.0.0 (Phase 05) |
| Status | Implemented |
| Implements | EVIDENCE_AND_DATA_MODEL §1–§10, R-004–R-006, C05, C08, C09 |
| Code | `apps/api/dynamism/services/ces/`, `apps/api/dynamism/api/v1/evidence.py`, `apps/api/dynamism/db/ces_models.py` |
| Migration | `c1b8f30d4a62_phase_05_canonical_evidence.py` |

---

## 1. What the CES is here

The Canonical Evidence State turns Phase 03 extraction and Phase 04 observations into:

- **Evidence records** that quote a located span of a source.
- **Claims** that a later deliverable may state.
- **Links** between them, with a role and a reason.
- **Entities, relationships, quantities, dates, events** with their own provenance.
- **Contradictions** that keep both sides.
- **Revisions** that keep every important change.

The CES is not a summary store. The text of an evidence record is copied, never
paraphrased. If a model writes a sentence, that sentence is a claim, not evidence.

An AI-derived claim never becomes `supported` through a machine path. It stays
`awaiting_review` until a human reviewer decides. This is enforced in
`services/ces/service.py::_deterministic_status` and tested in
`tests/unit/test_ces_rules.py` and `tests/integration/test_ces_flow.py`.

---

## 2. Data model

| Table | Prefix | Purpose |
|---|---|---|
| `evidence_record` | `evd_` | Verbatim span, location, extractor, model, confidence, classification, lifecycle |
| `claim` | `clm_` | Assertion, kind, origin, verification status, review status, classification, version |
| `claim_evidence` | `cev_` | Link with role, relationship type, rationale, actor, status, version |
| `ces_entity` | `ent_` | Named thing with type, aliases, first evidence, resolution status and reason |
| `ces_entity_attribute` | `att_` | Attribute value with evidence and validity window |
| `ces_relationship` | `rel_` | Typed relationship between entity, claim or evidence nodes |
| `ces_event` | `evn_` | Timeline event with start, end, precision, certainty |
| `ces_quantity` | `qty_` | Original value and unit, plus normalised value when the unit is known |
| `ces_temporal` | `tmp_` | Original date text, normalised value, precision, certainty |
| `ces_contradiction` | `ctr_` | Two claims, two evidence ids, status, resolution, rationale, reviewer |
| `ces_revision` | `rev_` | Append-only change log: record, version, change type, actor, before, after |
| `ces_snapshot` | `snp_` | One recorded build per task with its counts |

Design rules:

- Every CES row that comes from a source keeps `source_id` (and `observation_id` where
  one exists). Original bytes are not copied; they stay in the content-addressed store.
- `evidence_record.text`, `text_hash`, `source_id`, `observation_id` and `segment_id`
  are immutable. A SQLite trigger (`trg_evidence_span_immutable`) aborts an UPDATE of
  those columns. A human correction writes a **new** row with `correction_of`.
- Status changes and version numbers live on the same row and are recorded in
  `ces_revision`.
- Classification is a label on the row, inherited from the source, and a claim takes the
  maximum of its own label and its active evidence labels.

### 2.1 Locations that each modality keeps

| Source | `evidence_kind` | Location kept |
|---|---|---|
| PDF, DOCX, PPTX, TXT | `QUOTE`, `TABLE_CELL`, `OCR_TEXT` | `section_path`, `page_number`, `slide_number`, `location_type` |
| Spreadsheet | `TABLE_CELL`, `METADATA` | `sheet_name`, `row_number`, `cell_reference` |
| Image, scanned page | `OCR_TEXT` | `bbox_json`, `page_number`, `coordinate_space` in the observation |
| Audio | `TRANSCRIPT`, `METADATA` | `timestamp_start_ms`, `timestamp_end_ms` |
| Video | `TRANSCRIPT`, `OCR_TEXT`, `METADATA` | `timestamp_start_ms`, frame text box |
| URL and manual text | `QUOTE` | `section_path` or block ordinal |

When a location cannot be established, the record says so: `source-context` returns
`available: false` with a reason instead of guessing.

---

## 3. Build flow

`POST /api/v1/tasks/{task_id}/ces/build` runs `build_task_ces` in one transaction:

1. Load live sources and Phase 04 observations for the task (bounded to 5,000).
2. Skip an observation that already has an evidence record. The build is idempotent;
   a rebuild adds only new observations and never removes human links.
3. Create one evidence record per observation that has content. `unavailable`
   observations create nothing.
4. For an allowlisted observation type, create one claim and one `PRIMARY` link.
5. Run the deterministic status rule on new claims.
6. Create entity rows for `entity` observations and an `appears_in` relationship.
7. Extract numbers and dates deterministically into `ces_quantity` and `ces_temporal`.
8. Detect contradictions between claims in the same task.
9. Create timeline events from dates in claims and from dates stated in evidence. A bare
date is not turned into a claim, and an uncertain date keeps `certainty = uncertain`.
10. Write a `ces_snapshot` with counts, a revision and `ces.updated`.

Claim allowlist: `numeric_fact`, `entity`, `data_anomaly`, `column_trend`,
`column_relationship`, `chart_data`, `document_caption`, `discrepancy_candidate`,
`image_classification`. Summaries, profiles and descriptions are interpretation, not
assertions, so they do not become claims.

Origin mapping: `extracted`/`deterministic` → `source_derived`; `model`/`estimated` →
`ai_extracted`; `heuristic` → `ai_inferred`.

---

## 4. Verification model

Five separate concepts, never collapsed:

| Concept | Field | Meaning |
|---|---|---|
| Extraction confidence | `evidence.extraction_confidence` | How sure the extractor is that the span was found and read |
| Relationship confidence | `claim_evidence.confidence` | How sure the linker is that this evidence is about this claim |
| Claim verification | `claim.verification_status` | What the evidence state says about the assertion |
| Human review | `claim.human_review_status` | `not_reviewed`, `in_review`, `confirmed`, `rejected`, `reverification_required` |
| Source reliability | source metadata | Not inferred. The build does not add a reliability score |

`claim.verification_basis` says what produced the status: `none`,
`deterministic_span_match`, `evidence_role`, `pending_human_review` or `human_review`.

### 4.1 Status set and transitions

`unverified`, `awaiting_review`, `supported`, `partially_supported`, `contradicted`,
`insufficient_evidence`, `rejected`, `superseded`, `withdrawn`.

The full transition table is `CLAIM_TRANSITIONS` in `services/ces/types.py`. Invalid
transitions return `409 INVALID_TRANSITION`. `superseded` and `withdrawn` are terminal.

### 4.2 Deterministic rule

For a `source_derived` claim:

- Any active `CONTRADICTING` link → `contradicted`.
- Claim text found verbatim in an active evidence span → `supported`.
- At least 60% of the claim tokens in a span → `partially_supported`.
- No span, or no match → `insufficient_evidence`.

For `ai_extracted` and `ai_inferred` claims the rule always returns
`awaiting_review`. Only a reviewer can move them further.

### 4.3 Reviewer decisions

`POST /claims/{id}/verify` accepts `supported`, `partially_supported`, `contradicted`,
`insufficient_evidence`, `rejected` or `awaiting_review`, with a reason. A factual claim
needs at least one active `PRIMARY` or `CORROBORATING` link before it can be supported;
otherwise the API returns `409 CONFLICT`. Every decision writes a revision and an audit
row and emits `verification.changed`.

---

## 5. Contradictions and uncertainty

Detection is deterministic. Quantities are grouped by subject key and normalised unit
(for example `12.5 GB` and `12800 MB` both become 12,800,000,000 B). Different values
from different claims create a `VALUE_CONFLICT`; different normalised dates for the same
subject create a `DATE_CONFLICT`.

A detected conflict is `potential`. It changes no claim status. A reviewer can mark it
`confirmed`, `resolved`, `unresolved` or `insufficient_evidence` with a rationale.
Confirming marks both claims `contradicted` and keeps both.

Uncertainty is stored on the row: `evidence.uncertainty`, `claim.uncertainty`,
`ces_temporal.certainty`, `ces_event.certainty`, `ces_quantity.value_status`. A month or
year date is `uncertain`; an exact ISO date is `stated`. An approximate number is
`uncertain`. Nothing turns an uncertain date into a confirmed timestamp.

---

## 6. Provenance and traceability

The lineage an API caller can follow:

```text
task → source (ingestion_source, content_hash, storage_reference)
     → observation (multimodal_observation, adapter, model)
     → evidence_record (text_hash, location, extractor, model, classification)
     → claim_evidence (role, type, rationale, actor)
     → claim
     → ces_revision (what changed, when, by whom, why)
```

`GET /evidence/{id}/source-context` returns the extracted segments around the span, so a
reviewer can read the original context.

---

## 7. Lifecycle and human corrections

| Action | Effect |
|---|---|
| Create | New `evidence_record` or `claim`, revision `create` |
| Enrich | New links and structured values; revision on the claim |
| Verify | Status change with basis `human_review`; revision and audit |
| Correct evidence | New row with `correction_of`; original becomes `superseded`; dependent claims become `reverification_required`; optional relink |
| Edit claim | New claim row with `supersedes_claim_id`; old row becomes `superseded`; links carried over |
| Withdraw | Status `withdrawn`; row retained |
| Archive | `lifecycle_status = archived` (retention policy stays with the workspace) |

Concurrent builds are serialised by SQLite write transactions. The unique
`(task_id, version)` key on `ces_snapshot` prevents a duplicate version number. Updates
that move a record forward use the same row and a transaction, so a rollback leaves no
partial link set.

---

## 8. API and events

All paths are under `/api/v1`. Every route calls the policy enforcer with
`evidence:read`, `evidence:write` or `claim:review` and the owning project.

| Method | Path | Purpose |
|---|---|---|
| POST | `/tasks/{id}/ces/build` | Create missing CES records |
| GET | `/tasks/{id}/ces` | Counts, snapshot, classification ceiling |
| GET | `/tasks/{id}/claims` | Paged claims; filters `status`, `origin` |
| POST | `/tasks/{id}/claims` | User claim, optional evidence |
| GET | `/claims/{id}` | Claim with links, evidence, numbers, dates, history |
| PATCH | `/claims/{id}` | New claim version, old one superseded |
| POST | `/claims/{id}/links` | Link evidence with role and rationale |
| DELETE | `/claims/{id}/links/{link_id}?reason=` | Unlink; row kept as `removed` |
| POST | `/claims/{id}/verify` | Reviewer decision |
| GET | `/claims/{id}/history` | Revisions |
| GET | `/tasks/{id}/evidence` | Paged evidence; filters `modality`, `source_id` |
| GET | `/evidence/{id}` | Evidence with its claims and history |
| GET | `/evidence/{id}/source-context` | Neighbouring segments |
| POST | `/evidence/{id}/correction` | Human correction (new row) |
| GET | `/tasks/{id}/contradictions` | Contradictions with both claims |
| POST | `/contradictions/{id}/resolve` | Reviewer decision |
| GET | `/tasks/{id}/entities` | Entities |
| GET | `/entities/{id}` | Entity, attributes, relationships |
| GET | `/tasks/{id}/relationships` | Relationships |
| POST | `/tasks/{id}/relationships` | Create a relationship |
| GET | `/tasks/{id}/timeline` | Timeline events |
| POST | `/tasks/{id}/timeline` | Create an event |

Events written in the same transaction, with ids and counts only:

`evidence.created`, `evidence.linked`, `claim.created`, `claim.updated`,
`contradiction.detected`, `contradiction.reviewed`, `verification.changed`, `ces.updated`.

---

## 9. Limits and deliberate gaps

| Limit | Value | Where |
|---|---|---|
| Observations per build | 5,000 | `service.MAX_BUILD_OBSERVATIONS` |
| Contradictions per task | 200 | `service.MAX_CONTRADICTIONS_PER_TASK` |
| Claims page size | 200 | API |
| Entity relationships per read | 500 | API |

Deliberate gaps, not hidden:

- **Local full-text and vector search.** `EVIDENCE_AND_DATA_MODEL §8` describes SQLite
  FTS5 and `sqlite-vec`. Phase 05 does not add them: no Phase 05 endpoint needs search,
  the vectors need the embedding model that Phase 06 routes, and adding a vector
  extension now would be an unmeasured dependency. This is recorded as deferred.
- **Cross-source evidence dedupe (Q-024).** Near-identical sources create separate
  evidence. The spec marks this as an open question.
- **Entity merge (Q-… entity resolution).** Similar names stay separate rows with
  `resolution_status = proposed` and a recorded reason. No automatic merge.
- **Disclosure projections.** Phase 10 owns audience filtering; Phase 05 stores the
  classification that makes it possible.
- **Public projection property test (CES-05).** Not applicable yet: no projection
  surface exists in this phase.
