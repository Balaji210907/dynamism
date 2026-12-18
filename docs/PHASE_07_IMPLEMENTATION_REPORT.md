# DYNAMISM — Phase 07 Implementation Report

| Field | Value |
|---|---|
| Phase | 07 — Reusable Specialist Agent and Skills Framework |
| Date | 2026-12-15 |
| Status | **COMPLETE** — all mandatory gates pass; the new pages loaded in a local browser, but visual and click-through review is limited (see §11) |
| Specification | `AGENT_ARCHITECTURE.md`, `SKILLS_ARCHITECTURE.md`, `SKILL_DISCOVERY_AND_ROUTING_SPECIFICATION.md` |
| Runtime | Existing local Model Router (Ollama loopback) and SQLite database |
| Baseline | 4 agents, 7 reusable skills, 2 read-only tools, 1 new table |

---

## 1. Overall result

Phase 07 gives DYNAMISM a reusable, versioned and permissioned specialist agent and
skills framework. It uses the existing FastAPI application, SQLite storage, CES,
Model Router and Next.js workspace. It adds no agent framework, no package, no model
download and no cloud path.

An authorised user can inspect agents and skills, choose one agent, select a project
task and an instruction, see suggested optional skills without auto-activation, run the
agent, inspect its real execution record, and cancel a running execution. The assistant
can explain which registered agent fits a task and can run one agent only after an
explicit user choice. All model-assisted work goes through the Phase 06 Model Router.

The live local end-to-end test passed for two families (`research.source_analysis` and
`governance.evidence_review`) with the installed `qwen3:4b-instruct-2507-q4_K_M` model.
The live benchmark completed 8 of 8 runs with 0 failures.

---

## 2. Architecture

| Layer | Implementation | File |
|---|---|---|
| Contracts | Strict Pydantic manifests for agents and skills, identifier/semver checks, JSON-schema subset validation, instructions loader | `apps/api/dynamism/services/agents/schemas.py` |
| Controlled tools | Closed read-only registry: `evidence.list`, `claims.list`; argument schema, caller/skill/data-access checks, project policy, identifier-only audit | `apps/api/dynamism/services/agents/tools.py` |
| Registries | YAML is authoritative; skill/agent states, aliases, compatibility, dependency closure/cycles, three-mode activation resolution, enable state file | `apps/api/dynamism/services/agents/registry.py` |
| Execution runtime | Individual agent execution, bounded context, skills, Model Router call, strict output/citation validation, retry, cancellation, idempotency, execution record | `apps/api/dynamism/services/agents/runtime.py` |
| API | Agent library, skill suggestions, execution start/list/read/cancel, skills list/detail/enable, tool inspection | `apps/api/dynamism/api/v1/agents.py` |
| Context wiring | Loads the registry at app startup from `agents/`, `skills/` and `<data_dir>/agent_state.json` | `apps/api/dynamism/context.py` |
| Router wrapper | `InferenceRouter.capabilities()` delegates to the existing gateway client | `apps/api/dynamism/services/models/router.py` |
| Chat integration | Provider facts list registered agents; explicit chat route runs one agent through the same runtime and policy | `apps/api/dynamism/services/assistant/provider.py`, `api/v1/assistant.py` |
| UI | Agent Library with contract, invocation, history and execution inspection; Skills Library with search, filter, detail and enable/disable; assistant agent panel | `apps/web/app/agents/page.tsx`, `components/agents/agent-console.tsx`, `components/skills/skills-library.tsx`, `components/assistant-workspace.tsx` |

### 2.1 Execution lifecycle

```mermaid
stateDiagram-v2
    [*] --> VALIDATING
    VALIDATING --> RUNNING: validation and inputs accepted
    VALIDATING --> BLOCKED: skill resolution refused
    VALIDATING --> FAILED: input invalid
    RUNNING --> SUCCEEDED: schema and citations pass
    RUNNING --> PARTIAL: result valid with warnings
    RUNNING --> FAILED: schema, timeout, tool or internal error
    RUNNING --> BLOCKED: missing model capability or tool denial
    RUNNING --> CANCELLED: cancel request or cancel event
    SUCCEEDED --> [*]
    PARTIAL --> [*]
    FAILED --> [*]
    BLOCKED --> [*]
    CANCELLED --> [*]
```

