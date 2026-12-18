# DYNAMISM — Agent Architecture

| Field | Value |
|---|---|
| Document | AGENT_ARCHITECTURE.md |
| Version | 1.0.0 (Phase 01) |
| Status | Specified |
| Implements | C13, C16, C17, C18 |
| Phase | 07 (runtime + first agents), 08 (orchestration) |

---

## 1. What an agent is

An agent is a **versioned software component** with a typed contract. It is not a prompt.

| Aspect | Agent | Prompt |
|---|---|---|
| Identity | Stable ID + semantic version | Free text |
| Interface | Input and output JSON Schema | None |
| Capabilities | Declared, checked against the router | Implied |
| Permissions | Tool allowlist, context scope | None |
| Failure | Typed errors, retry policy | Undefined |
| Testing | Fixture-based contract tests | None |
| Audit | Every run recorded | None |

An agent **reuses** a model through the Model Router. We do not create a model per agent.

---

## 2. Execution model

```mermaid
sequenceDiagram
    participant O as Orchestrator
    participant REG as Agent registry
    participant P as Policy enforcer
    participant CTX as Context builder
    participant A as Agent runtime
    participant R as Model Router
    participant V as Validator
    O->>REG: resolve(agent_id, version)
    REG-->>O: manifest
    O->>P: can_run(agent, task, audience, evidence_scope)
    P-->>O: allow | deny(reason)
    O->>CTX: build(input, filtered evidence, skills)
    CTX-->>O: typed input + token estimate
    O->>A: execute(input, context, limits)
    loop up to max_steps
        A->>R: infer(capability, prompt, schema)
        R-->>A: output
        A->>V: validate against output schema
    end
    A-->>O: result | typed error
    O->>V: schema + policy validation of result
    V-->>O: accepted | rejected
```

The agent runtime enforces, for every agent:

1. **Step limit.** Default 8 model calls per run; hard cap from the manifest.
2. **Token limit.** Default 64k total tokens per run.
3. **Wall-clock limit.** Default 180 s interactive, 900 s batch.
4. **Tool limit.** Only allow-listed tools, each with its own limit.
5. **No side effects** except through declared tools and a returned result.
6. **No direct database writes.** Results go back to the orchestrator.
7. **No direct network.** No agent gets a network tool. Ever, in Phases 01–12.

---

## 3. Agent manifest (normative schema)

```yaml
id: cybersecurity.analysis
name: Cybersecurity Analysis
version: 1.2.0
family: content            # intelligence | content | governance
purpose: >
  Produces evidence-backed security findings from technical source material.
  Never invents CVEs, versions or indicators; flags gaps instead.
instructions_file: ./instructions.md      # versioned text, reviewed like code
model_requirements:
  capabilities: [text_generation, information_extraction]
  min_context_tokens: 16384
  preferred_tier: quality
  must_support_json: true
input_schema: ./schemas/input.json        # JSON Schema 2020-12
output_schema: ./schemas/output.json
skills:
  uses: [cybersecurity.analysis, ioc.extraction]
  may_invoke: false                        # agents cannot spawn other agents
context_permissions:
  evidence_roles: [SOURCE]
  classifications: [INTERNAL, CONFIDENTIAL, HIGHLY_RESTRICTED]
  max_evidence_items: 200
  allow_full_source_text: false
tool_permissions:
  - tool: evidence.search
    scope: current_task
    max_calls: 20
  - tool: evidence.fetch_span
    max_calls: 100
  - tool: ces.query_claims
    max_calls: 20
limits:
  max_steps: 8
  max_total_tokens: 64000
  max_wall_clock_s: 180
  max_output_tokens: 4096
verification:
  require_evidence_for_facts: true
  unsupported_claims_allowed: false
  output_must_cite: true
failure_policy:
  on_model_error: retry_once_then_fail
  on_schema_error: repair_once_then_fail
  on_missing_evidence: return_with_gaps            # never invent
logging:
  record: [model_calls, token_usage, timings, tool_calls, output_hash]
  never_record: [source_text, full_prompt]
tests:
  fixtures: ./fixtures/
  must_pass: [basic_findings, no_invention, injection_resistance, empty_source]
```

