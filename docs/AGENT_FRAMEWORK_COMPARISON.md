# Agent Framework Comparison

Status: **research**, checked 2026-12-13. No framework is installed.
Related: [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md), [AGENT_ARCHITECTURE.md](AGENT_ARCHITECTURE.md).
Question: should DYNAMISM use an agent framework, and if yes, which one?

## 1. The requirement that decides this

ADR-009 already chose a custom deterministic workflow engine. This document tests that
decision against the 2026 landscape. The requirement is not "run agents". It is:
**auditable control flow with approval gates that a reviewer can inspect in code**
`[R-009, R-011]`.

That single requirement rejects most frameworks on its own: if an agent decides the next
step, a reviewer cannot prove that approval came before export.

## 2. Live table

| Framework | Licence | Latest seen | Local backend | Durable state | Human approval | Verdict |
|---|---|---|---|---|---|---|
| LangGraph | MIT `[V]` | not verified `[U]` | yes, via model integrations `[M]` | checkpointer + interrupts `[M]` | interrupt then resume `[M]` | LEARN FROM |
| AutoGen | archived `[V]` | n/a | historical only | n/a | n/a | REJECT |
| AG2 | `[U]` | 1.4.1, 2026-12-06 `[V]` | via local endpoints `[M]` | state save/load `[M]` | not verified | REJECT |
| CrewAI | MIT `[V]` | 1.15.51, 2026-12-08 `[V]` | via provider config `[M]` | flow persistence `[M]` | task human input `[M]` | REJECT |
| Haystack | Apache-2.0 `[V]` | 3.6.0, 2026-12-10 `[V]` | Ollama generator `[V]` | pipeline state `[M]` | no standard primitive `[U]` | LEARN FROM |
| LlamaIndex | MIT `[V]` | 0.14.26, 2026-11-13 `[V]` | Ollama `[V]` | durable workflows, at-least-once `[M]` | workflow input events `[M]` | LEARN FROM |
| Semantic Kernel | MIT `[V]` | not verified `[U]` | Ollama, ONNX `[V]` | no general checkpoint `[U]` | filters only `[M]` | REJECT |
| PydanticAI | MIT `[V]` | release on 2026-12-02 `[V]` | Ollama `[V]` | via external engines `[M]` | documented approval flows `[M]` | ADAPT (patterns) |
| OpenAI Agents SDK | MIT `[V]` | 0.27.0, 2026-12-09 `[V]` | provider-compatible endpoint `[M]` | sessions `[M]` | approvals `[M]` | LEARN FROM |
| Custom engine (ADR-009) | our code | n/a | yes | our SQLite tables | our gate code | ADOPT |

## 3. What each framework actually offers

### 3.1 LangGraph

- Graph of nodes and edges, explicit state object, checkpointers, `interrupt` for
  pausing before a sensitive action `[M]`.
- Strength: the closest match to "explicit, resumable, inspectable flow".
- Weakness: the graph is code, but the model still chooses tool calls inside nodes; the
  library's abstractions grow quickly and bind us to one ecosystem `[A]`.
- Cost of adoption: a large dependency tree and a second mental model beside our own
  job table `[A]`.
- Verdict: **LEARN FROM**. We copy the checkpoint-and-interrupt idea into our engine.

### 3.2 AutoGen and AG2

- Microsoft's AutoGen repository states it is archived and no longer maintained `[V]`.
- AG2 continues the line, but its v1 release moved the classic `ConversableAgent` API to
  a separate "AG2 Classic" package and documented breaking changes `[V]`.
- Verdict: **REJECT** for both. An archived dependency in a security-sensitive product
  is not defensible.

### 3.3 CrewAI

- Role-based crews with tasks, flows, persistence and human input `[M]`.
- Strength: fast to prototype a multi-agent demo.
- Weakness: the mental model is "agents with personalities", not "gated pipeline". Its
  own docs describe checkpoints as execution progress, not deterministic outcomes `[M]`.
- Verdict: **REJECT** as core. Its flow concepts are not better than our state machine.

### 3.4 Haystack

- Explicit component pipelines, Ollama generator documented `[V]`, tracing `[M]`.
- Strength: pipeline thinking matches ours; good retrieval components.
- Weakness: no standard durable approval primitive found `[U]`; adding one means
  wrapping our own.
- Verdict: **LEARN FROM** for retrieval pipeline composition.

### 3.5 LlamaIndex

