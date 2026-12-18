# DYNAMISM — Approval and Versioning Specification (Implemented)

| Field | Value |
|---|---|
| Document | APPROVAL_AND_VERSIONING_SPECIFICATION.md |
| Phase | 11 |
| Status | Implemented, backend-enforced |
| Migration | `d7e8f9a0b1c2_phase_11_review_export.py` |
| Related | [HUMAN_REVIEW_AND_EXPORT_SPECIFICATION.md](HUMAN_REVIEW_AND_EXPORT_SPECIFICATION.md) |

## 1. Version rules

- Every editable deliverable version is a `DeliverableVersion` row.
- Generated transformations create version 1 in `AWAITING_HUMAN_REVIEW`.
- `POST /api/v1/reviews/{version_id}/edit` validates the submitted structured content
  against the deliverable schema. An invalid edit returns 422 with validation messages.
  An edit whose canonical content hash equals the current version returns 409.
- A valid, changed edit creates version N+1 with `parent_version_id = N`, a
  `change_summary`, and marks the old row `superseded_by = N+1`.
- Rendering runs again for every requested format. Each artifact stores
  `content_version_id` and is re-inspected by the Phase 10 security engine. The new version
  starts `AWAITING_HUMAN_REVIEW`; verification and security state are re-evaluated before
  approval or export.
- Existing versions are never overwritten or deleted. No version restoration endpoint
  exists in Phase 11; old versions stay readable and comparable.

## 2. Approval binding

`ApprovalRecord` stores:

- `version_id`
- `content_hash_at_approval` (must equal the version's current content hash)
- `actor`, `approver_role`, `approver_clearance`
- `decision` (`APPROVED` or `REJECTED`)
- `reason` (required for rejection)
- `policy_version`
- `gates_snapshot` (artifact id, filename, sha256, gate outcome, inspection status,
  verification status, classification, audience, policy version)
- `created_at`, `revoked_at`, `revoked_reason`

Approval requires:

1. `Action.RELEASE_APPROVE` (role `REVIEWER`, `ADMIN`, or another granted role).
2. The version is the latest version of its deliverable.
3. Version status is `AWAITING_HUMAN_REVIEW` (or an editable non-approved state allowed by
   the service) and the deliverable is not rejected/closed.
4. Every artifact has a current, complete security gate result whose status is `PASS` or
   `NEEDS_REVIEW` (never `PENDING`, `INCOMPLETE`, `FAIL` or `BLOCKED`), whose stored
   decision matches the current file hash, audience and policy version.
5. Verification does not report an incomplete mandatory result.
6. The approver's clearance is at least the version classification.

A failure returns 409 with the exact blocking reason; nothing is marked approved.

Rejection requires a non-empty reason and moves the version to `REJECTED`.

## 3. Revocation

- Editing creates a new version; an approval for version N never authorizes N+1.
- Before approval and export, the service re-checks linked evidence classification against
  the approval/gates snapshot. If a classification changed, the current approval is marked
  revoked with a reason and audit/event `approval.revoked` is committed before a 409
  `APPROVAL_REVOKED` (or blocking approval error) is returned.
- Artifact gate re-evaluation on export also refuses any stale decision. A changed file,
  audience or policy version makes the old decision invalid.

## 4. Lifecycle and authority

| Transition | Authority |
|---|---|
| Version → `AWAITING_HUMAN_REVIEW` | Transformation/deliverable engine (initial and edit re-render) |
| Version → `EDITED` history marker / new version | `DELIVERABLE_WRITE` on latest version |
| Version → `REGENERATION_REQUESTED` | `REVIEW_REGENERATE`; creates a transformation request |
| Version → `APPROVED` / `REJECTED` | `RELEASE_APPROVE` + eligibility |
| Approval → revoked | Classification drift check |
| Version → `EXPORT_READY` / artifact export | `RELEASE_APPROVE` + approval binding + fresh security gate |

Agents and the chatbot have no grant for `RELEASE_APPROVE`, `DELIVERABLE_WRITE`,
`REVIEW_REGENERATE` or export creation, so they cannot approve, edit or export.

## 5. Events and audit

Events emitted: `review.requested`, `review.comment.added`, `review.comment.resolved`,
`review.version.created`, `review.approved`, `review.rejected`,
`review.regeneration.requested`, `approval.revoked`, `export.created`, `export.blocked`,
`export.downloaded`. Payloads hold identifiers, status, hashes and reason codes, never
content or sensitive values. Mutations also write audit rows through the existing service.

## 6. Tests

`tests/integration/test_review_export.py` covers edit/version creation, approval binding,
blocked security refusal, rejection reason requirement, invalid edit rejection, real
regeneration request, evidence-classification revocation and role/scope permissions.

## 7. Limits

- Multi-reviewer quorum and ordered stages remain Phase 12; one approval suffices in
  Phase 11.
- No version restoration endpoint.
- A section regeneration request is not guaranteed to leave other sections byte-identical.