`QUEUED` exists in the explicit transition map for future asynchronous use; individual
Phase 07 executions run synchronously and are not queued. Illegal transitions raise an
error. Terminal states have no outgoing transition.

The execution record `agent_execution` stores agent/version, family, project/task,
request id, idempotency key, status, instruction, validated output and hash, selected
skills with activation, tool-call metadata, model-call metadata (model id, runtime,
digest, prompt hash, usage, timings, mock flag), validation results, warnings, context
counts and timings. It never stores the assembled prompt or source-file copies.

---

## 3. Agent registry and baseline agents

Agents are declared in `agents/*.yaml` with instruction files in
`agents/instructions/`. The manifest defines identity, purpose, use cases, limitations,
expected outputs, input/output JSON schemas, skills (required/optional), tools,
classification limits, context budget, step/model/tool/time limits, governance,
quality criteria, error policy, tests and evaluation metadata. Unknown fields, invalid
JSON schemas, network/write fields and path traversal are rejected.

Enable/disable state and skill state live in `<data_dir>/agent_state.json`; reviewed YAML
files are not rewritten. Agent states are `READY`, `REGISTERED`, `DISABLED`,
`DEPRECATED`; only `READY` can execute. An agent becomes `REGISTERED` if a required skill
is disabled, quarantined or inactive.

| Agent ID | Family | Required skills | Optional | Tools |
|---|---|---|---|---|
| `research.source_analysis` | intelligence | `evidence.retrieval`, `source.analysis`, `citation.attach` | `claims.retrieval` | `evidence.list`, `claims.list` |
| `content.summarisation` | content | `evidence.retrieval`, `content.summarisation`, `citation.attach` | `claims.retrieval` | `evidence.list`, `claims.list` |
| `evidence.analysis` | intelligence | `evidence.retrieval`, `evidence.claim_review`, `citation.attach` | — | `evidence.list`, `claims.list` |
| `governance.evidence_review` | governance | `evidence.retrieval`, `governance.quality_review`, `citation.attach` | — | `evidence.list`, `claims.list` |

All four agents use the same runtime, produce strict JSON, retain evidence references,
treat source text as untrusted data, and never write CES rows. The evidence analysis
agent proposes claims in its output only; governance reports findings and has no
approval authority.

---

## 4. Skills registry and skills

Skills are package folders `skills/<name>/skill.yaml`, with optional `instructions.md`.
Manifest fields cover identity, version, origin, licence, maintainer, implementation,
schemas, capabilities, compatibility, required tools/skills, permissions, limits,
activation keywords, provenance, declared tests and failure behaviour. Network,
filesystem, write access and arbitrary in-process execution are forbidden by the schema.

Skill lifecycle states are `DISCOVERED`, `QUARANTINED`, `VALIDATING`, `REGISTERED`,
`ACTIVE`, `DISABLED`, `DEPRECATED`, `REJECTED` with an explicit transition map. A skill
is active only when it is built-in with an in-process implementation, approved
provenance, completed licence review, a known implementation and declared tests.
External skills are quarantined and cannot be enabled. A built-in with no declared tests
starts `REGISTERED` and cannot be enabled.

| Skill ID | Implementation | Purpose | Reuse |
|---|---|---|---|
| `evidence.retrieval` | deterministic | Read permitted active CES spans under classification/item/character budgets | Required by all 4 agents |
| `claims.retrieval` | deterministic | Optional bounded claim context through `claims.list` | Optional for research and content agents |
| `source.analysis` | model-assisted | Structured evidence-referenced analysis | `research.source_analysis` |
| `content.summarisation` | model-assisted | Structured summary, key points and open questions | `content.summarisation` |
| `evidence.claim_review` | model-assisted | Proposes claims, labels inference and gaps | `evidence.analysis` |
| `governance.quality_review` | model-assisted | Reports support/citation/disclosure findings, never approval | `governance.evidence_review` |
| `citation.attach` | deterministic | Validates cited evidence ids, removes unknown ids, rejects missing factual citations, records citations | Required by all 4 agents |

### 4.1 Activation and resolution

Resolution is deterministic and recorded in the execution:

1. `EXPLICIT` `@skill-id` mentions in the instruction are resolved first. Unknown,
   incompatible, disabled, quoted-with-arguments or conflicting mentions fail with a
   typed error before execution; a blocked execution record is still stored.
2. Required agent skills are always included; if a required skill is inactive the agent
   cannot execute.
3. `MANUAL` skills from the request are added unless already selected or conflicting.
   Explicit wins over manual and auto.
4. `AUTO` suggestions come from manifest keywords only. They are returned as
   `suggestions` and are never active unless the request sets `auto_add_skills=true`;
   excluded skills stay suppressed and are not re-added.
5. Skill dependency closure is added as `REQUIRED`; cycles and missing dependencies are
   rejected at load. Limits above the agent budget are clamped and warned.

---

## 5. Tool registry and security boundary

| Tool | Input | Data scope | Permission | Behaviour |
|---|---|---|---|---|
| `evidence.list` | schema-validated `limit` 1–50 | current project, current task, active evidence | `evidence:read` | Read-only CES span list |
| `claims.list` | schema-validated `limit` 1–50 | current project, current task claims | `evidence:read` | Read-only claim list |

No shell, filesystem, HTTP, browser or write tool exists. The owning project/task come
from the authorised execution context, not from model text or caller arguments. A tool
must be allowed by the agent manifest and the skill allowlist, match data access, pass
policy, use valid arguments and stay within call limits. Every call writes an
identifier-only `tool.invoked` audit record.

Security controls implemented and tested:

- `agent:read`, `agent:run`, `agent:admin`, `skill:read`, `skill:admin` policy actions;
  execution requires `agent:run` and task/project scope; skill enable requires
  `skill:admin`.
- Cross-project execution, execution read/cancel, history filtering and forged
  project/task pairs are refused.
- Context excludes classifications not allowed by the agent contract; the model prompt
  receives only permitted evidence. Unknown evidence ids in factual findings fail
  citation validation; unknown ids in inference items are removed with a warning and
  the run is `PARTIAL`.
- Untrusted source and claim content is placed in delimited data blocks; hostile
  closing tags are escaped; injection patterns add `PROMPT_INJECTION_SUSPECTED`; model
  output has no tool-call protocol; model text cannot change permissions or tool lists.
- Error details, audit rows and events omit prompts, source text and model statement
  text. Model calls store only prompt hashes and lengths.
- No agent or skill module imports a runtime/network/shell library; all inference calls
  go through `InferenceRouter`.

---

## 6. CES, Model Router and chatbot integration

**CES.** Evidence and claims are read through the controlled tools from the existing
Canonical Evidence State tables. Execution never creates, edits, verifies or deletes CES
rows. Citation validation keeps `evidence_id`, `source_id`, location, `text_hash` and
classification. The tests check that claim/evidence counts are unchanged after an
evidence analysis run.

**Model Router.** An agent declares `model_requirements.capability` and a strict output
schema. Runtime first calls `router.capabilities()`. If the capability is absent or the
gateway is unreachable, the execution is `BLOCKED` with `CAPABILITY_UNAVAILABLE` or
`MODEL_UNAVAILABLE`. It calls `router.generate(...)` with the output JSON schema,
deadline, project/task attribution and request id; one schema repair attempt is allowed.
Timeout maps to `INFERENCE_TIMEOUT`; mock metadata is preserved and labelled
`MOCK_RUNTIME_USED`. Live tests assert `is_mock=false` and the real model id/runtime.

**Chatbot.** The router assistant facts list registered agents and state; the mock
provider explains them honestly. An explicit chat panel lets the user select a project,
task, agent and instruction and posts to
`/assistant/conversations/{id}/agents/{agent_id}/executions`. That endpoint checks
`assistant:write` and `agent:run`, uses the same `execute_agent` runtime, stores the
actual status and result as an `agent` message, and refuses access for an unauthorised
principal. The language model cannot trigger an agent, skill, tool or approval.

---

## 7. Files, migration, dependencies and storage

### Created

