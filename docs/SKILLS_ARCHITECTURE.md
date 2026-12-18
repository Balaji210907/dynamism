# DYNAMISM — Skills Architecture

| Field | Value |
|---|---|
| Document | SKILLS_ARCHITECTURE.md |
| Version | 1.0.0 (Phase 01) |
| Status | Specified |
| Implements | C14, C15 |
| Phase | 07 |

---

## 1. What a skill is

A **skill** is a reusable capability package: instructions, optional reference material,
optional scripts, and a manifest that declares what it needs and what it may not do.

A skill is *not* a model. Many skills share one model through the router. A skill is also
*not* an agent: an agent is a role in a workflow; a skill is reusable expertise an agent
applies.

| Concept | Granularity | Example |
|---|---|---|
| Model | Weights on disk | `qwen2.5-14b` |
| Skill | Reusable expertise | `cybersecurity.analysis` |
| Agent | Workflow role with I/O contract | `content.cybersecurity_analysis` |
| Deliverable | Output definition | `security_assessment_report` |

One agent may use several skills. One skill may be used by several agents and
deliverables.

---

## 2. Three activation modes

```mermaid
flowchart LR
    T["Task composed"] --> D["Auto detection<br/>source + instruction + deliverable"]
    D --> S["Suggested skills<br/>(reason shown)"]
    U["User action"] --> M["Manual toggle"]
    U --> X["Explicit @mention in instruction"]
    S --> A{"Resolution"}
    M --> A
    X --> A
    A -->|"explicit wins"| R["Resolved skill set<br/>activation recorded"]
    A -->|"user deselected"| N["Suppressed<br/>not re-added automatically"]
```

| Mode | Trigger | Rule |
|---|---|---|
| `AUTO` | Detector scores a skill above threshold | Proposal only. Added automatically **only if the user enabled auto-add**, otherwise suggested. |
| `MANUAL` | User clicks a skill | Always honoured unless it conflicts (dependencies, permissions). |
| `EXPLICIT` | `@SkillName` in the instruction | Always honoured. Cannot be removed by auto-detection. Must be resolvable, or the task shows an error at plan time. |

**Precedence:** explicit > manual > auto. If the user deselects a skill, auto-detection
records it as suppressed for that task and does not re-add it. The plan shows
`Suppressed by you` so the choice is never silent.

### 2.1 Auto-detection design

- Signals: deliverable type, source MIME types, detected entities (CVE, IOC, financial
  term), instruction keywords, project defaults.
- Method: a deterministic rule table first (fast, explainable), then optional embedding
  similarity over skill descriptions.
- Output: at most 5 suggestions, each with a one-sentence reason and a confidence band
  (strong / possible). No numeric precision is shown, because it would be false.
- Never auto-adds a skill with a permission the task lacks.
- The detector is recorded in the plan: `auto_added`, `suggested_only`, `suppressed`.

---

## 3. Skill package layout

```text
skills/cybersecurity-analysis/
├── skill.yaml                 # manifest, normative
├── instructions.md            # the expertise text given to the model
├── references/                # optional: frameworks, checklists (local files)
│   ├── mitre-mapping.md
│   └── disclosure-checklist.md
├── scripts/                   # optional: deterministic helpers (sandboxed)
│   └── ioc_normalise.py
├── schemas/
│   ├── input.json
│   └── output.json
├── fixtures/
│   ├── sample-incident.md
│   └── expected-findings.json
└── tests/
    └── test_skill.py
```

Rules:

- `skill.yaml` is the only entry point. Nothing else is executed unless declared.
- `scripts/` run in the same sandbox as parsers: no network, no arbitrary file access,
  CPU/time/memory limits, and only the declared input on stdin.
- `references/` are read-only text given to the model as context, subject to token budget.
- A skill with no `tests/` cannot reach `ACTIVE`.

---

## 4. Manifest schema (normative)

