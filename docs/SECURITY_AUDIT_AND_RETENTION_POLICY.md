# DYNAMISM — Security Audit and Retention Policy (Phase 10)

---

## 1. Audit record

Every security decision writes an `audit_event` row in the same transaction as the
change, through `services/security/audit.py`. The table is append-only by convention and
hash chained: each row hashes its canonical payload with the previous row's hash.
`verify_chain` returns the first bad sequence number.

Security actions include `security.gate.evaluated`, `security.finding.recorded`,
`ces.claim.verify`, `ces.evidence.unlink`, `transformation.created` and
`transformation.completed`.

A refused policy action writes `access.denied` with the principal id, the action
(for example `project:write`) and the project id. A clearance refusal writes the label
`classification:read` in the same shape. `PolicyEnforcer.enforce` writes it
before the 403 is raised, so a direct API call cannot be refused silently. The payload
is identifier-only; no token, source text or personal value is recorded. Test:
`tests/security/test_security_remediation.py::test_refused_action_writes_an_identifier_only_audit_row`.

## 2. Fields

Actor, action, resource type and id, decision, outcome, policy version, counts and
identifiers. The payload never contains source text, document content, prompts, secrets
or personal values.

## 3. Privacy rules

- Findings store masked values only.
- Errors use RFC 9457 codes and safe details; no paths or tracebacks.
- Logs use an allow-list and redact credential shapes.
- Events contain identifiers, statuses and counts.
- Debug file logging to a fixed temp path was removed in Phase 10.

## 4. Access

`GET /security/events` requires `audit:read`. `GET /security/decisions` requires
`audit:read`. `GET /security/findings` and
`GET /security/gates` require `security:read` and respect project scope. Findings expose
masked values only.

## 5. Retention

Security findings, gate results, classification and disclosure records follow the project
data lifecycle. Deleting a project cascades task-linked findings and gate rows through
the foreign keys; the audit chain rows are retained because they protect the history.
There is no automated purge job in Phase 10. This is recorded as an open item.

## 6. Honest limitation

SQLite with local file permissions is not tamper-proof. The hash chain detects a changed
or deleted row, but a local administrator can delete the database or the whole chain. No
claim of tamper-proof storage is made.