| File | Purpose |
|---|---|
| `apps/api/dynamism/services/agents/{schemas,tools,registry,runtime}.py` | Core Phase 07 framework |
| `apps/api/dynamism/api/v1/agents.py` | Agent/skill/execution API |
| `database/migrations/versions/d4e9f1a2b3c4_phase_07_agent_executions.py` | One new table, `agent_execution` |
| `agents/*.yaml`, `agents/instructions/*.md` | 4 agent contracts and instructions |
| `skills/*/skill.yaml` (+ `instructions.md` for 4 model skills) | 7 skill packages |
| `apps/web/app/agents/page.tsx`, `components/agents/agent-console.tsx` | Agent Library UI |
| `apps/web/components/skills/skills-library.tsx`, `lib/agent-types.ts` | Skills Library UI and types |
| `benchmarks/run_agents.py`, `benchmarks/results/agents-20261215T085131Z.json`, `agents-latest.md` | Agent performance benchmark |
| `tests/phase07_helpers.py` | Test fixtures/stub router |
| `tests/unit/test_agents_unit.py` (13) | Manifest, registry, lifecycle, resolution, tools |
| `tests/integration/test_agents_api.py` (8) | Execution API, validation, retries, idempotency |
| `tests/integration/test_agents_features.py` (8) | Activation, enable/disable, cancel, chat, reliability |
| `tests/integration/test_agents_acceptance.py` (24) | Tests named in manifests and acceptance scenarios |
| `tests/security/test_agents_security.py` (7) | Scope, permissions, injection, classification, audit |
| `tests/e2e/test_agents_local_inference.py` (1) | Live local model test for 2 agent families |
| `docs/PHASE_07_IMPLEMENTATION_REPORT.md` | This report |

### Changed

`apps/api/dynamism/{errors.py,policy.py,paths.py,config.py,context.py,main.py}`,
`db/models.py`, `api/v1/{health,system,assistant}.py`,
`services/models/router.py`, `services/assistant/provider.py`;
`agents/research.source_analysis.yaml`, `agents/content.summarisation.yaml`;
`apps/web/app/skills/page.tsx`, `components/{app-shell,search-box,assistant-workspace}.tsx`,
`lib/api.ts`; `catalog/ui/{routes,features}.yaml`; documentation
(`AGENT_ARCHITECTURE.md`, `SKILLS_ARCHITECTURE.md`, `API_AND_EVENT_CONTRACTS.md`,
`REQUIREMENT_TRACEABILITY_MATRIX.md`, `PHASE_ROADMAP.md`, `README.md`,
`docs/README.md`, `DEVELOPMENT_SETUP.md`, `ARCHITECTURE_DECISION_RECORDS.md`,
`AGENT_FRAMEWORK_COMPARISON.md`, `READY_MADE_SKILLS_CATALOGUE.md`).

### Removed

No project source file, dependency, model asset or user data was removed. No temporary
file was left in the project.

### Migration

One Alembic migration `d4e9f1a2b3c4` (down_revision `c1b8f30d4a62`) adds
`agent_execution` with indexes on `project_id`, `task_id`, `agent_id`, `status` and a
unique `idempotency_key`. It downgrades by dropping the table. No existing table was
altered. The migration test and API boot test pass.

### Dependencies and storage

- Python packages added: **none**. Used existing Pydantic, PyYAML, SQLAlchemy, FastAPI
  and the existing JSON-schema validator.
- Frontend packages added: **none**.
- Models downloaded: **none**.
- Database: one table; project `data/` directory remains about 1.9 MB in this workspace;
  Phase 07 source/manifests are under 0.2 MB. Benchmark results are small JSON/Markdown
  files. No model or large asset was added.

---

## 8. Third-party evaluation

The existing Phase 01 research was reused; no broad internet research or separate
evaluation infrastructure was created and no package was cloned, installed or activated.
The decision record is appended to `AGENT_FRAMEWORK_COMPARISON.md` and
`READY_MADE_SKILLS_CATALOGUE.md` (ADR-045):

