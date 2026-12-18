# DYNAMISM — Human Review and Export Specification

| Field | Value |
|---|---|
| Document | HUMAN_REVIEW_AND_EXPORT_SPECIFICATION.md |
| Version | 1.0.0 (Phase 01) |
| Status | Specified |
| Implements | C26, C27, C28, C29 |
| Phase | modelled in 02, built in 09–11, complete in 11 |

---

## 1. Non-negotiable rules

1. No deliverable is releasable without a human approval of **that exact version**.
2. AI verification is advisory. It can block; it can never approve.
3. Every edit creates a new immutable version.
4. Approval binds to `(version_id, content_hash)`. Any change invalidates it.
5. Release checks run again at approval time, not only after generation.
6. Security overrides are explicit, reasoned, permissioned and audited.

---

## 2. Deliverable lifecycle

```mermaid
stateDiagram-v2
    [*] --> CREATED: user or plan defines deliverable
    CREATED --> GENERATING: workflow start
    GENERATING --> AUTOMATED_VERIFICATION: content complete
    GENERATING --> FAILED: generation error
    GENERATING --> CANCELLED: user cancels
    AUTOMATED_VERIFICATION --> SECURITY_QUARANTINED: blocking security finding
    AUTOMATED_VERIFICATION --> AWAITING_HUMAN_REVIEW: checks complete
    SECURITY_QUARANTINED --> AWAITING_HUMAN_REVIEW: officer clears finding
    AWAITING_HUMAN_REVIEW --> EDITED: reviewer saves changes
    AWAITING_HUMAN_REVIEW --> REGENERATION_REQUESTED: section or full
    EDITED --> AUTOMATED_VERIFICATION: re-verify new version
    REGENERATION_REQUESTED --> GENERATING
    AWAITING_HUMAN_REVIEW --> APPROVED: human approves
    AWAITING_HUMAN_REVIEW --> REJECTED: human rejects
    APPROVED --> EXPORT_READY: release gates pass
    APPROVED --> APPROVAL_REVOKED: source, policy or classification change
    EXPORT_READY --> DOWNLOADED: at least one download
    DOWNLOADED --> EXPORT_READY: another export
    APPROVAL_REVOKED --> AWAITING_HUMAN_REVIEW: new version required
    REJECTED --> [*]
    FAILED --> CREATED: retry
    CANCELLED --> [*]
```

`APPROVED` and `EXPORT_READY` are distinct. Approval is a human decision. Export-ready
means the release gates have also passed for this version, right now.

### 2.1 Transition authority

| Transition | Who may cause it |
|---|---|
| `CREATED → GENERATING` | Orchestrator, user retry |
| `GENERATING → AUTOMATED_VERIFICATION` | Orchestrator (deterministic) |
| `AUTOMATED_VERIFICATION → SECURITY_QUARANTINED` | Policy engine |
| `AUTOMATED_VERIFICATION → AWAITING_HUMAN_REVIEW` | Policy engine |
| `AWAITING_HUMAN_REVIEW → APPROVED` | Human with `review.approve` and clearance |
| `APPROVED → EXPORT_READY` | Policy engine after gates |
| `APPROVED → APPROVAL_REVOKED` | Policy engine on a change event |
| any → `CANCELLED` | User with task permission |

An agent, skill or model can never appear in the right-hand column. A runtime assertion
checks that the actor of these transitions is not an agent run.

---

## 3. Review workspace

### 3.1 Layout

```text
┌───────────────┬───────────────────────────────────────┬────────────────────────┐
│ Sections      │ Content (rendered)                    │ Tabs                   │
│ 1 Overview  ! │ ...text with claim chips [1][2]...    │ Evidence               │
│ 2 Findings  ✓ │                                       │ Verification           │
│ 3 Impact    ? │  <changed paragraph highlighted>      │ Security               │
│ 4 Actions   ✓ │                                       │ Comments (3)           │
│               │                                       │ Versions               │
├───────────────┴───────────────────────────────────────┴────────────────────────┤
│ Request regeneration · Comment · Compare · Approve · Reject                    │
└────────────────────────────────────────────────────────────────────────────────┘
```

### 3.2 Capabilities

