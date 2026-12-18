# DYNAMISM — Chatbot System Architecture

| Field | Value |
|---|---|
| Document | CHATBOT_SYSTEM_ARCHITECTURE.md |
| Version | 1.0.0 (Phase 01) |
| Status | Specified — no implementation exists |
| Owner | Architecture |

---

## 1. Position in the system

The assistant is a **module** inside `apps/api`, not a new service. It owns no model, no
database and no renderer. It composes existing modules:

```mermaid
flowchart TB
    UI["Chat surface<br/>Next.js"] -->|"POST /assistant/... / SSE"| AS["Assistant module"]
    AS --> CM["Conversation manager"]
    AS --> CX["Context manager"]
    AS --> KR["Knowledge retriever"]
    AS --> IC["Intent classifier"]
    AS --> AR["Action registry"]
    AS --> TP["Task planner adapter"]
    CM --> DB[("SQLite<br/>conversation, message")]
    KR --> IDX[("Knowledge index<br/>FTS5 + sqlite-vec")]
    AR --> POL["Policy enforcer"]
    TP --> ORCH["Existing orchestrator"]
    AS --> GW["Model Gateway<br/>Model Router only"]
    ORCH --> GW
    ORCH --> REVIEW["Review and export"]
```

No arrow leaves the local boundary. The assistant has no network client.

---

## 2. Components

| Component | Responsibility | Owns |
|---|---|---|
| Chat interface | Render, compose, stream, attachments | Nothing (client) |
| Conversation manager | Create, append, close, delete conversations | `conversation`, `message` |
| Context manager | Assemble the per-turn context within permissions | Nothing |
| Local chat model router client | Ask the Model Router for `chat` capability | Nothing |
| Product knowledge retriever | Retrieve product passages for a question | Read-only index |
| Documentation index | Store and version product passages | `knowledge_chunk` |
| Feature registry | State of every feature, per version | `feature_state` |
| Navigation registry | Routes, tabs, anchors, entry conditions | YAML in `catalog/ui/` |
| Action registry | Callable actions with schemas and effects | YAML in `catalog/ui/` |
| Permission and policy checker | Decide on context reads and actions | Delegates to `core/policies` |
| Transformation intent classifier | Detect "start a task" intent and extract slots | Nothing |
| Task planner adapter | Build a `TaskDraft` and hand it to the orchestrator | Nothing |
| Progress event stream | Reuse `task_event` and SSE | Nothing |
| Output preview adapter | Reuse deliverable read models | Nothing |
| Human review adapter | Reuse review routes and rules | Nothing |
| Conversation history manager | Retention, deletion, export | `conversation` |
| Audit and observability | Record assistant actions and latencies | `audit_event`, metrics |

**Import rules.** The assistant module may import `security`, `orchestration` and
`review` **through their `api.py`**. The assistant may not import `sqlalchemy` models of
other modules, and may not import any runtime client. This extends the rules in
[SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md) §3 and is enforced by `import-linter`.

---

## 3. One turn

```mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant W as Chat UI
    participant A as Assistant
    participant P as Policy
    participant K as Knowledge retriever
    participant R as Model Router
    participant O as Orchestrator

    U->>W: Message with optional files and URLs
    W->>A: POST /assistant/messages
    A->>P: can read context for this route and project
    P-->>A: allow with obligations
    A->>A: classify intent (rules first, model second)
    alt product question
        A->>K: hybrid retrieve top 8
        K-->>A: passages with doc id and section
        A->>R: chat completion with passages and state table
        R-->>A: tokens streamed
        A-->>W: delta, then citations and feature states
    else navigation
        A->>A: match action and route in the registry
        A->>P: can perform action
        P-->>A: allow or deny with reason
        A-->>W: proposal card, then navigate on confirm
    else transformation
        A->>A: extract slots, ask at most two questions
        A->>O: create TaskDraft, request plan preview
        O-->>A: plan with steps, models, cost estimate
        A-->>W: plan card with Start
        U->>W: Start
        W->>O: POST /tasks with the frozen plan
        O-->>W: progress events
    end
    A->>A: write message, latency, decision to audit and metrics
```

