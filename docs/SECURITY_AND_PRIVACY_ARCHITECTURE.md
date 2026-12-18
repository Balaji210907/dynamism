# DYNAMISM — Security and Privacy Architecture

| Field | Value |
|---|---|
| Document | SECURITY_AND_PRIVACY_ARCHITECTURE.md |
| Version | 1.0.0 (Phase 01) |
| Status | Specified |
| Implements | C10, C11, C12, C25, C30 |
| Phase | controls in 03, 05, 06; enforced in 10 and 11 |

---

## 1. Threat model (summary)

| Asset | Threat | Impact |
|---|---|---|
| Protected evidence | Leak to wrong audience or wrong user | Severe |
| Generated deliverables | Leak via hidden metadata, notes, links | Severe |
| Credentials in sources | Copied into output | Severe |
| Local model data | Exfiltration through inference request | Severe |
| Filesystem | Arbitrary read via URL or parser | High |
| Network | SSRF to internal services | High |
| Prompt | Injection that changes agent behaviour | High |
| Audit trail | Tampering to hide actions | High |
| Availability | Unbounded job or disk exhaustion | Medium |

Adversaries considered: an accidental internal user, a malicious document author, a
malicious web page, a compromised local process, and a curious user without clearance.

**Not claimed:** protection against a fully compromised administrator OS account, or
against a user with read access to the raw data directory. DYNAMISM is local-first; file
system permissions and full-disk encryption are the outer layer, and that is stated
plainly in the UI.

---

## 2. Assets, trust zones, and flow

```mermaid
flowchart TB
    subgraph Z0["Zone 0 — Untrusted"]
        WEBEXT["Web pages"]
        FILES["Uploaded files"]
        PROMPTS["User instructions"]
    end
    subgraph Z1["Zone 1 — Containment (no network)"]
        PARSER["Parser worker"]
        FETCHER["Fetcher (egress-only, allowlist)"]
        SKILLSCR["Skill scripts"]
    end
    subgraph Z2["Zone 2 — Trusted application"]
        API["API + policy engine"]
        EVID["Evidence builder"]
        ORCH["Orchestrator"]
        VER["Verification"]
        REV["Review"]
        EXP["Export"]
    end
    subgraph Z3["Zone 3 — Protected state"]
        CES[("CES protected rows")]
        BLOB[("Blob store")]
        AUD[("Audit log, append-only")]
        KEY[("Key material / OS keychain")]
    end
    subgraph Z4["Zone 4 — Local inference"]
        GW["Model Gateway"]
        RT["Runtime"]
    end
    WEBEXT -->|"validated, size-capped"| FETCHER
    FILES --> PARSER
    PROMPTS --> API
    FETCHER --> API
    PARSER --> API
    SKILLSCR --> ORCH
    API --> CES
    API --> BLOB
    API --> KEY
    EVID --> CES
    ORCH --> GW
    VER --> GW
    GW --> RT
    API --> AUD
    REV --> AUD
    EXP --> AUD
```

**Egress rule:** only `FETCHER` can create outbound network connections, only for a
user-approved URL, only to a public address, and only when the workspace permission
`net.fetch` is on. The gateway, parsers, orchestrator and renderers have no network
capability.

---

## 3. Classification model

### 3.1 Sensitivity levels (ordered)

| Rank | Label | Meaning | Default audience |
|---|---|---|---|
| 0 | `PUBLIC` | Safe for anyone | Public |
| 1 | `INTERNAL` | Staff only | Management, Technical |
| 2 | `CONFIDENTIAL` | Need to know | Technical, Internal |
| 3 | `HIGHLY_RESTRICTED` | Named persons only | Restricted |

### 3.2 Sensitivity categories (orthogonal, non-ordered)

`PERSONAL_DATA`, `CREDENTIALS`, `SENSITIVE_INFRASTRUCTURE`, `LEGAL_PRIVILEGED`,
`FINANCIAL`, plus custom labels defined by the workspace.

A resource has **one level** and **zero or more categories**. Rules:

- `CREDENTIALS` and `PERSONAL_DATA` are always handled at the highest level for release
  decisions, regardless of the declared level.
- `HIGHLY_RESTRICTED` may not appear in an output whose audience is below it, ever.
- Categories raise the handling requirement, never lower it.