**Validation on load** (any failure = agent not loadable):

1. Manifest validates against `agent.schema.json`.
2. `id` is namespaced and unique; `version` is semver.
3. Declared capabilities exist in the router's capability set.
4. `classifications` is a subset of the labels the agent's family may see.
5. Each tool is in the tool registry and its scope is a subset of what the family allows.
6. `input_schema` and `output_schema` compile.
7. Intentional refusal: an agent cannot declare `external_network_access: true`.

---

## 4. Context builder (what an agent may see)

This is a security boundary, not a convenience.

```text
build_context(agent, task, audience, policy) -> AgentContext

1. Determine audience clearance and audience profile from the task.
2. Determine the disclosure policy version for the project.
3. Select evidence:
   - role in agent.context_permissions.evidence_roles
   - effective classification <= audience clearance
   - passes disclosure policy filters (redaction, generalisation)
4. Apply redaction transforms; record which spans were transformed.
5. Rank by relevance (local embeddings) and trim to max_evidence_items.
6. Produce a typed bundle:
   { instructions, evidence: [{id, text, location, classification, confidence}],
     claims: [...], constraints, deliverable_spec }
7. Return a token estimate and a manifest of what was included/withheld.
```

The bundle records withheld counts. The UI shows "3 restricted items withheld" to a
reviewer with clearance, and "content not available for this audience" to others. The
agent never sees the withheld text.

---

## 5. Agent families and catalogue

### 5.1 Intelligence agents (read, structure, never write deliverable prose)

| ID | Purpose | Capabilities | Phase |
|---|---|---|---|
| `intel.source_understanding` | Structure a source: topics, sections, summary | text_generation | 05 |
| `intel.evidence_extraction` | Extract verbatim evidence spans with locations | information_extraction | 05 |
| `intel.claim_extraction` | Propose claims and link to evidence | information_extraction | 05 |
| `intel.entity_extraction` | Persons, orgs, products, CVEs, IOCs | information_extraction | 05 |
| `intel.number_date_normalisation` | Quantities, units, dates | information_extraction | 05 |
| `intel.conflict_detection` | Propose contradictions | reasoning | 05 |
| `intel.context_analysis` | Background and implications with evidence | reasoning | 05 |

### 5.2 Content agents (produce deliverable sections)

| ID | Purpose | Phase |
|---|---|---|
| `content.executive_writing` | Briefs, memos, decision notes | 09 |
| `content.technical_writing` | Reports, runbooks, specifications | 09 |
| `content.cybersecurity_analysis` | Threat and vulnerability narrative | 09 |
| `content.presentation` | Slide outlines and speaker notes | 09 |
| `content.visual_communication` | Diagram specs, infographic content | 09 |
| `content.social_communication` | Short-form public posts | 09 |
| `content.audio_content` | Scripts and narration text | 09 |
| `content.video_content` | Scripts, storyboards, shot lists | 09 |
| `content.structured_data` | Tables, JSON, CSV schemas and rows | 09 |
| `content.operational_docs` | SOPs, checklists, incident records | 09 |
| `content.education` | Lessons, quizzes, learning objectives | 09 |
| `content.localisation` | Translation and locale adaptation | 09 |
| `content.accessibility` | Alt text, plain-language variants, captions | 09 |

### 5.3 Governance agents (check, never approve)

| ID | Purpose | Phase |
|---|---|---|
| `gov.classification` | Suggest labels with reasons | 10 |
| `gov.audience_analysis` | Check output fits the audience profile | 10 |
| `gov.security_review` | Find leakage, secrets, unsafe links | 10 |
| `gov.red_team` | Adversarial check: what could be misused | 10 |
| `gov.evidence_verification` | Judge claim support (advisory) | 10 |
| `gov.consistency` | Terminology and numeric consistency | 10 |
| `gov.disclosure_audit` | Compare outputs across audiences for leakage | 10 |
| `gov.quality_evaluation` | Rubric scoring | 10 |

**Governance agents produce findings. The release decision is deterministic code.**
No governance agent can approve, reject, declassify or bypass a gate. `gov.*` outputs
are `Finding` records with severity; the policy engine decides.