Ordering rule: **deterministic classification first**. A rule or registry match wins over
a model guess. The model is used for language, not for authority.

---

## 4. Intent model

| Intent | Example | Handler |
|---|---|---|
| `PRODUCT_QUESTION` | "What is a skill?" | Knowledge retriever + chat |
| `NAVIGATE` | "Take me to Models" | Navigation registry |
| `EXPLAIN_CURRENT` | "Why is this export blocked?" | Context manager + security explanation API |
| `START_TASK` | "Turn this PDF into a deck" | Transformation planner |
| `MODIFY_TASK` | "Make it 8 slides, not 12" | Task draft patch |
| `REVIEW_HELP` | "Which claims are unsupported?" | Verification read model |
| `TUTORIAL` | "Teach me DYNAMISM" | Tutorial state machine |
| `SMALL_TALK` | "Thanks" | No retrieval, no tools |
| `UNKNOWN` | Anything else | Clarify once, then say it cannot help |

The classifier returns `intent`, `confidence`, `slots` and `evidence_used`. Confidence is
advisory. Below the threshold the assistant clarifies. It does not guess.

---

## 5. Tool surface

The assistant gets **few tools, retrieved per turn**, never a fixed catalogue:

| Tool | Effect class | Confirmation |
|---|---|---|
| `get_route(route_id)` | READ | none |
| `list_routes(query)` | READ | none |
| `search_docs(query)` | READ | none |
| `get_deliverable_summary(deliv_id)` | READ | none |
| `get_task_status(task_id)` | READ | none |
| `create_task_draft(slots)` | PREPARE | none (no side effect) |
| `start_task(draft_id)` | MUTATE | explicit |
| `navigate(route_id, params)` | NAVIGATE | explicit when leaving unsaved work |
| `set_preference(key, value)` | MUTATE | explicit |
| `explain_block(export_id)` | READ | none |

Rules:

1. Three to eight tools per turn, chosen by retrieval, not all at once. Tool-retrieval
   evidence: [ACADEMIC_RESEARCH_AND_TECHNIQUES.md](ACADEMIC_RESEARCH_AND_TECHNIQUES.md)
   and §6 below.
2. Every tool has a JSON Schema and a server-side validator. Invalid arguments are
   rejected before execution, never repaired by retry alone.
3. The tool set contains no `run_sql`, no `run_code`, no `fetch_url`, no `install`.
4. A `MUTATE` tool requires a confirmation token issued by the UI for that exact
   argument hash.

---

## 6. Why this shape

| Decision | Evidence | Alternative rejected |
|---|---|---|
| Own UI + own backend, no chat platform | Platforms are applications, not embeddable components; licence traps (Dify multi-tenant clause, Open WebUI branding clause) | Dify, Open WebUI, LibreChat, AnythingLLM as the product shell |
| Deterministic intent first | Tool selection is the weak link: best models score 49 % on multi-hop tool use; retrieved tool subsets raise selection accuracy sharply | Let the model choose from 50 tools |
| Few retrieved tools | Tool-retrieval benchmarks show large gains with small candidate sets | Full action registry in every prompt |
| Retrieval from product docs | Models over-summarise instead of abstaining (GaRAGe) | Answer from model memory |
| Streaming over SSE | One-way token and event stream; built-in reconnect; FastAPI support | WebSocket (no reconnect, no backpressure) |

Numbers and sources are held in
[ACADEMIC_RESEARCH_AND_TECHNIQUES.md](ACADEMIC_RESEARCH_AND_TECHNIQUES.md) and
[DEVELOPER_COMMUNITY_INTELLIGENCE.md](DEVELOPER_COMMUNITY_INTELLIGENCE.md). This table
explains a choice; it is not a benchmark of DYNAMISM.

---

## 7. Conversation data model

```text
conversation
  id (cnv_), project_id, title, created_at, updated_at,
  retention_class, deleted_at, user_id, surface (PANEL | PAGE)

message
  id (msg_), conversation_id, role (user | assistant | system),
  content_json, created_at, token_counts, model_id,
  intent, confidence, action_id, task_id,
  attachments_json, citations_json, feature_state_version

assistant_decision   -- audit-facing, append-only
  id (asd_), message_id, intent, candidates_json, chosen_action,
  policy_decision, latency_ms, retrieval_ids, model_id
```