### 3.3 Label assignment

| Source | Can set | Notes |
|---|---|---|
| Policy | Yes | Rules on project, source path, MIME, entity types |
| User | Yes, with reason | Override up or down; down requires `declassify` permission |
| Model (`gov.classification`) | Suggestion only | Must be accepted by user or policy to take effect |
| Inheritance | Effective max of parents | Computed, never stored as the only label |

Model suggestions do not take effect by themselves. This is the core "AI proposes, policy
decides" rule.

---

## 4. Audience vs authorisation

**Audience** is a *destination profile*: who will read the output, what they already know,
what detail they need. **Authorisation** is a *right*: may this principal cause this
information to be disclosed.

They are different questions with different inputs:

```text
written_for(audience)  = f(task, user choice)
may_include(data, audience, principal) = g(classification(data), clearance(principal),
                                           disclosure_policy(project), purpose, audience)
```

A user may choose the audience "Restricted" and still not be allowed to produce it,
because they lack clearance. A user with clearance may choose the audience "Public", and
the system will still filter restricted evidence out of that output.

```python
def may_include(evidence, audience, principal, policy) -> Decision:
    if evidence.effective_level > clearance(principal):
        return Deny("CLEARANCE")
    if evidence.effective_level > audience.max_level:
        return Deny("AUDIENCE_LEVEL")
    if "CREDENTIALS" in evidence.categories and not policy.secrets_in_output:
        return Deny("SECRETS_IN_OUTPUT")
    if not policy.allows(evidence, audience):
        return Deny("DISCLOSURE_POLICY")
    return Allow()
```

Every denial is recorded with a reason code on the evidence projection, so a reviewer can
see *why* something is missing without seeing the content.

---

## 5. Disclosure pipeline

```mermaid
flowchart LR
    CES[("Protected CES")] --> SEL["1. Select by evidence role<br/>and task scope"]
    SEL --> CLR["2. Clearance filter<br/>(principal)"]
    CLR --> AUD["3. Audience level filter"]
    AUD --> CAT["4. Category policy<br/>secrets, PII, infrastructure"]
    CAT --> TRANS["5. Transforms<br/>redact · mask · generalise · pseudonymise"]
    TRANS --> PROJ["6. Projection bundle<br/>+ withheld manifest"]
    PROJ --> AGENT["Writer agent"]
    AGENT --> DRAFT["Draft"]
    DRAFT --> SCAN["7. Post-generation scan"]
    SCAN -->|"hit"| FIX["Repair or block"]
    SCAN -->|"clean"| OUT["Section output"]
    TRANS -.->|"transform log"| AUDIT["Audit + verification report"]
```

### 5.1 Transforms

| Transform | Example | Reversible? | Notes |
|---|---|---|---|
| Redact | remove the sentence | No | Recorded as a count, not content |
| Mask | `sk-...***` | No | Preserves shape only |
| Generalise | "10.2.3.14" → "an internal host" | No | Preferred for public output |
| Pseudonymise | "Acme Corp" → "Vendor A" | Within-session mapping | Stable per task, never leaves the task |
| Aggregate | "three affected servers" | No | For counts and ranges |
| Delay | "recently" instead of a date | No | For time-sensitive disclosure |

Each transform is deterministic where possible, is applied at evidence level, and is
logged with `evidence_id`, `transform`, `reason`, `policy_version`.

### 5.2 Protected pre-generation gate

Before a writer agent receives a bundle, the orchestrator asserts:

1. All items pass the audience and clearance filters.
2. The bundle's max level ≤ the deliverable's target level.
3. Withheld count is recorded.
4. If zero evidence survives and the deliverable requires evidence, the step does not run
   and returns `INSUFFICIENT_EVIDENCE_FOR_AUDIENCE`.

---

## 6. Release controls (fail closed)

Before a version can become `EXPORT_READY`:

| Gate | Check | Cannot run → |
|---|---|---|
| G1 | Evidence linkage: every FACT claim has support | Block |
| G2 | Contradiction: no unresolved contradiction in a FACT claim unless policy allows | Block if policy says so |
| G3 | Secret scan on rendered text and metadata | Block |
| G4 | PII scan per audience policy | Block for PUBLIC |
| G5 | Hidden content check (notes, metadata, comments, off-slide, hidden sheets) | Block |
| G6 | Link check: external links stripped or allow-listed for PUBLIC | Block |
| G7 | Filename and title check | Block |
| G8 | Classification ceiling check | Block |
| G9 | Cross-audience leak check (if sibling outputs exist) | Warn or block per policy |
| G10 | File integrity: output file parses with its target library | Block |
| G11 | Human approval present for the exact version and hash | Block |