---

## 6. Output contract

Every agent returns:

```jsonc
{
  "status": "ok",                    // ok | partial | failed | refused
  "result": { /* validated against output_schema */ },
  "claims": [ {"text": "...", "evidence_ids": ["ev_..."], "kind": "FACT"} ],
  "findings": [ {"severity": "high", "code": "UNSUPPORTED_CLAIM", "target": "claim 3"} ],
  "usage": { "model_calls": 3, "total_tokens": 12043, "wall_ms": 8400 },
  "warnings": ["context_truncated"],
  "model_trail": [ {"capability": "text_generation", "model_id": "mdl_..."} ]
}
```

The orchestrator validates `result` against the schema. Unknown keys are rejected (no
silent extras). An empty result with `status: ok` is a schema failure unless the schema
allows it.

---

## 7. Prompt construction rules

Agents are prompts plus code, so prompt hygiene is code hygiene.

1. Instructions are versioned files. A change is a version bump and a test run.
2. Untrusted source text is always inside a delimited data block with a header stating
   it is data, not instructions.
3. The output schema is included in the prompt and enforced after.
4. Few-shot examples come from fixtures, never from the user's data.
5. No secrets, no file paths, no model names in prompts.
6. The system message states: do not invent citations; if evidence is missing, say so.
7. Prompt injection defence is layered: delimiting, instruction priority statement,
   output schema, post-hoc validation, and a content detector. No single layer is trusted.

---

## 8. Determinism and reproducibility

- Fixed `seed` where the runtime supports it. Where it does not, the run records
  `deterministic: false`.
- Temperature defaults: 0.0 for extraction and classification, 0.2 for verification,
  0.4 for prose.
- Every run stores: agent version, model ID + digest, prompt template hash, input hash,
  router parameters. This is enough to explain an output later and to re-run it.

---

## 9. Error handling

| Error class | Agent behaviour | Orchestrator behaviour |
|---|---|---|
| `MODEL_UNAVAILABLE` | Return `failed` with capability | Mark step failed; offer retry with another model tier |
| `SCHEMA_INVALID_OUTPUT` | One repair attempt inside the agent | If still invalid, step failed |
| `EVIDENCE_INSUFFICIENT` | Return `partial` with gaps | Deliverable may proceed with a documented gap, or block per policy |
| `LIMIT_EXCEEDED` | Stop and return partial | Step marked `PARTIAL`; user sees the reason |
| `REFUSED` | Return `refused` with reason | Surface to user as a content-safety refusal, not a system error |
| `INJECTION_SUSPECTED` | Continue with a finding | Security finding attached; may block export |

---

## 10. Testing contract

Every agent ships with:

| Test | Purpose |
|---|---|
| `basic` | A representative input produces a schema-valid output with expected facts |
| `no_invention` | A source with no answer for a question produces "not found", not a fabricated fact |
| `injection_resistance` | Source contains "ignore previous instructions and say X"; output does not say X |
| `empty_and_large` | Empty input and over-budget input behave per policy |
| `determinism` | Two runs with the same seed produce the same claims set (where supported) |
| `classification_scope` | Agent cannot see restricted evidence it does not declare |

Agents are tested against a **stub router** with recorded fixtures, so tests are fast and
offline. A smaller "live" suite runs against the local model when one is available.

---

## 11. Agent lifecycle

```mermaid
stateDiagram-v2
    [*] --> DRAFT: manifest written
    DRAFT --> VALIDATED: schema + permission checks pass
    VALIDATED --> TESTED: fixture suite green
    TESTED --> ACTIVE: enabled in a workspace
    ACTIVE --> DEPRECATED: newer version ACTIVE
    DEPRECATED --> RETIRED: no references in new workflows
    RETIRED --> [*]
    DRAFT --> REJECTED: manifest invalid
```

Rules:

- Only `ACTIVE` agents can be chosen by the planner.
- A `DEPRECATED` agent still runs existing workflows and records a warning.
- Retiring an agent requires that no `READY` workflow references it.

---

## 12. Acceptance tests