```yaml
id: cybersecurity.analysis
name: Cybersecurity Analysis
version: 1.0.0
status: active                 # draft | active | deprecated | disabled
description: >
  Analyses cybersecurity documents and extracts evidence-backed security findings.
  Every finding must reference source evidence; unsupported findings are reported as gaps.
author: dynamism-core
licence: Apache-2.0
capabilities:                  # conceptual outputs, used for discovery
  - threat_identification
  - vulnerability_analysis
  - ioc_extraction
  - risk_assessment
requires:                      # runtime capabilities from the Model Router
  models:
    - capability: text_generation
      min_context_tokens: 8192
    - capability: information_extraction
      must_support_json: true
skills_required: []            # other skills this one needs
skills_conflicts: [marketing.copywriting]   # mutually exclusive by design
inputs:
  schema: ./schemas/input.json
  required: [source_evidence, analysis_objective]
  optional: [audience_profile, framework_hint]
outputs:
  schema: ./schemas/output.json
  artifacts: [threat_findings, vulnerabilities, risk_summary]
context:
  evidence_roles: [SOURCE]
  max_evidence_items: 150
  max_input_tokens: 12000
permissions:
  external_network_access: false
  modify_source_evidence: false
  write_deliverables: false      # returns content; the agent writes
  tool_allowlist: [evidence.search, evidence.fetch_span]
limits:
  max_steps: 6
  max_total_tokens: 48000
  max_wall_clock_s: 240
verification:
  evidence_required: true
  unsupported_claims_allowed: false
  must_label_inference: true
activation:
  auto_detect: true
  detect_signals:
    file_types: [pdf, docx, txt, md]
    entity_types: [CVE, IOC, TECHNIQUE]
    keywords: [vulnerability, threat, incident, disclosure, exploit]
    deliverables: [security_assessment_report, incident_postmortem, threat_brief]
telemetry:
  record: [runs, successes, failures, avg_tokens]
  record_content: false
tests: ./tests
changelog:
  - version: 1.0.0
    date: 2026-01-01
    notes: Initial contract.
```

### 4.1 Validation rules

| Rule | Failure |
|---|---|
| Semver version, unique `id@version` | Schema error |
| `requires.models.capability` exists in the router | Load error |
| `permissions.external_network_access` must be `false` | Load error (no skill gets network) |
| `tool_allowlist` ⊆ tools the caller agent may use | Load error |
| `max_input_tokens` ≤ the requesting agent's token budget | Warning, then clamp |
| `skills_required` resolve and are not circular | Load error |
| `skills_conflicts` are not both active in one task | Task-level error at plan time |
| Input/output schemas compile and are strict | Load error |
| Tests exist and pass | Cannot reach `active` |

---

## 5. Explicit invocation parsing

Grammar inside the instruction composer:

```
@SkillName            bind skill with the exact display name (case-insensitive, spaces -> dots)
@namespace.skill      bind by id
@skill(args)          reserved; rejected in v1 with a clear message
```

Parsing rules:

1. Mentions are extracted before the instruction is sent anywhere.
2. A mention must resolve to an `active` skill, or to a `disabled` skill (which produces
   a task-level error: "Cybersecurity Analysis is disabled. Enable it in Skills Library.").
3. The mention text stays in the instruction for the model, but the binding is also passed
   structurally, so the skill is applied even if the model ignores the text.
4. Unknown mention → `SKILL_NOT_FOUND` at plan time; the user can fix it before running.
5. At most 8 explicit skills per task; more is almost certainly a mistake and slows the
   task.

---

## 6. Resolution algorithm

```text
resolve(task) -> SkillSet
  explicit = parse_mentions(instruction)
  manual   = task.selected_skills
  auto     = detect(task) filtered by:
               - not suppressed by the user
               - auto_add enabled
               - permissions available in this task
  candidate = explicit ∪ manual ∪ auto
  candidate = remove_conflicts(candidate, precedence: explicit > manual > auto)
  candidate = add_required_dependencies(candidate, precedence respected)
  candidate = drop_unavailable(candidate)  # capability or permission missing
  return SkillSet with per-skill activation mode and reason
```

Conflicts are resolved by precedence, never by silently dropping an explicit skill. If
two explicit skills conflict, the plan shows an error and asks the user to choose.

---

## 7. Skill permissions and the security boundary

A skill declares intent; the runtime enforces limits.

