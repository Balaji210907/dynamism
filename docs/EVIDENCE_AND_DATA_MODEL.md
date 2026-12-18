# DYNAMISM — Evidence and Data Model

| Field | Value |
|---|---|
| Document | EVIDENCE_AND_DATA_MODEL.md |
| Version | 1.0.0 (Phase 01) |
| Status | Specified |
| Implements | C02, C05, C08, C09, C22, C23 |

---

## 1. Why the CES exists

Every AI product faces the same failure: a generated sentence looks like a fact, but
nobody can say where it came from. DYNAMISM treats that as a correctness and safety bug.

The **Canonical Evidence State (CES)** is the structured, evidence-linked representation
of everything the sources say. It is:

- **Separate** from generated content. Generated text references CES nodes; it never
  writes into them.
- **Provenance-complete.** Every node reaches a source location.
- **Versioned.** Evidence built from source version V stays attributed to V.
- **Filterable.** Each node carries classification, so a public writer sees a subset.
- **Boring on purpose.** Tables and JSON, not a knowledge graph database, in Phase 05.

---

## 2. Conceptual model

```mermaid
flowchart TB
    SRC["Source<br/>src_"] --> SV["SourceVersion<br/>srcv_ (sha256)"]
    SV --> EXD["ExtractedDocument<br/>blocks with locations"]
    EXD --> BLK["Block<br/>b0001"]
    BLK --> EV["Evidence<br/>ev_ (verbatim span)"]
    EV --> CLM["Claim<br/>clm_"]
    EV --> ENT["Entity<br/>ent_"]
    EV --> NUM["Quantity<br/>number + unit"]
    EV --> DATE["Temporal<br/>date/time"]
    CLM --> REF["EvidenceRef<br/>many-to-many + role"]
    REF --> EV
    CLM --> VER["VerificationResult"]
    ENT --> ATTR["Attribute<br/>e.g. version=1.2.3"]
    ATTR --> EV
    CLM --> CONTRA["Contradiction"]
    CONTRA --> CLM2["Claim 2"]
    subgraph PROTECTED["Protected canonical state (never edited by agents)"]
        SRC
        SV
        EXD
        BLK
        EV
        CLM
        ENT
        NUM
        DATE
        REF
        CONTRA
    end
    subgraph DERIVED["Derived (regenerable)"]
        VER
        EMB["Embedding (local)"]
        IDX["Search index"]
    end
```

**Protection rule:** agents have read access to a *filtered projection*. They have no
write access to CES. Only the evidence builder and the human reviewer (through a
documented correction flow) can change CES rows, and every change is audited.

---

## 3. Node definitions

### 3.1 Evidence

An evidence item is a **verbatim span** from a source version, with a location.

```yaml
id: ev_01HB...
source_id: src_01HA...
source_version_id: srcv_01HA9...
block_id: b0017
char_start: 412
char_end: 658
text: "The vendor confirmed that version 4.2.1 is affected..."
text_hash: sha256(...)          # detects content drift
location:
  page: 12
  para: 3
kind: QUOTE | TABLE_CELL | TRANSCRIPT | OCR_TEXT | METADATA | SPEAKER_NOTE
trust: UNTRUSTED_EXTERNAL | USER_PROVIDED | INTERNAL_SYSTEM
classification: INTERNAL
classification_source: POLICY
confidence: 0.0..1.0            # extraction confidence, not truth
extracted_by: "agent:evidence_extractor@1.2.0"
extraction_run_id: wfe_...
created_at: ...
```

Rules:

- `text` is copied, never paraphrased. If a model paraphrases, that is a **claim**, not
  evidence.
- Positions are character offsets into the normalised block text, plus a structural
  location for human display.
- `confidence` means "how sure we are that this span was located and transcribed
  correctly", never "how true the statement is". The UI must label it that way.

### 3.2 Claim

A claim is an assertion that a deliverable may state.

```yaml
id: clm_01HB...
text: "CVE-2026-1234 affects vendor product 4.2.1."
subject: ent_01H...            # optional entity reference
predicate: "affects"
object: ent_01H... | literal
kind: FACT | ATTRIBUTION | OPINION | PREDICTION | RECOMMENDATION | INSTRUCTION
status: SUPPORTED | PARTIAL | UNSUPPORTED | CONTRADICTED | NOT_CHECKABLE
support: [ev_..., ev_...]
support_role: PRIMARY | CORROBORATING | CONTEXT | CONTRADICTING
derived_from_agents: [ "agent:cyber_analysis@1.1.0" ]
classification: CONFIDENTIAL     # max of supporting evidence classifications
first_seen_at: ...
last_verified_at: ...
```

`kind` matters for policy:

- `FACT` and `ATTRIBUTION` must be evidence-linked to appear in an approved deliverable,
  unless explicitly marked `UNSUPPORTED` and confirmed by the reviewer.