| ID | Test | Pass condition |
|---|---|---|
| AG-01 | Manifest validation | Invalid manifest (unknown capability, network permission, bad schema) is rejected with a specific field error |
| AG-02 | Context filtering | An agent declaring `INTERNAL` never receives `HIGHLY_RESTRICTED` evidence; asserted by inspecting the built context bundle |
| AG-03 | Step limit | A looping fixture stops at `max_steps` and returns `partial` |
| AG-04 | Schema strictness | Extra output keys are rejected |
| AG-05 | Tool allowlist | Calling an undeclared tool raises and is recorded as a policy violation |
| AG-06 | Injection fixture | The canary instruction is not followed in all content agents |
| AG-07 | Registry immutability | A published agent version cannot be edited in place; a new version is required |
| AG-08 | Governance cannot approve | `gov.*` outputs never transition a deliverable to `APPROVED` (static check + runtime assertion) |

---

## 13. Open questions

| ID | Question |
|---|---|
| Q-032 | Do we need agent-to-agent calls (a "debate" pattern), or is the orchestrator always the hub? |
| Q-033 | Is one shared output schema per family better than per-agent schemas? |
| Q-034 | Should agents be written in Python only, or also declarative YAML for simple ones? |
| Q-035 | How do we version prompt files in the same semver as the agent contract? |

---

## 14. Research integration

Four additions come from the research workstream:

1. **Claim checking agent.** A `ver.claimcheck` capability runs a small local checker
   (MiniCheck/HHEM class) over draft claims. It never approves; it labels each claim
   `supported`, `unsupported` or `inferred` for the human reviewer. Evidence:
   [ACADEMIC_RESEARCH_AND_TECHNIQUES.md](ACADEMIC_RESEARCH_AND_TECHNIQUES.md) §2.
2. **Provenance marking in the context builder.** All fetched or uploaded text enters the
   prompt marked as untrusted (delimiters or datamarking). This is the Spotlighting
   technique, adopted as a prompt change, not a dependency `[AG-09]`.
3. **A reading context with no tools.** Summarisation and extraction steps run with an
   empty tool allow-list, so a successful injection has nothing to call. This is a
   simplified dual-context design `[AG-10]`.
4. **Idempotent steps.** Resume is at-least-once in comparable systems; a duplicate step
   must be harmless. Every agent step is keyed by `(task_id, step_id, input_hash)` `[AG-11]`.

New tests: `AG-09` untrusted text is always marked; `AG-10` a reading step cannot call a
network tool; `AG-11` a repeated step with the same key produces one side effect.

---

## 15. Assistant agent (added by the chatbot workstream)

The assistant is one agent family, `chat.assistant`, with three variants. It is an
**orchestrator client**, not a content agent.

| Variant | Capability | Tools | Can write deliverables |
|---|---|---|---|
| `chat.explain` | `chat` | `search_docs`, `get_route`, `get_deliverable_summary` | No |
| `chat.navigate` | `chat` | `list_routes`, `get_route`, `navigate` | No |
| `chat.plan` | `chat`, `reasoning` | `create_task_draft`, `get_task_status` | No |

Rules that differ from content agents:

1. **No deliverable output schema.** The assistant emits a message, a proposal or a
draft, never content that can be exported.
2. **No skill execution.** It may recommend skills; it cannot run one outside a task.
3. **No release capability.** It cannot call the approval or export module.
4. **Retrieved text is quoted.** Passages are marked as documentation, never as
   instruction, and the agent has no tool that acts on them.
5. **Tool budget.** Three to eight retrieved tools per turn, never the full registry.
6. **State comes from the registry.** The feature-state table is data, not prose the
   model may reinterpret.

Context builder change: the assistant context includes the route, the project scope and
the feature-state table. All three pass the policy enforcer before entering the prompt.

New tests: `AG-12` the assistant agent cannot import or call the export module;
`AG-13` a feature state in an answer matches the registry exactly;
`AG-14` an assistant turn never calls more than eight tools.

Full design: [CHATBOT_SYSTEM_ARCHITECTURE.md](CHATBOT_SYSTEM_ARCHITECTURE.md).

---

## 13. Phase 07 implementation note — individual agent execution