**Fail-closed:** if a scanner errors, times out, or its model is unavailable, the gate
result is `UNKNOWN`, and `UNKNOWN` blocks export when the gate is mandatory. The UI names
the gate and the recovery action.

---

## 7. Scanners and detectors

All local, all replaceable.

| Detector | Method | Phase | False-positive policy |
|---|---|---|---|
| Secret detection | Pattern set (API keys, private keys, tokens, connection strings) + entropy heuristic | 03 (patterns), 10 (full) | Blocking for `CREDENTIALS`; reviewer can confirm a false positive with reason |
| PII detection | Regex for emails, phones, national IDs, plus a local NER model | 10 | Audience-dependent |
| Sensitive infrastructure | IP ranges, internal hostnames, AD domain patterns, cloud ARNs | 10 | Blocking in PUBLIC |
| Prompt injection | Pattern list + delimiter checks + model check (advisory) | 03 | Warn, not block, at ingestion |
| Malware | Optional local ClamAV | 03 | Warn; absence is stated |
| Unsafe links | Scheme check, punycode homograph warning, allow-list | 11 | Strip or block |
| Metadata/hidden content | Parser findings + renderer inspection | 11 | Block for PUBLIC |
| Cross-audience leak | Compare term sets of sibling outputs, restricted terms masked | 10 | Block for PUBLIC when a match has sufficient length and rarity |

Detectors are versioned. A finding records the detector ID and version so a later change
can be explained.

---

## 8. Identity, sessions, RBAC and ABAC

### 8.1 Identity (phased)

| Phase | Identity |
|---|---|
| 02–11 | One local account; optional passphrase; session token in an `HttpOnly`, `SameSite=Strict` cookie; CSRF token on mutations |
| 12 | Multiple local users; roles; optional OS-level integration |

There is no remote authentication in Phases 01–12. Any document that mentions "verified
identity" describes the designed model; locally, identity is possession of the OS account
plus the app passphrase. This limitation is stated in the UI, not hidden.

### 8.2 RBAC

| Role | Key permissions |
|---|---|
| Owner | `model.manage`, `skill.manage`, `policy.manage`, `user.manage`, all reads |
| Analyst | `task.create`, `source.read` (own clearance), `deliverable.create` |
| Reviewer | `review.comment`, `review.approve` (within clearance) |
| Security officer | `classification.set`, `policy.manage`, `audit.read`, `export.block` |
| Viewer | read-only of approved deliverables at or below clearance |

### 8.3 ABAC attributes

`principal.clearance`, `principal.purpose`, `resource.classification`,
`resource.categories`, `resource.project`, `resource.owner`, `env.time`,
`policy.version`. Decisions use the policy object, not ad-hoc `if role == ...` checks.

### 8.4 Single enforcement point

```python
@dataclass(frozen=True)
class Decision:
    allow: bool
    reason: str          # machine code
    obligations: tuple   # e.g. ("redact:secrets", "log:access")
```

`PolicyEnforcer.enforce(principal, action, resource)` is the only way to get a `Decision`.
Route handlers call it, repositories do not enforce (they receive already-authorised
queries), and a route-census test asserts every route calls it exactly once.

---

## 9. Data protection at rest and in transit

| Concern | Phase 02–11 | Notes |
|---|---|---|
| Local transport | Loopback HTTP; no TLS needed for `127.0.0.1` | Stated in docs; TLS is a later option |
| Encryption at rest | Optional AES-256-GCM for blobs and the database, key from OS keychain or passphrase-derived (Argon2id) | Opt-in at workspace creation; documented consequence if lost |
| Key storage | OS keychain (`keyring`); never in config files or logs | Startup check refuses weak file permissions |
| Backups | Copy DB + blobs while stopped; encrypted if encryption is on | Restore path tested in Phase 02 |
| Logs | Local only, allow-listed fields, rotation, canary test | No content |
| Temp files | Per-job temp dir, deleted on completion; startup sweep | Never in the project folder |