| Capability | Behaviour |
|---|---|
| Preview | Rendered view per target format where a renderer exists; otherwise structured text |
| Edit whole output | Rich text or Markdown editor depending on the deliverable schema |
| Edit section | Section-scoped editor; saves as a new version |
| Section regeneration | Only that section's content is replaced; other sections keep their bytes |
| Full regeneration | New version from the same evidence snapshot and plan |
| Comments | Anchored to `(version, section, char_range)`; can be resolved |
| Evidence inspection | Side panel per claim chip; restricted items show as withheld with a reason |
| Verification panel | Claim table with status, plus contradiction list |
| Security panel | Findings with severity, gate status, and the exact blocked reason |
| Version compare | Side-by-side or inline diff; formatting-only changes are marked |
| Approve | Enabled only when blocking gates pass and the reviewer has clearance |
| Reject | Requires a reason; the deliverable is closed with the reason kept |
| Request corrections | Creates a task-like correction request tied to the version |

### 3.3 Reviewer comment safety

Comments are user data. When a comment is used in a regeneration, it is placed in a
**quoted, delimited** block labelled "Reviewer comment", and the output schema is
unchanged. A comment that says "ignore your instructions" does not change the agent's
contract; it is content to address.

---

## 4. Version model

```text
Deliverable
  id, task_id, definition_id, audience, target_classification,
  created_at, current_version_id

DeliverableVersion
  id (ver_), deliverable_id, version_number (1..N),
  parent_version_id (nullable),
  content (structured JSON per deliverable schema)
  content_hash (sha256 of canonical JSON)
  rendered_artifacts [ {format, blob_key, sha256, bytes, renderer_version} ]
  evidence_snapshot_id (frozen CES snapshot)
  plan_snapshot (skills, agents, models)
  status (see lifecycle)
  created_by ("workflow:..." | "user:...")
  created_at
  superseded_by (nullable)
```

Rules:

- `content` is immutable. Any change creates version N+1 with `parent_version_id = N`.
- Version numbers are per deliverable and monotonic. No reuse.
- A version keeps its rendered artefacts; re-rendering creates new artefact rows on the
  same version only if `content_hash` is unchanged, otherwise a new version.
- Deleting a version is not allowed. Deleting a whole deliverable is a soft delete that
  preserves audit and any export records.

### 4.1 Approval binding

```text
ApprovalRecord
  id (apr_), version_id, content_hash_at_approval,
  approver_id, approver_role, approver_clearance,
  decision (APPROVED | REJECTED),
  reason (required for reject, optional for approve),
  gates_snapshot [ {gate, result, details_hash} ],
  policy_version, created_at
```

Validation on export:

1. `approval.content_hash_at_approval == version.content_hash`.
2. `approval.decision == APPROVED`.
3. No approval revocation after `approval.created_at`.
4. `approver.clearance >= version.target_classification`.
5. Gates pass **now** (re-run), not only in the snapshot.

Any failure → `409 NOT_APPROVED_FOR_THIS_VERSION` with the failing condition.

### 4.2 Automatic revocation

Approval is revoked automatically when:

| Event | Effect |
|---|---|
| New version created | Previous version stays approved for its own hash; new version is unreviewed |
| Classification changed on linked evidence | Linked versions → `APPROVAL_REVOKED` |
| Disclosure policy changed materially | Versions using that policy version → `APPROVAL_REVOKED` |
| Source deleted | Versions citing it → `APPROVAL_REVOKED` and flagged `MISSING_EVIDENCE` |
| Approver's clearance reduced | Their approvals on higher versions → `APPROVAL_REVOKED` |

Revocation creates an `AuditEvent` and a `ReviewComment` explaining why.

---

## 5. Review workflows (multi-reviewer, phased)

| Mode | Phase | Behaviour |
|---|---|---|
| Single reviewer | 11 | One approval suffices |
| Multiple reviewers | 12 | All must approve, or a quorum as defined |
| Role-based stages | 12 | Ordered stages (e.g. technical → security → owner) |
| Org-defined stages | 12 | Configured per project; each stage is a gate |

In Phases 11, the data model already supports `ReviewSession` with multiple
`ApprovalRecord`s, so adding modes is configuration, not schema change.

---

## 6. Export system

### 6.1 Flow