`content_json` holds the structured answer (blocks), not raw markdown only, so the UI can
render tables, steps, citations and cards without re-parsing.

Retention and deletion follow [CHATBOT_CONTEXT_AND_MEMORY_POLICY.md](CHATBOT_CONTEXT_AND_MEMORY_POLICY.md).

---

## 8. Knowledge index placement

The index is **in the product database**, in its own tables, so one transaction domain
and one backup. Retrieval is hybrid: FTS5 BM25 plus `sqlite-vec`, fused with reciprocal
rank fusion. This reuses ADR-023 rather than adding a store. Details:
[CHATBOT_KNOWLEDGE_AND_RAG_SPECIFICATION.md](CHATBOT_KNOWLEDGE_AND_RAG_SPECIFICATION.md).

The index may be deleted and rebuilt at any time from the docs and registries. This is a
stated recovery property: a corrupt index never blocks the product.

---

## 9. Failure and degradation

| Failure | Behaviour | User sees |
|---|---|---|
| No chat model available | Retrieval-only mode: answer with quoted documentation and links | "The assistant cannot generate text now. Here are the relevant help pages." |
| Model returns invalid JSON for an action | Action discarded, one retry, then a clarification | "I could not match that to a page. Which page do you want?" |
| Retrieval empty | No generated product claim | "I do not have that in the product documentation." |
| Policy denies a context read | No content in the prompt | "That information is outside this project." |
| Orchestrator unavailable | Draft saved, start disabled with a reason | "The task engine is not ready. Your draft is saved." |
| Stream drops | Reconnect with `Last-Event-ID`; replay from sequence | Messages continue, no duplicate text |
| Conversation too long | Summarise older turns, keep pinned facts | "Earlier messages are summarised." |

Fail-closed rule: an assistant answer is never a release decision. If a security check
cannot run, the export stays blocked regardless of what the assistant says.

---

## 10. Latency budget (targets, not measured)

| Segment | Target p50 | Target p95 |
|---|---|---|
| Intent classification (rules) | < 5 ms | < 15 ms |
| Retrieval (hybrid, 8 passages) | < 60 ms | < 150 ms |
| Time to first token (warm model) | < 700 ms | < 1.5 s |
| Full product answer (120 tokens) | < 4 s | < 8 s |
| Navigation proposal | < 150 ms | < 400 ms |
| Task draft to plan preview | < 1.5 s | < 4 s |

These are **targets**. They become thresholds only after measurement on the hardware
profile. See [PERFORMANCE_ACCEPTANCE_CRITERIA.md](PERFORMANCE_ACCEPTANCE_CRITERIA.md).

---

## 11. Tests

| ID | Test | Pass |
|---|---|---|
| AS-01 | Route census for assistant endpoints | Every route calls the policy enforcer |
| AS-02 | Tool schema validation | Invalid arguments rejected before execution |
| AS-03 | Unregistered action | Never executed, never invented |
| AS-04 | Cross-project read | Canary string never returned |
| AS-05 | Prompt injection in a source file | Marker present, no tool call, no behaviour change |
| AS-06 | Feature-state honesty | 120-question set, zero planned-as-available answers |
| AS-07 | Stream replay | Gap-free replay by `Last-Event-ID` |
| AS-08 | Model unavailable | Retrieval-only fallback works, no crash |
| AS-09 | Deletion | Deleting a conversation removes its messages and index refs |
| AS-10 | Task parity | Chat-created task equals composer-created task field by field |
| AS-11 | Import boundary | Assistant imports no runtime and no foreign model |
| AS-12 | Confirmation binding | A confirmation token for arguments A cannot start arguments B |

---

## 12. Open questions

| ID | Question |
|---|---|
| Q-127 | Is the assistant a module of `apps/api` or its own worker with a queue? |
| Q-128 | Do we store full assistant answers for audit, or hashes plus citations? |
| Q-129 | Should the assistant be able to read the user's own audit events? |