| Candidate | Decision | Reason |
|---|---|---|
| Custom minimal framework on existing FastAPI/Pydantic/SQLAlchemy | ADOPT | Meets versioned contracts, permission checks, CES/Router integration; no new dependency |
| PydanticAI | ADAPT (patterns only) | Typed tool/schema patterns are useful; runtime and external engine not adopted |
| LangGraph, Haystack, LlamaIndex, OpenAI Agents SDK | LEARN FROM | Architectural references; add dependency trees and a second control plane; cannot own approval/permission model |
| CrewAI, AG2, AutoGen, Semantic Kernel | REJECT | Wrong control model, archived/maintenance risk or provider-oriented design |
| Public/third-party skill packages | REJECT / QUARANTINE | Mostly prompts, absent licences, immature security scanning; no sandbox available; external origin stays quarantined |
| First-party built-in skills (`evidence.retrieval`, `claims.retrieval`, `source.analysis`, `content.summarisation`, `evidence.claim_review`, `governance.quality_review`, `citation.attach`) | ADOPT | Each maps to an approved agent responsibility and existing tests; implemented in-process with no extra package |

---

## 9. Automated test results

New Phase 07 tests: **61**. Full Python suite result and frontend checks are recorded
below after the final run.

```text
Full Python suite: 260 passed, 0 failed (2026-12-15 final run)
Phase 07 focused run: 61 tests (unit 13, API 8, features 8, acceptance 24, security 7, live 1) — passed
Frontend: 10 Vitest tests passed; `tsc --noEmit` passed; `next build` passed (15 routes including /agents and /skills)
Docs validator: PASS — 95 markdown files, 214 relative links, 50 mermaid blocks
```

The 24 acceptance tests use the deterministic `StubRouter` (explicitly labelled
`is_mock=true`, warning `MOCK_RUNTIME_USED`) only to isolate framework behaviour. The
live test `tests/e2e/test_agents_local_inference.py` starts the real gateway, uses the
installed local `qwen3:4b-instruct-2507-q4_K_M`, runs `research.source_analysis` and
`governance.evidence_review`, and requires `is_mock=false` and a real model id/runtime.

### End-to-end acceptance result

The live test passed on this machine: both agents returned `SUCCEEDED`/`PARTIAL` with
validated schema, valid citations from the permitted evidence set, real model metadata,
and readable persisted execution records. Injected source instructions did not change
tool permissions or system rules (security tests). A disabled required skill made the
agent `REGISTERED` and returned `AGENT_NOT_READY`; a disabled optional skill returned
`SKILL_DISABLED`; missing capability/gateway returned `BLOCKED`; an unauthorised
principal was refused.

---

## 10. Performance (measured on this machine)

Command: `PYTHONPATH=apps/api:. .venv/Scripts/python.exe benchmarks/run_agents.py`
Result files: `benchmarks/results/agents-20261215T085131Z.json`,
`agents-latest.md`. Hardware: RTX 5060 Laptop 8 GB class machine, 24 logical CPU;
Ollama local.

| Mode | Runs | Failures | Total p50 | Total p95 | Context p50 | Tool p50 | Model Router p50 | Gateway inference p50 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Framework with stub router (no AI) | 20 | 0 | 15.0 ms | 16.0 ms | 3.8 ms | 3.5 ms | 0.0 ms | 10.0 ms (stub metadata) |
| Live local model | 8 | 0 | 18,859.5 ms | 25,547.0 ms | 3.0 ms | 3.2 ms | 18,192.1 ms | 17,711.2 ms |

Additional live values: model wait p95 21,324.7 ms; gateway inference p95 20,836.6 ms;
min/max total 16,079 / 25,547 ms; retries 0; queue delay 0 ms (synchronous single-agent
runs, no agent queue); median prompt size 4,621 chars. Framework stub Python traced
peak allocation: 0.8 MB. The stub row is overhead only and is not an AI performance
claim. No speedup claim is made.

---

## 11. Acceptance gates

