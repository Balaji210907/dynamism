# Security Tooling Research

Status: **research**, checked 2026-12-13. Nothing installed.
Related: [SECURITY_AND_PRIVACY_ARCHITECTURE.md](SECURITY_AND_PRIVACY_ARCHITECTURE.md),
[SOFTWARE_SUPPLY_CHAIN_SECURITY_RESEARCH.md](SOFTWARE_SUPPLY_CHAIN_SECURITY_RESEARCH.md).

## 1. The category mistake to avoid

`[A]` The market mixes five different things under "security tooling". A product that
picks one and expects the others to be covered will be wrong:

| Class | Question it answers | Examples |
|---|---|---|
| Inventory | What is inside this artefact? | Syft, pip freeze, `npm ls` |
| Scanner | Is there a known defect or secret? | OSV-Scanner, Trivy, Grype, Bandit, Semgrep, Gitleaks |
| Posture scorer | Are the project's practices sound? | OpenSSF Scorecard, deps.dev |
| Malicious-code detector | Is this package or skill hostile? | GuardDog, ModelScan, SkillSpector |
| Runtime control | What is this process allowed to do now? | Pipelock, OS sandbox, egress proxy |

DYNAMISM needs all five, at different points. A scanner cannot enforce a permission, and
a sandbox cannot tell you that a dependency is unmaintained.

## 2. Tool records

### OpenSSF Scorecard

- Repo https://github.com/ossf/scorecard, Apache-2.0 `[V]`, action `ossf/scorecard-action` `[V]`.
- Scores about 18 checks of repository practice, 0–10 each `[M]`.
- Reads repository metadata through a provider API; also calls OSV and package registries
  for some checks, so it is not fully offline `[M]`.
- Use in DYNAMISM: screening signal in the research pipeline, never a gate on its own.
- Decision: **ADOPT** (CI + research intake).

### OSV.dev and OSV-Scanner

- Repo https://github.com/google/osv-scanner, Apache-2.0 `[V]`; API `https://api.osv.dev/v1` `[V]`.
- Version-accurate advisories across ecosystems; reads lockfiles and SBOMs `[M]`.
- Data dumps are published, so a local mirror is possible `[M]`.
- Decision: **ADOPT**. Primary vulnerability source for Python and npm dependencies.

### deps.dev

- API `https://api.deps.dev/v3` `[V]`, repo https://github.com/google/deps.dev (Apache-2.0) `[V]`.
- Hosted dependency graph, licence and advisory enrichment; not self-hostable `[V]`.
- Decision: **ADOPT** for metadata only; no project content is sent.

### ClearlyDefined

- Service at https://api.clearlydefined.io, licence metadata cache `[V]`.
- Rate limits documented: 2,000 requests/minute general, 250/minute for POST definition
  and notice endpoints `[V]`.
- Licence of the service repositories unverified `[U]`.
- Decision: **EXPERIMENT**. Useful for licence curation, but not a dependency.

### Trivy

- Repo https://github.com/aquasecurity/trivy, licence usually Apache-2.0 `[U]`.
- One binary: vulnerabilities, misconfiguration, secrets, licences, SBOM `[M]`.
- Requires network for database updates unless mirrored; `--offline-scan` exists `[M]`.
- Sends an update-check request unless disabled `[M]`.
- Decision: **ADAPT**. Use only with a mirrored database and telemetry disabled.

### Syft and Grype

- Repos https://github.com/anchore/syft, https://github.com/anchore/grype, Apache-2.0 `[V]`.
- Syft inventories, Grype matches against vulnerability data; Grype runs locally and
  warns that CPE fallback matching can produce false positives `[M]`.
- Decision: **ADAPT**. Use for release artefacts, not for every commit.

### Semgrep CE

- Engine LGPL-2.1 `[V]`; the maintainer's rule packs are under a proprietary rules licence
  restricted to internal business use `[V]`.
- Community rules exist but have no quality guarantee `[A]`.
- Windows support is beta-class `[M]`.
- Decision: **EXPERIMENT**. Our own small rule set is preferable to a licensed rule pack.

### Bandit

- Repo https://github.com/PyCQA/bandit, Apache-2.0 `[V]`.
- Python AST linter, fully offline, SARIF output, baseline mode `[M]`.
- Decision: **ADOPT** in CI. Cheap and deterministic.

### pip-audit

- Repo https://github.com/pypa/pip-audit, Apache-2.0 `[V]`.
- Audits installed packages or lockfiles against PyPI advisories or OSV `[M]`.
- Decision: **ADOPT**.

### Gitleaks

- Repo https://github.com/gitleaks/gitleaks, MIT `[V]`.
- Secret scanning across git history and files; the maintainer states the tool is feature
  complete and future work moves to a successor `[V]`.
- Decision: **ADOPT** now; re-check at the next phase gate (staleness risk).

### Presidio

- Repo moved to https://github.com/data-privacy-stack/presidio, MIT `[V]`; no longer an
  official Microsoft product `[V]`.
- PII detection and anonymisation, local, plugin recognisers `[M]`.
- Project states it cannot guarantee finding all sensitive information `[V]`.
- Decision: **EXPERIMENT** for the disclosure pre-check; never the only control.