- `PREDICTION`, `RECOMMENDATION`, `INSTRUCTION` and `OPINION` are allowed without
  evidence, but must be labelled in the output as such when the deliverable template
  requires it.
- `NOT_CHECKABLE` is used for statements about the document itself ("this section covers
  three risks") and is never counted as a factual claim.

**Status semantics:**

| Status | Meaning | Who can set |
|---|---|---|
| `SUPPORTED` | ≥1 `PRIMARY` evidence span contains the substance | Verification service |
| `PARTIAL` | Evidence covers part of the claim | Verification service |
| `UNSUPPORTED` | No evidence found | Verification service |
| `CONTRADICTED` | Evidence contradicts it, or a conflicting claim exists | Verification service |
| `NOT_CHECKABLE` | Non-factual kind | Evidence builder |

Agents **propose** claims. They cannot set `SUPPORTED`. Only deterministic rules plus a
local verification model may, and the verification record is stored.

### 3.3 Entity, attribute, quantity, temporal

```text
Entity
  id: ent_...
  type: PERSON | ORGANIZATION | PRODUCT | VERSION | CVE | IP | DOMAIN | FILE
        | LOCATION | EVENT | ACCOUNT | PROCESS | TECHNIQUE | OTHER
  canonical_name: "Acme Widget Server"
  aliases: ["AWS", "Widget Server"]
  classification: ...
  first_evidence_id: ev_...

EntityAttribute
  id: att_...
  entity_id, key, value_text, value_normalised, evidence_id, valid_from?, valid_to?

Quantity
  id: qty_...
  value: 12.5  unit: "GB"  base_unit_value: 12.5  base_unit: "GB"
  raw_text: "12.5 GB"  evidence_id

Temporal
  id: tmp_...
  raw_text: "12 March 2026"  normalised: "2026-03-12"  precision: DAY
  timezone: "UTC" (assumed when absent, flagged)  evidence_id
```

Number and unit normalisation matters: "12.5 GB" and "12800 MB" must be comparable to
detect a contradiction. Unit conversion errors are a named risk (RSK-011).

### 3.4 Contradiction

```yaml
id: ctr_...
kind: VALUE_CONFLICT | DATE_CONFLICT | ATTRIBUTION_CONFLICT | SCOPE_CONFLICT
subject: ent_... | "CVSS score of CVE-2026-1234"
left:  { claim_id, evidence_id, value }
right: { claim_id, evidence_id, value }
resolution: UNRESOLVED | PREFERRED_LEFT | PREFERRED_RIGHT | BOTH_VALID_SCOPE_DIFFERS
resolved_by: user id | "policy:newer_source_wins"
resolved_at: ...
```

Default resolution is `UNRESOLVED`. The product does not silently pick a winner. A
deliverable that touches an unresolved contradiction must either cite both or be blocked
by the verification gate (per deliverable policy).

### 3.5 EvidenceRef and citation anchors

A deliverable sentence carries citations to claims, which resolve to evidence, which
resolve to a location. The anchor is a stable string:

```
dyn://src_01HA/srcv_01HA9/b0017#c412-c658
```

Rendered outputs include a human-friendly citation ("Incident report, p. 12") and keep
the `dyn://` anchor in a machine-readable sidecar (`citations.json`) so a reader can jump
back into DYNAMISM in a future phase.

---

## 4. Entity-relationship model (system-wide)

```mermaid
erDiagram
    ORGANISATION ||--o{ USER : has
    USER ||--o{ PROJECT : owns
    PROJECT ||--o{ TASK : contains
    TASK ||--o{ TASK_INPUT : has
    TASK_INPUT ||--o| SOURCE : creates
    SOURCE ||--o{ SOURCE_VERSION : versions
    SOURCE_VERSION ||--o{ EVIDENCE : yields
    EVIDENCE ||--o{ CLAIM_EVIDENCE : supports
    CLAIM ||--o{ CLAIM_EVIDENCE : has
    CLAIM ||--o{ VERIFICATION_RESULT : checked_by
    CLAIM ||--o{ CONTRADICTION : left_or_right
    PROJECT ||--o{ DISCLOSURE_POLICY : governed_by
    TASK ||--o{ WORKFLOW_EXECUTION : runs
    WORKFLOW_EXECUTION ||--o{ AGENT_RUN : contains
    SKILL ||--o{ SKILL_VERSION : versions
    AGENT_RUN }o--|| SKILL_VERSION : uses
    WORKFLOW_EXECUTION ||--o{ DELIVERABLE : produces
    DELIVERABLE ||--o{ DELIVERABLE_VERSION : versions
    DELIVERABLE_VERSION ||--o{ VERIFICATION_RESULT : verified_by
    DELIVERABLE_VERSION ||--o{ REVIEW_SESSION : reviewed_in
    REVIEW_SESSION ||--o{ REVIEW_COMMENT : has
    REVIEW_SESSION ||--o| APPROVAL_RECORD : ends_with
    DELIVERABLE_VERSION ||--o{ EXPORT_JOB : exported_as
    EXPORT_JOB ||--o{ DOWNLOAD_EVENT : downloaded
    MODEL_RUNTIME ||--o{ MODEL : hosts
    MODEL ||--o{ MODEL_ROUTE : routed_by
    USER ||--o{ AUDIT_EVENT : acts_in
```

---

## 5. Principal entities (summary table)

Full field-level definitions are in the migration spec of Phase 02. This table fixes
purpose, keys and ownership.

| Entity | PK | Key FKs | Purpose | Owner module |
|---|---|---|---|---|
| User | `usr_` | org_id | Local principal | identity |
| Organisation | `org_` | — | Tenancy root (single row in single-user mode) | identity |
| Role | `rol_` | org_id | Named permission set | identity |
| Permission | `prm_` | — | Atomic right (`source.read`, `export.create`) | identity |
| Project | `prj_` | org_id, owner_id | Grouping, policy scope, retention scope | projects |
| Task | `tsk_` | project_id, created_by | One transformation request | tasks |
| TaskInput | `tsi_` | task_id, source_id | One input slot with role and order | ingestion |
| Source | `src_` | project_id | Identity of a piece of material | ingestion |
| SourceVersion | `srcv_` | source_id | Immutable content snapshot | ingestion |
| ExtractedDocument | `exd_` | source_version_id | Parsed structure | parsing |
| Evidence | `ev_` | source_version_id, block_id | Verbatim span | evidence |
| Claim | `clm_` | subject_entity_id | Assertable statement | evidence |
| ClaimEvidence | — | claim_id, evidence_id | Many-to-many with role | evidence |
| Entity | `ent_` | — | Named thing | evidence |
| EntityAttribute | `att_` | entity_id, evidence_id | Attribute with support | evidence |
| Quantity / Temporal | `qty_`/`tmp_` | evidence_id | Normalised numbers and dates | evidence |
| Contradiction | `ctr_` | left_claim_id, right_claim_id | Conflict record | evidence |
| Classification | `cls_` | resource_type, resource_id | Label on any resource | security |
| DisclosurePolicy | `dsp_` | project_id | Rules per audience/classification | security |
| Model | `mdl_` | runtime_id | A local model with capabilities | model_gateway |
| ModelRuntime | `mrt_` | — | A local inference server | model_gateway |
| ModelRoute | `mrt_route_` | capability, model_id | Routing rule | model_gateway |
| Agent | `agt_` | — | Agent definition pointer | agents |
| Skill | `skl_` | — | Skill identity | skills |
| SkillVersion | `skv_` | skill_id | Immutable skill definition | skills |
| Workflow | `wfl_` | — | Workflow template | orchestration |
| WorkflowExecution | `wfe_` | task_id, workflow_id | A run | orchestration |
| AgentRun | `agr_` | wfe_id, agent_id | One agent step | orchestration |
| Deliverable | `dlv_` | task_id, definition_id | Output identity | deliverables |
| DeliverableVersion | `ver_` | deliverable_id | Immutable content version | deliverables |
| VerificationResult | `vrf_` | version_id or claim_id | Check outcome | verification |
| ReviewSession | `rvw_` | version_id | A review round | review |
| ReviewComment | `rcm_` | session_id, version_id | Anchored comment | review |
| ApprovalRecord | `apr_` | version_id | Immutable approval | review |
| ExportJob | `exp_` | version_id | A packaging job | export |
| DownloadEvent | `dwn_` | export_job_id | A download | export |
| AuditEvent | `aud_` | actor_id, resource ref | Append-only log | audit |

### 5.1 Classification is a first-class resource

Classification is not a column on `Source` only. A `Classification` row can attach to any
resource (source, evidence, claim, deliverable version, export). This lets one paragraph
be `HIGHLY_RESTRICTED` inside an `INTERNAL` document.

Resolution rule: a resource's effective classification is the maximum of its own label
and its parents', unless a policy explicitly permits a lower label with a reason.

---

## 6. Versioning rules

| Object | Versioned? | Rule |
|---|---|---|
| SourceVersion | yes | Immutable; new content → new row |
| Evidence | yes (soft) | Immutable; re-extraction creates new rows with a new `extraction_run_id`, old rows retained |
| Claim | yes (soft) | Text change creates a new claim row linked by `supersedes` |
| DeliverableVersion | yes | Immutable content; edits create new version |
| SkillVersion | yes | Semantic version; execution records the exact version |
| Agent | yes | Version string in the manifest; runs record it |
| VerificationResult | yes | Never mutated; new result per run |

**No UPDATE on immutable tables.** Enforced by SQLAlchemy model design plus a database
trigger in Phase 02 that raises on UPDATE for `source_version`, `evidence`,
`deliverable_version`, `approval_record`, `audit_event`.

---

## 7. Validation rules (CES integrity)

These run as database constraints where possible and as a service check otherwise.

| Rule | Enforcement |
|---|---|
| Evidence offsets within block length | DB check `char_start < char_end <= length(normalised_text)` |
| Evidence text hash matches stored text | Service check on write |
| Claim cannot be `SUPPORTED` without a `PRIMARY` or `CORROBORATING` ref | Constraint via trigger |
| Contradiction references two distinct claims | DB check |
| Quantity unit is in the unit registry | Service check |
| Temporal normalisation is parseable ISO-8601 | DB check |
| Classification is a known label | FK to `classification_label` |
| Deliverable claim references exist in the same CES snapshot | Verification |

**CES snapshot:** each `WorkflowExecution` records the set of `source_version_id`s it
used. A deliverable version records that snapshot. This makes an old deliverable
reproducible even after new sources are added.

---

## 8. Storage strategy

| Concern | Choice | Reason |
|---|---|---|
| Relational tables | SQLite, one database file | Transactional integrity for constraints above |
| Evidence full text | SQLite FTS5 virtual table | Local lexical search without another service |
| Vectors | `sqlite-vec` table beside FTS | Semantic search; single file, no service |
| Large blobs (originals, renders) | Filesystem, content-addressed | Size and streaming |
| CES graph traversal | Recursive CTEs over claims/refs | Depth is small (claim → evidence → block) |

No graph database in Phases 01–12. Recorded in ADR-010; revisit only if traversal
latency exceeds a measured threshold (see RSK-012).

---

## 9. Human corrections to CES

A reviewer may find an extraction error ("this number is 4.2.0, not 4.2.1").

Flow:

1. Reviewer selects the evidence span and chooses **Correct evidence**.
2. They enter corrected text and a reason.
3. The system creates a **new** `Evidence` row with `corrected_from = ev_old`,
   `correction_reason`, and `corrected_by`. The old row stays, marked `SUPERSEDED`.
4. Claims referencing the old span are re-linked to the new span only if the reviewer
   confirms. Otherwise they become `NEEDS_REVERIFICATION`.
5. An audit event records the change.

Agents cannot do this. It is a human-only path, which keeps the boundary honest.

---

## 10. API surface (evidence slice)

| Method | Path | Purpose |
|---|---|---|
| GET | `/tasks/{id}/evidence` | Filtered, paginated evidence for a task |
| GET | `/evidence/{id}` | One span with location and classification |
| GET | `/evidence/{id}/source-context` | Surrounding blocks (permission checked) |
| POST | `/evidence/{id}/correction` | Human correction (creates new row) |
| GET | `/claims/{id}` | Claim with support and verification |
| GET | `/tasks/{id}/contradictions` | Contradiction list |
| POST | `/contradictions/{id}/resolve` | Human resolution with reason |
| GET | `/deliverables/{id}/versions/{v}/citations` | Anchor map for a version |

Every read passes the policy enforcer. A request for restricted evidence without
clearance returns `403` and writes `access.denied`.

---

## 11. Acceptance tests

| ID | Test | Pass condition |
|---|---|---|
| CES-01 | Build CES from a 10-page PDF | Every claim has ≥1 evidence ref or is `UNSUPPORTED`; no orphan evidence |
| CES-02 | Agent tries to write `SUPPORTED` on an unsupported claim | Rejected by service; audit entry |
| CES-03 | Same number in different units | Both normalise to the same base value; contradiction detector does not false-positive |
| CES-04 | Conflicting dates in two sources | One `Contradiction` with `DATE_CONFLICT`, both evidence refs |
| CES-05 | Public projection of a restricted CES | Zero restricted spans in projection; projection is deterministic for the same policy version |
| CES-06 | Citation anchor round-trip | Every anchor in `citations.json` resolves to an existing evidence row and a valid block offset |
| CES-07 | Evidence immutability | `UPDATE` on `evidence` raises at the database level |
| CES-08 | Human correction | Old row `SUPERSEDED`, new row linked, audit event present, dependent claims flagged |
| CES-09 | Reproducibility | Re-running verification on an old snapshot yields the same support statuses |

---

## 12. Open questions

| ID | Question |
|---|---|
| Q-023 | Do we need sentence-level claim granularity at Phase 05, or paragraph-level first? |
| Q-024 | Should evidence dedupe across near-identical sources (same press release)? |
| Q-025 | Is a single unit registry enough, or do we need domain units (currency, CVSS)? |
| Q-026 | How long do we retain extraction runs that were superseded by corrections? |