---

## 10. Privacy controls

| Control | Behaviour |
|---|---|
| No telemetry by default | Zero outbound analytics. If ever added, opt-in, content-free, inspectable. |
| No cloud AI | Enforced by the gateway boundary and a network test |
| Data minimisation to agents | Context builder sends only what the task needs |
| Purpose binding | A task declares a purpose; disclosure policy may use it |
| Retention | Per-project retention for sources, evidence, deliverables, and audit (see STORAGE_AND_DATA_LIFECYCLE.md) |
| Right to delete | Hard delete of content; audit rows retained as metadata-only tombstones with content hashes |
| Export control | Only approved versions at or below the principal's clearance |

---

## 11. Audit

`AuditEvent` is append-only. Fields:

```text
id, occurred_at, actor_id, actor_role, action, resource_type, resource_id,
project_id, task_id, outcome (allow|deny|error), reason_code,
policy_version, request_id, ip (127.0.0.1), user_agent_family,
metadata (allow-listed: ids, counts, hashes — never text)
```

Required events: `access.denied`, `classification.changed`, `policy.changed`,
`source.deleted`, `deliverable.approved`, `deliverable.approval_revoked`,
`export.blocked`, `export.completed`, `download.completed`, `model.registered`,
`model.disabled`, `skill.enabled`, `skill.disabled`.

Tamper resistance: the app DB role has no UPDATE/DELETE on the audit table. Each row
carries `prev_hash` and `row_hash` chaining to the previous row (a local hash chain).
Verification tool: `dynamism audit verify` recomputes the chain.

The hash chain detects casual tampering; it does not resist an attacker who rewrites the
whole chain with the app's key. That limitation is documented (RSK-007).

---

## 12. Security test plan

| ID | Test | Type |
|---|---|---|
| SEC-01 | SSRF matrix (see ingestion IN-01) | automated, blocking |
| SEC-02 | Path traversal via filename (`../`, absolute, UNC) | automated, blocking |
| SEC-03 | XXE and entity expansion | automated, blocking |
| SEC-04 | Parser fuzzing corpus (PDF, DOCX, XLSX, XML) | automated, phase gate |
| SEC-05 | Restricted evidence never in a public projection (property test over random policies) | automated, blocking |
| SEC-06 | Canary secret in source never appears in public or management output | automated, blocking |
| SEC-07 | Canary secret never appears in logs | automated, blocking |
| SEC-08 | No outbound connection in a full task run | automated, blocking |
| SEC-09 | Hidden PPTX notes not exported | automated, blocking |
| SEC-10 | DOCX comments and metadata absent from public export | automated, blocking |
| SEC-11 | Cross-audience term leak detector fires on a planted term | automated |
| SEC-12 | Route census: every route calls the enforcer | automated |
| SEC-13 | Audit immutability: UPDATE/DELETE denied | automated |
| SEC-14 | Fail-closed: scanner timeout blocks export | automated |
| SEC-15 | Prompt injection fixture across agents | automated |
| SEC-16 | Approval binding: approval for hash H does not approve hash H' | automated |
| SEC-17 | CSRF: mutation without token rejected | automated |
| SEC-18 | Session fixation and cookie flags | automated |
| SEC-19 | Disk exhaustion handled without data loss | automated |
| SEC-20 | Backup/restore round-trip integrity | automated |

Manual per phase gate: keyboard-only walkthrough, screen-reader pass on review, and a
review of the audit log for the phase's own test actions.

**No claim of "zero leakage".** The claim is: a defined set of controls, each with a test,
plus defence in depth and fail-closed release.

---

## 13. Residual risks

| Risk | Why it remains | Mitigation |
|---|---|---|
| OS-level compromise | Local app cannot defend a compromised account | Full-disk encryption, OS permissions, guidance |
| Model hallucinated leak | A model may recombine; output scan catches most | Post-generation scan + human review |
| Detector false negatives | Pattern-based detectors miss novel formats | Layered detection, review, reversible block with reason |
| Semantic leak in paraphrase | A fact reworded may not match a term list | Cross-audience review by a governance agent + human |
| Hash chain rewrite | Local attacker with write access | Documented; offsite backup option |

Full entries in RISK_REGISTER.md.

---