- Document and index abstractions, agent workflows, durable workflows `[M]`.
- Important caveat from its own docs: durable resume is **at-least-once**, so a step
  interrupted mid-run may execute again. Side effects must be repeat-safe `[M]`.
- This is exactly the kind of detail our engine must state explicitly. We adopt the
  warning as a design rule: every workflow step must be idempotent or transactional.
- Verdict: **LEARN FROM**.

### 3.6 Semantic Kernel

- Microsoft's repository states that Microsoft Agent Framework is its successor `[V]`.
- Verdict: **REJECT**. Starting on a superseded framework in 2027 is a maintenance debt.

### 3.7 PydanticAI

- Typed dependencies, typed outputs, tools as Python functions, documented approval
  flows, Ollama support, and the library states it sends no telemetry `[M]`.
- Strength: the design is the closest to DYNAMISM's values (types, explicit contracts).
- Weakness: still a runtime that owns the agent loop; our engine must own approval and
  policy `[A]`.
- Verdict: **ADAPT**. Adopt its patterns: typed tool signatures, result validation,
  approval-before-side-effect. Do not import the runtime.

### 3.8 OpenAI Agents SDK

- Agents, handoffs, guardrails, approvals, tracing `[M]`.
- Verdict: **LEARN FROM**. It is an architectural reference only; the product rule keeps
  inference local and independent of any provider SDK. Tracing defaults must not be
  copied.

## 4. Capability matrix against our requirements

| Requirement | Custom engine | LangGraph | PydanticAI | CrewAI | Haystack |
|---|---|---|---|---|---|
| Deterministic gate before export | yes | partial | partial | no | no |
| Approval bound to content hash | yes | custom | custom | custom | custom |
| Runs with no network at runtime | yes | yes | yes | yes | yes |
| Durable resume after crash | yes (job table) | yes | external engine | partial | partial |
| Step idempotence stated | required | not enforced | not enforced | not enforced | not enforced |
| Auditable in code review | high | medium | medium | low | medium |
| Dependency weight | low | high | medium | high | high |
| Licence | ours | MIT | MIT | MIT | Apache-2.0 |

## 5. Decision

`[A]` Keep ADR-009. Build the engine. Borrow four patterns:

1. **Checkpoint before and after every side-effecting step** (LangGraph).
2. **Interrupt with an explicit resume payload** (LangGraph, PydanticAI approvals).
3. **Typed tool contracts with validated results** (PydanticAI).
4. **Idempotent steps, because resume is at-least-once** (LlamaIndex warning).

This is recorded as ADR-021 in
[ARCHITECTURE_DECISION_RECORDS.md](ARCHITECTURE_DECISION_RECORDS.md).

## 6. What would change this decision

- If DYNAMISM needed distributed multi-worker execution, a durable engine (Temporal)
  would beat a custom job table.
- If the team shrinks to one part-time engineer, PydanticAI would reduce code volume.
- If a framework shipped a first-class "approval bound to artefact hash" primitive, the
  build-versus-buy balance would move.

None of these is true in Phase 01.

## 7. Limits of this comparison

- No framework was executed; all behaviour is documentary `[U]`.
- Version numbers are a December 2026 snapshot and will drift.
- Performance and memory were not measured.
- Community complaints were not verified for most projects; we did not repeat hearsay.

## 8. Open questions

| ID | Question |
|---|---|
| Q-071 | Do we allow any framework in evaluation scripts, outside the product? |
| Q-072 | Which pattern do we use for step idempotence: content-hash keys or transaction logs? |

## 9. Phase 07 decision (2026-12-15)

Phase 07 implemented the native custom runtime on existing FastAPI, Pydantic, PyYAML and
SQLAlchemy dependencies (ADR-045). No framework was installed, cloned or executed in the
product. Decisions: **ADOPT** the native minimal registry/runtime design; **ADAPT** typed
tool/schema and explicit-confirmation patterns from PydanticAI without its runtime;
**LEARN FROM** LangGraph, Haystack, LlamaIndex and OpenAI Agents SDK checkpoint/guardrail
patterns; **REJECT** CrewAI, AG2, AutoGen and Semantic Kernel as core. The reason is
unchanged: deterministic backend permission checks, local-only inference through one
router, and a reviewable control flow without a second dependency tree. Implementation
and measured results: `PHASE_07_IMPLEMENTATION_REPORT.md`.