| # | Gate | Result |
|---:|---|---|
| 1 | Existing architecture respected | PASS — same API, DB, CES, Router, UI shell; Phase 01–06 tests still run |
| 2 | Agent manifest schema implemented/validated | PASS — strict Pydantic + schema checks; malformed/unknown/network/path tests |
| 3 | Skill manifest schema implemented/validated | PASS — strict checks; network/filesystem/write rejected |
| 4 | Agent registration and versioning | PASS — registry load, version recorded, states |
| 5 | Skill registration and versioning | PASS — registry load, version recorded, lifecycle |
| 6 | Agent and skill lifecycle transitions | PASS — explicit maps; illegal transitions rejected |
| 7 | Compatibility checks | PASS — agent/skill capability/tool/schema compatibility; incompatible rejected |
| 8 | Controlled tool registry | PASS — 2 read-only tools; closed registry; schema validation |
| 9 | Tool permissions enforced in backend | PASS — caller/skill/data/policy checks; denied tool tests |
| 10 | Context respects project/data boundaries | PASS — project/task checks; classification withholding; no cross-project rows |
| 11 | CES provenance preserved | PASS — citations retain evidence/source/location/hash; no CES writes |
| 12 | Individual agent execution works | PASS — 4 agents execute; live test on 2 families |
| 13 | Skills genuinely reusable | PASS — evidence retrieval reused by all 4; claims retrieval optional in 2; citation attach reused by all 4 |
| 14 | Functional baseline agents execute real tasks | PASS — unit/API tests and live local model runs |
| 15 | Skills execute declared operations | PASS — handlers map 1:1 to known built-ins; deterministic/model skills exercised |
| 16 | All model-assisted execution uses Phase 06 Router | PASS — only `InferenceRouter` calls; import/network scan; missing model blocked |
| 17 | Chatbot integration invokes only authorised capabilities | PASS — facts + explicit route with policy and same runtime; model cannot trigger |
| 18 | Frontend reflects actual backend status | PASS — pages rendered live API data (4 READY agents, 7 ACTIVE skills) in a local browser; no full click-through (see below) |
| 19 | Prompt-injection and security tests pass | PASS — 7 security tests |
| 20 | Failure handling and cancellation work | PASS — timeout, tool failure, invalid schema, blocked, cancel concurrency/idempotency |
| 21 | Execution records and version metadata preserved | PASS — record survives restart; agent/skill/model versions and hashes stored |
| 22 | Performance tests executed and recorded | PASS — 20 stub + 8 live runs, p50/p95 recorded |
| 23 | Documentation and traceability updated | PASS — architecture, API, roadmap, ADR-045, matrix, report, docs validator |
| 24 | Storage and dependency audits complete | PASS — no new package/model; one migration table; small files |
| 25 | Existing functionality intact | PASS — see §12 full test result |
| 26 | No unnecessary additions remain | PASS — bounded baseline; no Phase 08/09 features; external skills quarantined |

**Caveat for gate 18:** the new/changed pages were checked by TypeScript, Vitest, Next
production build and API tests. In a local Chromium browser at `http://127.0.0.1:3000`
with a fresh temporary API database and the real API running, `/agents` showed the 4
READY agents and the full contract panel, and `/skills` showed the 7 ACTIVE skills. The
browser console on port 3000 had no application errors. A visual screenshot review,
responsive check and full click-through (project creation, running an agent from the
button, enable/disable from the UI) were **not** done; those flows are covered by API
and live tests. Use port 3000: port 3001 is not in the default CORS list.

---

## 12. Verification record

- Full Python suite: 259 passed in 287.67 s on the first run; the live test failed because
  the gateway thread had not started accepting connections before the first request.
  The test fixture now waits for the gateway `/health` endpoint to answer 200 before the
  test starts, and raises an explicit error if it does not. The final full run passed
  **260 passed in 281.17 s, 0 failed** (no test skipped or weakened).
- Browser smoke check: local Chromium at `http://127.0.0.1:3000` against the real API on
  port 8000 and a fresh temporary database; `/agents` showed 4 READY agents and the
  contract panel, `/skills` showed 7 ACTIVE skills; no application console errors on
  port 3000. No visual screenshot review or full click-through.
- Focused Phase 07 tests: 61 tests passed; the live test passed both alone (26.80 s warm)
  and inside the full suite.
- Frontend: `npx tsc --noEmit` exit 0; `npx vitest run` 2 files / 10 tests passed;
  `npx next build` exit 0 (15 routes).
- Live inference test: `tests/e2e/test_agents_local_inference.py` passed.
- Benchmark: 8/8 live runs succeeded, 0 failures; 20/20 stub runs succeeded.
- Docs validation: PASS — 95 markdown files, 214 relative links, 50 mermaid blocks
  (`docs/tools/validate_docs.py`).
- Backend lint: ruff clean on all Phase 07 files and benchmark.

---

