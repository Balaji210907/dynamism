# DYNAMISM — Human Review Workflow

| Field | Value |
|---|---|
| Document | HUMAN_REVIEW_WORKFLOW.md |
| Phase | 11 |
| Status | Implemented (backend tests and frontend component tests pass; browser review not run) |
| Related | [HUMAN_REVIEW_AND_EXPORT_SPECIFICATION.md](HUMAN_REVIEW_AND_EXPORT_SPECIFICATION.md) |

This is the operational guide for the implemented review workflow. The Phase 01 specification
remains the design contract; deviations and limits are recorded in §7.

## 1. Entry points

| Entry | Route | Purpose |
|---|---|---|
| Review queue | `/review` | Lists versions from `GET /api/v1/reviews/queue` with search, status and project filters, plus real activity from `GET /api/v1/reviews/activity` |
| Review workspace | `/review/{version_id}` | Inspect, edit, comment, regenerate, compare, approve, reject and export one version |
| Deliverable output | `/deliverables` | Each output with `content_version_id` has a **Review & approve** link |
| Output Library | `/library` | Filter/group files and open the linked review workspace |
| Notification bell | shell | Shows the real count of versions awaiting human review |

## 2. Review workspace panels

1. **Content** — renders the stored structured content (`sections`, typed blocks, citations,
   gaps) as read-only preview. Authorised editors can open the JSON editor, supply a change
   summary and save. Saving calls `POST /reviews/{version_id}/edit`.
2. **Evidence & verification** — lists cited evidence (`GET /reviews/{version_id}` →
   `evidence`), withheld items with a reason, CES claims, contradictions, the stored
   verification result and links to `/sources/{source_id}` and source locations. Items
   above the caller's clearance are withheld by the backend, not hidden in CSS.
3. **Security** — shows classification, audience, gate outcome, mandatory blockers,
   reviewer-attention reasons, per-artifact inspection/verification state and check list,
   and masked sensitive findings only. Nothing displays PASS unless the backend stored it.
4. **Comments** — add general or section comments and resolve them. Comments store author,
   role and timestamp.
5. **Versions & compare** — version history with status, hash, author, summary and approval
   history. Compare two versions through `GET /reviews/compare` to obtain section changes
   and a line diff.
6. **Export** — available only when the version is approved, export permission is present
   and the approval hash matches the current content. Shows selectable rendered formats,
   creates an export job and exposes file/ZIP download links and download counts.

## 3. Decision rail

- **Approve** calls `POST /reviews/{version_id}/approve` with an optional note. It is
  enabled only when the backend says `permissions.approve` and `eligibility.can_approve`.
  Blocking reasons are shown in the panel.
- **Reject** requires a non-empty reason and calls `POST /reviews/{version_id}/reject`.
- **Regenerate** supports full or section scope and calls
  `POST /reviews/{version_id}/regenerate`, which creates a real transformation request
  through the existing pipeline. Reviewer comments are passed as quoted feedback.
- **Artifacts** lists files generated for this version with validation/security state.

## 4. Lifecycle enforced by the backend

```text
CREATED → GENERATING → AUTOMATED_VERIFICATION → AWAITING_HUMAN_REVIEW
AWAITING_HUMAN_REVIEW → EDITED → AWAITING_HUMAN_REVIEW (new version)
AWAITING_HUMAN_REVIEW → REGENERATION_REQUESTED → (new transformation)
AWAITING_HUMAN_REVIEW → APPROVED → EXPORT_READY → DOWNLOADED
AWAITING_HUMAN_REVIEW → REJECTED
APPROVED → APPROVAL_REVOKED (classification change or new version)
```

Generated versions now start in `AWAITING_HUMAN_REVIEW`. The frontend never sets these
states itself; it renders responses from the backend.

## 5. Permissions

| Action | Backend policy |
|---|---|
| Read workspace/queue/compare | `DELIVERABLE_READ`, project scope, tenant scope, clearance masking |
| Add/resolve comment | `CLAIM_REVIEW` or `DELIVERABLE_WRITE` |
| Edit content | `DELIVERABLE_WRITE`, latest version only |
| Approve/reject | `RELEASE_APPROVE`, latest version only, eligible gates |
| Regenerate | `REVIEW_REGENERATE` (granted to `REVIEWER` and `CONTRIBUTOR`) |
| Create export/download | `RELEASE_APPROVE` plus fresh gate and approval validation |

Reviewers do not have `DELIVERABLE_WRITE`; the existing Phase 10 role tests required that.

## 6. Error and blocked behaviour

- Edit validation failure returns 422 with validation messages; an identical edit returns 409.
- Approval with security blockers returns 409 with the blocking reasons.
- A changed evidence classification revokes the current approval (committed), then export
  returns 409 `APPROVAL_REVOKED`.
- Failed, stale, incomplete, pending or blocked artifact security decisions stop approval
  and export; the UI shows the exact backend reasons.
- Direct artifact download links remain review copies under Phase 10 rules. They do not
  create an approved export and never override a blocked security decision.

## 7. Implemented limits

1. **Section regeneration is request-level.** The backend sends a section-scoped
   regeneration request through the existing transformation pipeline; other sections are
   requested unchanged but are not guaranteed byte-identical.
2. **Version restoration** is not implemented. Earlier versions remain viewable and
   comparable; the latest version must be reviewed for release.
3. **Comments are anchored to section id**, not character ranges. Claim-level comments are
   not implemented.
4. **Browser UI was not visually reviewed in Phase 11** and no browser E2E suite exists
   (ADR-041). Component/API tests and production build pass.
5. Default local principal clearance is `RESTRICTED`, so `CREDENTIALS_SECRETS`-level review
   content returns 403 clearance denied unless a principal with sufficient clearance is
   configured. Withheld items are shown honestly.