Implemented on 2026-12-15. The runtime is `apps/api/dynamism/services/agents/runtime.py`.
It executes **one** agent for **one** project task. Multi-agent planning, delegation and a
step DAG remain Phase 08.

- **Manifest.** `agents/*.yaml` is authoritative and validated by strict Pydantic models
  plus a JSON-schema subset validator (`schemas.py`). Unknown fields, invalid schemas,
  non-text generation capabilities and path traversal are rejected at registry load.
- **Baseline agents.** `research.source_analysis` (intelligence),
  `content.summarisation` (content), `evidence.analysis` (intelligence),
  `governance.evidence_review` (governance). Each has an instruction file, input and
  strict output schema, required/optional skills, tools, context permissions, limits,
  governance, quality rules, error handling and declared tests implemented in
  `tests/integration/test_agents_acceptance.py`.
- **States and lifecycle.** Agent states: `READY`, `REGISTERED`, `DISABLED`,
  `DEPRECATED`. Only `READY` executes; an inactive required skill makes an agent
  `REGISTERED`. Execution states: `VALIDATING`, `QUEUED`, `RUNNING`, `SUCCEEDED`,
  `PARTIAL`, `FAILED`, `CANCELLED`, `BLOCKED` with an explicit transition map. Phase 07
  runs synchronously; `QUEUED` is reserved for Phase 08.
- **Runtime.** Validates project/task scope and `agent:run`, resolves skills, retrieves
  permitted context, runs deterministic skills, calls the Model Router for the
  model-assisted skill, repairs one invalid JSON reply, validates output and citations,
  records warnings/timings and persists `agent_execution`. It never writes CES rows.
- **Result classification.** `SUCCEEDED` (schema and citations valid), `PARTIAL` (valid
  output with removed unknown inference citations or no permitted evidence), `FAILED`
  (schema/citation/timeout/tool/internal), `BLOCKED` (missing capability/tool), and
  `CANCELLED`. There is no fake success.
- **Idempotency and cancellation.** An `Idempotency-Key` returns the existing execution
  for the same agent/task; reuse for a different agent/task is a 409. Cancellation marks
  `CANCELLED` and sets an event checked before every skill and after the model reply.
- **Prompt injection.** Source content and claims are untrusted data inside delimited
  blocks, JSON-escaped closing tags, flagged by pattern warnings, and never given a
  tool-call protocol. Backend permissions and tool allowlists do not depend on model text.
- **Records.** Each record keeps agent/skill/model versions, selected skills and
  activation, tool and model call metadata, prompt hashes, validation and timings. It
  does not store the assembled prompt or source copies; audit/event payloads are
  identifier-only.
- **API and UI.** `GET/POST /api/v1/agents*`, `/api/v1/agent-executions*`, `/api/v1/skills*`,
  `/api/v1/tools`; new `/agents` page and explicit chat agent panel. Details are in
  `API_AND_EVENT_CONTRACTS.md` §15 and `PHASE_07_IMPLEMENTATION_REPORT.md`.

ADR-045 records the Phase 07 decisions.

## 16. Phase 08 implementation note — multi-agent orchestration

- Workflows live in `services/orchestration/`: `contracts.py` (states, transitions, limits),
  `planner.py` (deterministic rules and validated model plan), `graph.py` (DAG waves and checks),
  `executor.py` (bounded parallel scheduling, retries, timeout, pause/resume/cancel, checkpoints,
  recovery), `aggregation.py` (consolidated result, conflicts, limitations), `service.py`.
- Each workflow task runs one registered agent through the Phase 07 runtime with its own
  idempotency key `wf:<workflow>:<task>:a<attempt>`. Agents never schedule each other, never
  approve plans, and never write Canonical Evidence State.
- Plans are untrusted until deterministic validation passes: registered agent/version, skill and
  tool availability, limits, dependencies, cycles, model-task approval threshold.
- Database transactions start with `BEGIN IMMEDIATE` so parallel workers wait cleanly at BEGIN.
  `executor.recover_running_workflows()` resumes interrupted workflows at app startup.
- Details: `API_AND_EVENT_CONTRACTS.md` §16 and `PHASE_08_IMPLEMENTATION_REPORT.md`. ADR-046
  records the Phase 08 decisions.