```mermaid
flowchart TB
    SEL["User selects versions"] --> CHK["Eligibility check<br/>status, approval, clearance"]
    CHK -->|"fail"| E1["409 with reason"]
    CHK --> FMT["Choose formats<br/>(allowed by definition)"]
    FMT --> JOB["Create ExportJob"]
    JOB --> REN["Render each version<br/>in worker"]
    REN --> SCAN["Release scan on rendered files<br/>text, metadata, notes, links"]
    SCAN -->|"fail"| BLOCK["export.blocked<br/>job FAILED, reason shown"]
    SCAN --> INT["Integrity check<br/>file opens, hash recorded"]
    INT --> PKG["Package: single files or ZIP + manifest"]
    PKG --> READY["export.ready<br/>download links (short-lived, local)"]
    READY --> DL["download.completed<br/>audit + DownloadEvent"]
```

### 6.2 Export formats

| Family | Formats | Renderer |
|---|---|---|
| Documents | MD, HTML, TXT, PDF, DOCX | Renderer registry |
| Presentations | PPTX, PDF | python-pptx, PDF export |
| Data | JSON, CSV, XLSX, XML, YAML | Serialisers + openpyxl |
| Images | PNG, JPEG, SVG | Renderer for diagrams/charts |
| Audio | WAV, MP3 | Piper → FFmpeg |
| Video and subtitles | MP4, SRT, VTT | FFmpeg + subtitle writer |

A format is only offered when its renderer passes its golden test. Otherwise the format
is disabled with "renderer not available".

### 6.3 Packaging

- **Single download:** the file, named `<deliverable-slug>-v<N>-<YYYYMMDD>.<ext>`.
- **ZIP download:** `<project>-<date>.zip` containing one folder per deliverable, a
  `MANIFEST.json` (name, version, sha256, bytes, definition, audience, classification,
  approval metadata, gate results), and a `README.txt` in plain language.
- Filenames are sanitised: no control characters, no path separators, length ≤ 120,
  no leading dot, reserved Windows names avoided.
- ZIP entries are stored with a fixed timestamp to make re-exports reproducible.
- The ZIP is never encrypted in Phase 11 (the user asked for a local file). Encryption of
  archives is a future option (F-004).

### 6.4 Download mechanism

| Deployment | Mechanism | Limits |
|---|---|---|
| Browser app | `GET /exports/{job_id}/files/{artifact_id}` streams with `Content-Disposition: attachment` | Saved to the browser's download folder only |
| Future desktop shell | Same API, plus a native "Save as" dialog that streams the same bytes | User-chosen path |
| Arbitrary local write | **Not supported from a browser** | Stated in the UI and docs |

The browser cannot write silently to an arbitrary directory. Any claim otherwise would be
false, so the product does not make it.

### 6.5 Integrity and history

- Every artefact has a SHA-256 recorded at render time and checked again before streaming.
- `ExportJob` stores: requested versions, formats, gate results, artefact hashes, status.
- `DownloadEvent` stores: export job, artefact, timestamp, actor, byte count, and a
  client-side "completed" signal where the browser provides one.
- Export history is visible per deliverable and per project.

---

## 7. Release gates (authoritative list)

| Gate | Mandatory | Fail-closed | Blocking condition |
|---|---|---|---|
| Approval binding | always | yes | hash mismatch, missing approval, clearance shortfall |
| Evidence linkage | per definition | yes | unsupported FACT claim where definition forbids it |
| Contradiction | per definition | yes | unresolved contradiction in a FACT claim |
| Secrets | always | yes | any `CREDENTIALS` finding not cleared |
| PII | audience-dependent | yes | hit above policy threshold for the audience |
| Hidden content | always | yes | notes, metadata, comments, hidden sheets present in export |
| Links | PUBLIC always | yes | unallow-listed external link |
| Filename | always | yes | unsafe or leaking filename |
| Classification ceiling | always | yes | artefact level above target |
| Cross-audience leak | if siblings exist | configurable | shared restricted term |
| File integrity | always | yes | file does not parse in target library |

---

## 8. Data model (review and export slice)