| Declared | Enforced by |
|---|---|
| `external_network_access: false` | Runtime has no network capability object at all |
| `modify_source_evidence: false` | No write handle to CES; returns content only |
| `tool_allowlist` | Tool registry checked before each call |
| Token/step/time limits | Enforced by the agent runtime, min(agent limit, skill limit) |
| Evidence scope | Context builder filters by classification and role |

**Enabling a skill never grants file, network or tool access.** The most a skill can do
is read the evidence bundle it is given and return text. Anything else needs a declared
tool that the *agent* was granted, and the skill can only use it if the agent's grant
includes it.

---

## 8. Catalogue (initial set)

| ID | Purpose | Auto | Phase |
|---|---|---|---|
| `executive.summarisation` | Short, decision-oriented summaries | yes | 07 |
| `technical.analysis` | Deep technical explanation | yes | 07 |
| `cybersecurity.analysis` | Security findings from documents | yes | 07 |
| `threat.intelligence` | IOCs, TTPs, attribution caution | yes | 07 |
| `compliance.mapping` | Map content to a framework | yes | 09 |
| `risk.assessment` | Likelihood/impact framing | yes | 09 |
| `data.analysis` | Tables, trends, caveats | yes | 09 |
| `presentation.design` | Slide structure and hierarchy | yes | 09 |
| `social.writing` | Platform-aware short posts | yes | 09 |
| `accessibility.plain_language` | Simplify while preserving facts | yes | 09 |
| `localisation.translation` | Translate with term consistency | yes | 09 |
| `evidence.strictness` | Tighten claim-to-evidence linking | no | 10 |
| `disclosure.minimisation` | Remove unnecessary detail | no | 10 |

The catalogue is a registry: adding a skill is a folder + manifest + tests, not a code
change.

---

## 9. Acceptance tests

| ID | Test | Pass condition |
|---|---|---|
| SK-01 | Manifest validation | A skill declaring network access fails to load |
| SK-02 | Explicit binding | `@Cybersecurity-Analysis` binds the skill even with auto-detect off |
| SK-03 | Suppression respected | A deselected skill is not re-added by auto-detection |
| SK-04 | Conflict handling | Two conflicting explicit skills produce a plan-time error, not a silent pick |
| SK-05 | Permission clamp | A skill asking for 100k tokens inside a 32k agent budget is clamped and warned |
| SK-06 | Tool denial | A skill calling a tool outside its allowlist raises a policy violation |
| SK-07 | Dependency closure | A skill's required skills are added and marked `required_by` |
| SK-08 | Unknown mention | `@NoSuchSkill` fails at plan time with an actionable message |
| SK-09 | Detector explainability | Every suggestion has a reason string from the rule that fired |
| SK-10 | No content in telemetry | Skill telemetry contains counts only |

---

## 10. Open questions

| ID | Question |
|---|---|
| Q-036 | Do skills need a UI editor in Phase 07, or is filesystem-only enough? |
| Q-037 | Should skills be shareable as a signed bundle, and if so, how is trust established? |
| Q-038 | Can a skill ship a model requirement that forces a tier upgrade? |
| Q-039 | Is 8 explicit skills the right cap? |

---

## 11. Research integration

**Interchange format.** The manifest may carry a compatible `SKILL.md` folder. The Agent
Skills format is now a neutral standard under the Agentic AI Foundation `[V]`. Import maps
`name`, `description`, `license`, `compatibility` into our fields; everything security
relevant (permissions, limits, tests, provenance) is ours and has no equivalent in the
standard.

**Selection.** Auto-detection uses the hybrid pipeline in
[SKILL_DISCOVERY_AND_ROUTING_SPECIFICATION.md](SKILL_DISCOVERY_AND_ROUTING_SPECIFICATION.md):
explicit, exact, alias, metadata, BM25, embeddings, RRF, optional rerank, compatibility,
permission, then a reason record. Explicit selection is never overridden (SR-01).

**Intake.** No third-party skill may be loaded before the quarantine process in
[SOFTWARE_SUPPLY_CHAIN_SECURITY_RESEARCH.md](SOFTWARE_SUPPLY_CHAIN_SECURITY_RESEARCH.md) §4.
A skill with `network: any` is refused for Phase 02–07.

