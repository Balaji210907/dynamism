# DYNAMISM — Security Architecture (Phase 10)

| Field | Value |
|---|---|
| Document | SECURITY_ARCHITECTURE.md |
| Phase | 10 |
| Status | Implemented (backend and pipeline); UI indicators only |
| Policy version | 10.0.0 |

---

## 1. Principle

A generated output is not automatically safe, accurate or authorised. The backend
decides classification, disclosure and release. Agents, skills, the chatbot, the
frontend and language models can propose; they cannot pass a failed gate.

## 2. Components and code

| Component | Module | Responsibility |
|---|---|---|
| Identity and access control | `services/security/policy.py`, `api/deps.py` | Backend action checks and project scope on every route |
| Classification | `services/security/classification.py` | Ordered classes, escalation-only policy, provenance |
| Sensitive detection | `services/security/detection.py` | PII, secrets, keys, internal infrastructure; masked findings |
| Disclosure | `services/security/disclosure.py` | Audience ceilings and deterministic actions |
| Prompt-injection defence | `services/security/untrusted.py` | Trust boundary, injection signals, labelled untrusted context |
| Output inspection | `services/security/inspection.py` | Full-file text, metadata, notes, hidden slides/sheets, embedded objects, links |
| Evidence verification | `services/security/verification.py` | Deterministic checks against CES evidence and contradictions |
| Release gate | `services/security/gate.py` | PASS / FAIL / NEEDS_REVIEW / INCOMPLETE / BLOCKED |
| Security records | `services/security/service.py`, `db/security_models.py` | Masked findings, gate results, classification and disclosure decisions |
| Audit | `services/security/audit.py` | SHA-256 hash-chained audit rows; security events are privacy-safe |

## 3. Trust boundaries

```text
trusted: system policy, backend code, database, audit chain
trusted user input: task instructions and explicit user request text
untrusted: uploaded files, URLs, OCR text, transcripts, model output, imported skills,
           generated deliverables before inspection
```

Untrusted text is formatted inside `<untrusted_content ...>` markers. The marker is not
a security control by itself. The real controls are that no code path executes source
text, tool permissions are fixed by code, every route enforces policy, and no model
output can change a policy or gate outcome.

## 4. Policy evaluation points

1. Every API route calls `PolicyEnforcer.enforce(action, project_id=...)`.
2. The deliverable pipeline runs output inspection and the gate before an artifact can
   be downloaded.
3. `read_artifact_bytes` refuses a file whose stored gate result is FAIL, BLOCKED or
   PENDING, and refuses INCOMPLETE when `DYNAMISM_SECURITY_BLOCK_ON_INCOMPLETE` is set.
4. The chatbot calls the same transformation and download paths; it has no approval or
   gate control.

## 5. Failure behaviour

| Failure | Behaviour |
|---|---|
| Security evaluation throws | Artifact is marked BLOCKED, warning `SECURITY_EVALUATION_FAILED`, release blocked |
| Inspection cannot read a format | Status INCOMPLETE / UNSUPPORTED; never reported as a pass |
| Evidence is missing | Verification status `NOT_CHECKABLE`; gate returns INCOMPLETE |
| Detection finds a credential | Gate outcome BLOCKED; download returns 409 |
| Policy evaluation missing | Default deny (`PolicyEnforcer` raises) |

## 6. Integration

`finalize_request` in `services/deliverables/service.py` calls
`security_service.evaluate_artifact` for every rendered file, before the artifact event
is emitted. The decision is stored on `artifact.security_status` and
`artifact.security_json`, with rows in `security_gate_result`, `security_finding`,
`classification_assignment` and `disclosure_decision`.

## 7. Versioning

The policy version is written into every finding, gate row and audit payload. The
database changes are migrations `b9c6d7e8f0a1` (security tables and the two artifact
security columns) and `c2d3e4f5a6b7` (project tenant boundary). Rollback drops the
tables, the artifact columns and the tenant column.