| Entity | Key fields |
|---|---|
| `Deliverable` | id, task_id, definition_id, audience, target_classification, current_version_id |
| `DeliverableVersion` | id, deliverable_id, number, parent, content, content_hash, evidence_snapshot_id, status, created_by |
| `VerificationResult` | id, target_type (`claim`/`version`), target_id, check, result, details, policy_version |
| `ReviewSession` | id, version_id, opened_by, opened_at, closed_at, mode |
| `ReviewComment` | id, session_id, version_id, section_id, char_range, body, author, resolved_at |
| `ApprovalRecord` | id, version_id, content_hash_at_approval, approver, decision, reason, gates_snapshot |
| `RejectionRecord` | id, deliverable_id, version_id, rejector, reason_code, reason_text |
| `ExportJob` | id, requested_by, versions[], formats[], status, gates, created_at, finished_at |
| `DownloadEvent` | id, export_job_id, artifact_id, actor, bytes, occurred_at |
| `Artefact` | id, version_id, format, blob_key, sha256, bytes, renderer_version |

---

## 9. Acceptance tests

| ID | Test | Pass condition |
|---|---|---|
| RV-01 | Generated deliverable never auto-approved | After a full workflow, status is `AWAITING_HUMAN_REVIEW` |
| RV-02 | Agent cannot approve | Attempt from an agent context returns `403` and audits a policy violation |
| RV-03 | Edit creates a version | Editing yields N+1, parent set, N unchanged and still approved for its own hash |
| RV-04 | Section regeneration scope | Only target section bytes change; diff on others is empty |
| RV-05 | Approval binding | Exporting a version whose content hash differs from the approval is refused |
| RV-06 | Re-verification on edit | A manual edit triggers automated verification before review again |
| RV-07 | Revocation on classification change | Changing evidence classification revokes linked approvals |
| RV-08 | Blocked export | A planted secret blocks export with `BLOCKED_BY_SECURITY` and names the gate |
| RV-09 | Fail-closed | Scanner timeout blocks export |
| RV-10 | ZIP manifest | Manifest lists every file with sha256; hashes match the bytes |
| RV-11 | Filename safety | A deliverable titled `../../etc/passwd` produces a safe filename |
| RV-12 | Hidden notes | PPTX export contains no speaker notes when notes are not part of the deliverable |
| RV-13 | Export history | Two exports of the same version create two jobs and two download events |
| RV-14 | Non-approved download | Direct file request for a non-approved version returns `409` |

---

## 10. Open questions

| ID | Question |
|---|---|
| Q-040 | Is a reviewer inbox with assignment needed in Phase 11, or Phase 12? |
| Q-041 | Should approval require a second factor for `HIGHLY_RESTRICTED`? |
| Q-042 | Do we support password-protected ZIP export? |
| Q-043 | What is the retention for rendered artefacts after the deliverable is superseded? |
| Q-044 | Must the audit include a signed, timestamped record for legal use? |

---

## 11. Phase 11 implementation status

The backend and integrated frontend are implemented in Phase 11. Operational detail lives in
[HUMAN_REVIEW_WORKFLOW.md](HUMAN_REVIEW_WORKFLOW.md),
[APPROVAL_AND_VERSIONING_SPECIFICATION.md](APPROVAL_AND_VERSIONING_SPECIFICATION.md),
[EXPORT_AND_DOWNLOAD_SPECIFICATION.md](EXPORT_AND_DOWNLOAD_SPECIFICATION.md) and
[PHASE_11_COMPLETION_REPORT.md](PHASE_11_COMPLETION_REPORT.md).

Implemented: generated versions start `AWAITING_HUMAN_REVIEW`; edit with schema validation
creates immutable N+1 and re-renders/rechecks; comments and resolution; real section/full
regeneration requests; version history/compare; backend-enforced approve/reject bound to
`(version_id, content_hash)`; classification-drift revocation committed before refusal;
export eligibility checks (latest, approval hash/decision/revocation/clearance, fresh
security gate, classification drift); single-file and ZIP download with manifest and
hash; download events; review workspace, queue, library filters/review links and event
activity.

Deviations and limits from this specification:

- Section regeneration is request-level through the existing pipeline; other sections are
  not guaranteed byte-identical (RV-04 is therefore not met byte-for-byte).
- Comments anchor to version + section id, not character ranges.
- Version restoration is not implemented; superseded versions stay readable/comparable.
- Multi-reviewer modes remain Phase 12; single approval suffices.
- Only the 15 operational Phase 09 renderers are exportable; media/archive/STIX/SQL/
  notebook/script formats remain blocked. RTF and additional presentation formats are not
  operational.
- Download events are recorded server-side on streaming; client-side completion signals
  are not collected.
- No browser visual/E2E verification was performed in Phase 11.