### GuardDog

- Repo https://github.com/DataDog/guarddog, Apache-2.0 `[V]`.
- Detects malicious packages with YARA rules and metadata heuristics `[M]`.
- Needs to download packages to inspect them, unless fed local source `[M]`.
- Decision: **EXPERIMENT** in skill and dependency intake.

### ModelScan

- Repo https://github.com/ProtectAI/modelscan, Apache-2.0 `[V]`.
- Reads model files without executing them and flags unsafe operators `[M]`.
- Known limits: signature-based, and a published evaluation found known malicious models
  it missed `[C]`.
- Decision: **ADOPT** as a gate for any downloaded weight file, with the limit documented.

### Snyk Agent Scan (formerly MCP-Scan)

- Repo https://github.com/snyk/agent-scan, Apache-2.0 `[V]`.
- Finds agent configs, MCP servers and skills; checks tool poisoning and injection `[M]`.
- Analysis step requires a Snyk token and sends tool names and descriptions to Snyk `[C]`.
- Decision: **REJECT**. A cloud call in the skill intake path breaks the local-only rule.

### NVIDIA SkillSpector

- Repo https://github.com/NVIDIA/SkillSpector, Apache-2.0 `[V]`, v2.13.9 on 2026-12-04 `[V]`.
- Static patterns plus AST, taint and YARA; optional LLM stage `[M]`.
- Decision: **EXPERIMENT**. Best available local skill scanner, but coverage is unproven.

### Pipelock

- Repo https://github.com/pipelab-org/pipelock, Apache-2.0 core with an ELv2 enterprise
  directory `[V]`.
- Runtime proxy between agent and network; inspects HTTP, WebSocket, MCP and A2A traffic `[M]`.
- Decision: **LEARN FROM**. Its egress-mediation model informs our worker design; the
  product itself is more than we need in Phase 02.

## 3. What the scanners do not cover

| Risk | Covered by | Gap |
|---|---|---|
| Known dependency CVE | OSV, Grype, pip-audit | Needs a database and a lockfile |
| Malicious package | GuardDog, ModelScan | Heuristic; false negatives exist |
| Malicious skill | SkillSpector, SkillShield | Prompt-level attacks are hard to detect |
| Prompt injection at runtime | nothing reliable | Mitigation is architectural (see §4) |
| Data exfiltration | egress control | Requires all traffic to pass one door |
| Secret leakage | Gitleaks, Presidio | Detection, not prevention |
| Licence breach | ClearlyDefined, manual review | Metadata is incomplete |

## 4. Injection defence: what the evidence supports

`[R]` Research results, with the caveat that each was measured on its authors' setup:

- **Spotlighting** marks untrusted text with delimiters, datamarking or encoding and
  reports attack success below 2% on tested models `[R]` (arXiv 2403.14720, 2024-03).
- **CaMeL** separates control flow from untrusted data and enforces capabilities; it
  solves 77% of AgentDojo tasks with provable security, against 84% undefended `[R]`
  (arXiv 2503.18813, 2025-03). Independent evaluations report a large utility drop and
  several times the token cost `[C]`.
- **StruQ** and **SecAlign** are training-time defences; they require fine-tuning, which
  a local product cannot assume for arbitrary user models `[R]`.

Practical rule for DYNAMISM `[A]`: apply the cheap architectural defences now
(delimit and datamark untrusted text, keep a no-tools reading context, treat tool
descriptions as untrusted, require approval for any side effect) and do not claim that
injection is solved.

## 5. Proposed security gate sequence for skill and dependency intake

```mermaid
flowchart LR
    A["Candidate"] --> B["Quarantine<br/>no execution"]
    B --> C["Source and install-script review"]
    C --> D["ModelScan / GuardDog / SkillSpector"]
    D --> E["Licence check"]
    E --> F["Dependency + OSV check"]
    F --> G["Permission diff vs manifest"]
    G --> H["Sandbox run with no network"]
    H --> I["Functional test"]
    I --> J{"Human approval"}
    J -->|yes| K["Versioned registry<br/>with hash"]
    J -->|no| L["Rejected record"]
```

No step may be skipped for a "trusted" vendor. The registry records the hash and the
approver (see [SOFTWARE_SUPPLY_CHAIN_SECURITY_RESEARCH.md](SOFTWARE_SUPPLY_CHAIN_SECURITY_RESEARCH.md) §6).

## 6. Limits

- No tool was executed; behaviour is documentary.
- Vendor statistics are not reproduced as our findings.
- Several licences remain unverified (Trivy, ClearlyDefined service, OCRmyPDF).
- Coverage gaps in skill scanners are reported by vendors themselves and are not measured
  by us.

## 7. Open questions

| ID | Question |
|---|---|
| Q-085 | Do we require a mirrored OSV database for offline operation, or allow fetch-on-demand? |
| Q-086 | Is Semgrep CE with our own rules worth the LGPL obligation? |
| Q-087 | Which tool gates model files: ModelScan alone, or ModelScan plus hash allow-list? |
