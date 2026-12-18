# DYNAMISM — Security Gate and Release Policy (Phase 10)

---

## 1. Outcomes

| Outcome | Meaning | Release blocked |
|---|---|---|
| PASS | Every mandatory check passed | No |
| NEEDS_REVIEW | No mandatory failure, but review is required | No (review required before final export in Phase 11) |
| INCOMPLETE | A required check could not cover the content | No unless the strict setting is on |
| FAIL | A mandatory check failed | Yes |
| BLOCKED | A control refused the release outright | Yes |

## 2. Inputs

Authorization, project scope, classification vs audience ceiling, disclosure action,
sensitive findings, output inspection, evidence verification, output integrity, approval
state and source-trust signals.

## 3. Mandatory failures

- Missing authorization or project access.
- Classification above the audience ceiling.
- Credentials or secrets in the output.
- Unsupported format.
- Contradicted claim.
- Hash mismatch.
- Rejected approval.

## 4. Approval

Human approval can satisfy a review requirement. It cannot override a mandatory failure.
There is no exception switch in the code. The Phase 11 review workflow may add a
policy-controlled, time-bound exception; it does not exist yet and is not claimed.

## 5. Revalidation

`POST /security/artifacts/{id}/revalidate` re-reads the stored file and reruns inspection,
detection, disclosure and verification. It writes a new gate row and updates the artifact
state.

A stored decision is valid only for the exact file, audience and policy version that it
evaluated. `security.service.release_block_reason` compares all three:

1. `security_json.content_sha256` must equal `artifact.content_sha256`.
2. `security_json.audience` must equal the audience that the transformation request
   currently selects.
3. `security_json.policy_version` must equal the running policy version.
4. A stored `gate_id` must exist.

A mismatch returns `stale` and the download is refused with 409
`SECURITY_GATE_INCOMPLETE` ("changed after its security inspection"). This means a new
content version, a changed audience or a policy change cannot inherit an earlier pass.
The Phase 11 edit and export paths must still call revalidation explicitly; the download
check is the backstop.

## 6. Enforcement at download

`deliverables.service.read_artifact_bytes` refuses FAIL, BLOCKED and PENDING states, a
stale decision, and INCOMPLETE when `DYNAMISM_SECURITY_BLOCK_ON_INCOMPLETE=true`. The
frontend hides the download control for blocked artifacts, but the backend is the
enforcement point.

## 7. Test evidence

- `tests/unit/test_security_engines.py` — gate composition.
- `tests/integration/test_security_gate.py` — PASS download, FAIL 409, BLOCKED credential,
  revalidation.
- `tests/security/test_security_phase10.py` — no API path sets an outcome.
- `tests/security/test_security_remediation.py` — approval cannot turn a mandatory
  failure into a pass; release binding by hash, audience and policy version.
- `tests/integration/test_security_acceptance.py` — a changed file or audience is refused
  until revalidated; a failing evaluator leaves the artifact BLOCKED.

## 8. Residual gap

Phase 11 adds review, approval and export. Until then, NEEDS_REVIEW and INCOMPLETE
artifacts can be downloaded for local review; the final export gate is not implemented.