## 14. Research integration

**Supply chain controls added.** OSV-Scanner, Bandit, pip-audit, Gitleaks, OpenSSF
Scorecard and ModelScan enter CI and the model intake path. ModelScan is a gate, never a
proof: published evaluations report missed malicious models `[C]`. See
[SECURITY_TOOLING_RESEARCH.md](SECURITY_TOOLING_RESEARCH.md).

**Skill and extension intake.** The seven-state quarantine pipeline in
[SOFTWARE_SUPPLY_CHAIN_SECURITY_RESEARCH.md](SOFTWARE_SUPPLY_CHAIN_SECURITY_RESEARCH.md) §4
is normative. No step may be skipped for a trusted vendor.

**Injection defence, honestly stated.** Provenance marking and tool-free reading contexts
are adopted. Full capability-tracking systems (CaMeL) are deferred because reported
utility loss is large `[R]`/`[C]`. The product does **not** claim injection is solved;
SEC-21 states the residual risk.

**Rejected tools.** Snyk Agent Scan is rejected because its analysis requires a cloud API
`[C]`. Pipelock is a design reference only, because its core is Apache-2.0 but its
enterprise directory is ELv2 `[V]`.

New controls: `SEC-21` residual injection risk documented per feature; `SEC-22` every
approved skill and model has a stored SHA-256 and an approver; `SEC-23` a revoked artefact
cannot be selected (tested).

---

## 15. Assistant security (added by the chatbot workstream)

### 15.1 New attack surface

The assistant adds four surfaces that did not exist before:

| Surface | Threat | Control |
|---|---|---|
| Retrieved product text | A hostile string in a document becomes an instruction | Passages are quoted and marked untrusted; the assistant has no action tool that acts on passage text |
| Conversation input | A user asks the assistant to bypass a control | The assistant has no release capability; refusals come from the policy layer |
| Action proposal | The model proposes one action and calls another | Argument hash bound to a UI-issued confirmation token |
| Cross-project context | A question pulls content from another project | `project_id` predicate on every query, plus a canary test |

There is **no** MCP server and no third-party tool catalogue in the assistant. Tool
definitions come from our own repository, so tool poisoning and rug pulls from external
servers are out of scope by construction. Published work on MCP shows why this matters:
hosts must implement consent and authorisation themselves, and tool descriptions from
untrusted servers are untrusted.

### 15.2 Least privilege

| Rule | Detail |
|---|---|
| Identity | The assistant acts as the user's principal, never as the system |
| Tool budget | Three to eight retrieved tools per turn, each declared with an effect class |
| No code execution | No `eval`, no generated SQL, no generated JavaScript, no shell |
| Confirmation | Every `MUTATE` action needs a token bound to the argument hash |
| Scope | Read tools take an object ID; they never take a free-text query over all projects |
| Refusal | A denial names the missing permission, never the policy internals |

Published evidence supports a small allowlist over a large tool surface: allowlisted,
task-conditioned tool sets reduce attack success substantially, while general alignment
does not reliably produce least-privilege tool choice.

### 15.3 Assistant controls

| ID | Control |
|---|---|
| SEC-24 | No assistant route reaches approval, export, classification or install |
| SEC-25 | Every assistant read passes the policy enforcer, and a route-census test proves it |
| SEC-26 | Retrieved passages are marked untrusted in the prompt; a test checks the marker |
| SEC-27 | An assistant action needs a confirmation token bound to the argument hash |
| SEC-28 | No conversation content crosses a project boundary; canary test on every release |
| SEC-29 | Conversation retention and deletion are enforced by the retention job, with audit rows kept content-free |
| SEC-30 | The assistant cannot state a security decision; it reads the decision from the security module |

### 15.4 Residual risk

Prompt injection through retrieved documentation is **not solved**. A poisoned document
could still make the assistant say something wrong. The limits are: no action tool that
reads passage text, human review before release, and a documented residual risk per
feature (SEC-21). The product does not claim otherwise.

Assistant design: [CHATBOT_SYSTEM_ARCHITECTURE.md](CHATBOT_SYSTEM_ARCHITECTURE.md).
Action rules: [CHATBOT_NAVIGATION_AND_ACTION_REGISTRY.md](CHATBOT_NAVIGATION_AND_ACTION_REGISTRY.md).