**Manifest additions.** `aliases`, `input_types`, `output_types`, `embedding_text`,
`provenance {source_url, commit, sha256}`, `approval {status, by, date}`.

New tests: `SK-11` a skill with no licence and no provenance cannot be approved;
`SK-12` a duplicate alias fails registry load; `SK-13` a revoked skill cannot run.

---

## 12. Skills in conversation (added by the chatbot workstream)

When the assistant prepares a task draft, it runs the **same** skill resolution pipeline
as the composer. There is no conversational shortcut.

| Rule | Detail |
|---|---|
| Recommendation | The plan card shows at most 5 suggested skills, each with a reason string |
| Explicit mention | `@Skill-Name` in chat binds that skill and records `activation = EXPLICIT` |
| Deselection | A skill the user removed in chat is never re-added automatically |
| Explanation | "Why this skill?" shows the matched metadata and the permission diff |
| Execution | A skill runs only inside a task, never in a chat turn |
| Permissions | The skill's grant is checked against the user's principal at planning time, not at chat time |
| No skill creation | The assistant cannot author, edit or install a skill |

`SK-14`: no skill may execute during a `chat.*` turn; a test asserts the assistant's
tool set contains no skill-run tool.
`SK-15`: a skill recommended in chat and then selected in the composer resolves to the
same `skl_` ID and version.

Resolution detail: [SKILL_DISCOVERY_AND_ROUTING_SPECIFICATION.md](SKILL_DISCOVERY_AND_ROUTING_SPECIFICATION.md).

---

## 13. Phase 07 implementation note

Implemented on 2026-12-15. Skill packages live in `skills/<name>/skill.yaml` (with
`instructions.md` for model-assisted skills). The registry is
`apps/api/dynamism/services/agents/registry.py`.

- **Lifecycle.** `DISCOVERED`, `QUARANTINED`, `VALIDATING`, `REGISTERED`, `ACTIVE`,
  `DISABLED`, `DEPRECATED`, `REJECTED` with an explicit transition map. The
  enable/disable choice is in `<data_dir>/agent_state.json`; manifests are not rewritten.
- **Activation rule.** Only a built-in skill with an in-process handler, approved
  provenance, completed licence review, a known implementation id and declared tests can
  start `ACTIVE`. An external skill is `QUARANTINED` and cannot be enabled; a built-in
  without declared tests stays `REGISTERED`; new files do not auto-activate.
- **Baseline skills (7).** `evidence.retrieval`, `claims.retrieval` (deterministic);
  `source.analysis`, `content.summarisation`, `evidence.claim_review`,
  `governance.quality_review` (model-assisted); `citation.attach` (deterministic).
  `evidence.retrieval` and `citation.attach` are reused by all four agents;
  `claims.retrieval` is optional for research and content agents.
- **Manifest security.** Strict Pydantic validation rejects write access, network access,
  filesystem access and non-in-process execution. Manifests also declare data access,
  tool allowlist, dependencies, compatibility, aliases, keywords, limits and tests.
- **Compatibility.** Skill must list the agent (or `*`), its tools must be allowed by the
  agent, and a model-assisted skill capability must match the agent's router capability.
  Model-assisted skills must have a non-empty capability declaration; runtime verifies
  it through the Model Router.
- **Resolution.** `EXPLICIT` (`@skill-id`) > `MANUAL` (request selection) > `AUTO`
  (keywords only, with `auto_add_skills=true`). Required agent skills are always included
  and disabled required skills block execution. Excluded skills stay suppressed. Each
  selected skill records id, version, activation and reason; suggestions are returned
  separately and never imply activation.
- **Invocation.** Skills execute in a bounded `SkillContext` with time/tool limits,
  policy checks, schema validation of inputs and outputs, and cancellation checks.
  Skill permissions are intersected with the agent allowlist; a skill gains no extra
  permission from its caller. Unknown/failed skills produce typed `BLOCKED`/`FAILED`.
- **Tests.** 61 Phase 07 tests cover lifecycle, manifests, compatibility, activation,
  reuse, failure, security and live execution. See `PHASE_07_IMPLEMENTATION_REPORT.md`.