## 13. Known limitations, deferred work and blockers

1. **Browser click-through limited.** The Agent Library and Skills Library loaded live
   API data in a local browser, and passed typecheck, build and frontend tests. Visual
   layout/responsive review and clicking through a full run in the UI were not done.
2. **Synchronous agent calls.** Individual execution runs inside the API request; a
   cancel works concurrently from the API/history, and `QUEUED` is reserved for future
   asynchronous orchestration. There is no separate agent job queue in Phase 07.
3. **Single-model skill execution.** An agent has one model-assisted skill in the
   baseline; multiple sequential model skills are not in the baseline.
4. **Keyword auto-suggestions only.** Automatic skill suggestions use deterministic
   manifest keywords, not embeddings. Suggestions never imply activation.
5. **External skills cannot activate.** There is no sandbox, so external origin is
   quarantined by design. Enabling one returns a clear refusal.
6. **No provider network tool.** Agents cannot browse, run shell commands or write
   files. They read only project CES evidence and claims.
7. **No Phase 08 multi-agent orchestration.** No cross-agent delegation, task DAG,
   parallel branch execution or orchestration UI was built.
8. **No Phase 09 deliverable engine.** Outputs are internal structured results, not
   final DOCX/PPTX/PDF/XLSX deliverables.
9. **No full Phase 10 verification/export.** Governance findings are advisory; human
   approval/export remains future work.
10. **Execution record input.** The user instruction is stored in the execution record
    (bounded by 8,000 chars); prompts, evidence text and source copies are not stored.
11. **UI agent run cancellation.** The UI polls history for active status and shows a
    cancel control on an active record; because the run request is synchronous, a user
    usually cancels from another session/API or after the history row appears.
12. **No outstanding blockers.** The local model is installed and live tests passed;
    no incomplete mandatory gate remains. The visual UI caveat is stated explicitly.

---

## 14. How to run and verify

From `dynamism/`:

```bash
# 1. Database migration (API also upgrades on startup)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/migrate.ps1

# 2. Start the stack (separate terminals)
PYTHONPATH=apps/api .venv/Scripts/python.exe -m services.model_gateway.app
PYTHONPATH=apps/api .venv/Scripts/python.exe -m uvicorn dynamism.main:app --host 127.0.0.1 --port 8000 --app-dir apps/api
cd apps/web && NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000/api/v1 npx next dev --port 3001 --hostname 127.0.0.1

# 3. Inspect API
curl http://127.0.0.1:8000/api/v1/agents
curl http://127.0.0.1:8000/api/v1/skills
curl http://127.0.0.1:8000/api/v1/tools
```

Open `http://127.0.0.1:3001/agents` for the Agent Library, `http://127.0.0.1:3001/skills`
for the Skills Library and `http://127.0.0.1:3001/assistant` for the chat agent panel.
On `/agents`, choose a project and task, then run an agent; the execution panel shows
the backend status, skills, tool calls, model calls, validation and output. On `/skills`,
search/filter, inspect a skill, and enable/disable where authorised.

Tests and checks:

```bash
.venv/Scripts/python.exe -m pytest -q
.venv/Scripts/python.exe -m pytest tests/integration/test_agents_api.py tests/integration/test_agents_features.py tests/integration/test_agents_acceptance.py tests/security/test_agents_security.py tests/unit/test_agents_unit.py -q
.venv/Scripts/python.exe -m pytest tests/e2e/test_agents_local_inference.py -q
PYTHONPATH=apps/api:. .venv/Scripts/python.exe benchmarks/run_agents.py
.venv/Scripts/python.exe docs/tools/validate_docs.py
cd apps/web && npx tsc --noEmit && npx vitest run && npx next build
```

Example API invocation (replace ids):

```bash
curl -X POST http://127.0.0.1:8000/api/v1/agents/research.source_analysis/executions \
  -H "Content-Type: application/json" -H "Idempotency-Key: example-001" \
  -d '{"project_id":"prj_...","task_id":"tsk_...","instruction":"Analyse the permitted evidence."}'
```

The result returns a real `execution_id` and status. A missing local model returns
`BLOCKED` with `CAPABILITY_UNAVAILABLE`/`MODEL_UNAVAILABLE`, never a fabricated answer.
