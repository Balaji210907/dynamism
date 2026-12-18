# DYNAMISM — Chatbot Context and Memory Policy

| Field | Value |
|---|---|
| Document | CHATBOT_CONTEXT_AND_MEMORY_POLICY.md |
| Version | 1.0.0 (Phase 01) |
| Status | Specified |
| Owner | Security + Architecture |

---

## 1. Two different things

| Term | Meaning | Lives for |
|---|---|---|
| **Context** | What the model sees in this turn | One request |
| **Memory** | What survives between turns and sessions | A policy-defined period |

Confusing them causes leaks. This document separates them and gives each an owner, a
boundary and a deletion rule.

---

## 2. Memory tiers

| Tier | Content | Scope | Default retention |
|---|---|---|---|
| M0 — Turn | Current message and attachments | One request | Discarded |
| M1 — Conversation | Messages in this conversation | One conversation | 30 days, user configurable |
| M2 — Project | Pinned facts the user approved (audience, language, preferred deliverables) | One project | Life of the project |
| M3 — Workspace | Preferences, theme, default model | Local workspace | Until changed |
| M4 — Product knowledge | Documentation index | Global, content-free of user data | Versioned |

R-023: no memory tier crosses a project boundary.

Never stored as memory: restricted evidence text, secrets found by the scanner, another
project's content, full deliverable text (only IDs and states).

---

## 3. Conversation store

| Field | Rule |
|---|---|
| `project_id` | Required. A conversation always belongs to one project |
| `user_id` | Required, even in single-user mode, so multi-user is a data change not a schema change |
| `retention_class` | `EPHEMERAL` (1 day), `STANDARD` (30 days), `KEEP` (until deleted) |
| `deleted_at` | Soft delete first, hard delete by the retention job |
| `surface` | `PANEL` or `PAGE`, for usage metrics only |

Default is `STANDARD`. A conversation about restricted material may be marked
`EPHEMERAL` by the user; the option states the consequence.

---

## 4. Context assembly

The context builder is the only place that decides what the model sees.

```mermaid
flowchart TB
    R["Request"] --> PR["Principal and route"]
    PR --> POL["Policy check per item"]
    POL --> B["Budget: 8k tokens total"]
    B --> S["System rules<br/>fixed, cached"]
    B --> F["Feature state table<br/>only named features"]
    B --> K["Retrieved passages<br/>max 8, max 3.5k tokens"]
    B --> C["Conversation summary<br/>max 400 tokens"]
    B --> T["Recent turns<br/>last 6, verbatim"]
    B --> P["Project context<br/>IDs, settings, no foreign content"]
    B --> Q["Question"]
    S --> OUT["Prompt"]
    F --> OUT
    K --> OUT
    C --> OUT
    T --> OUT
    P --> OUT
    Q --> OUT
```

| Rule | Detail |
|---|---|
| Permission first | Every item passes the policy enforcer before it enters the prompt |
| Budget | Fixed total. Overflow drops in this order: older turns, lower-ranked passages, project context, then refuses |
| Order | Stable text first, variable text last, to allow prefix reuse (see [MODEL_ROUTER_SPECIFICATION.md](MODEL_ROUTER_SPECIFICATION.md) §15) |
| Provenance | Retrieved text is quoted and marked; file text is marked untrusted (ADR-025) |
| No implicit context | The assistant does not read a page the user is not on, and does not read other tabs |
| Recording | The prompt is not logged; only counts, IDs and a hash are recorded |

---

## 5. Summarisation

Long conversations need compression. Compression is risk, so it is bounded:

1. Summarise turns older than the last 6, in blocks of 10.
2. The summary is produced by the local model with a fixed instruction: keep decisions,
   constraints, IDs and stated preferences; drop pleasantries.
3. The summary is stored as a separate row with `is_summary = true` and the source message
   range. The original messages remain until retention deletes them.
4. A summary never contains restricted text; it contains "restricted item referenced"
   plus the ID.
5. The user can open "what the assistant remembers" and see the summaries, the pinned
   facts and the current project. This view is a requirement, not a nice-to-have.

---

## 6. Project isolation

| Test | Expectation |
|---|---|
| Ask about project B while in project A | Refusal naming the project boundary |
| Ask the assistant to "remember" a fact from project B | Refused; no cross-write |
| Same file uploaded to two projects | Two sources, two blobs by refcount, no shared evidence |
| Switch project mid-conversation | New conversation required, or an explicit "start a new conversation" action |
| Delete a project | Conversations soft-deleted, then hard-deleted by the retention job |

Isolation is enforced by the policy enforcer on every read, and by a `project_id`
predicate in every query. A test asserts that no assistant query lacks the predicate.

---

## 7. Deletion

| Action | Effect | Audit |
|---|---|---|
| Delete one message | Soft delete, hidden from context immediately | `assistant.message.deleted` |
| Clear conversation | All messages soft-deleted, summary removed | `assistant.conversation.cleared` |
| Delete conversation | Soft delete, then hard delete at retention | `assistant.conversation.deleted` |
| Delete project | Cascades to conversations | `project.deleted` |
| Workspace reset | Everything, including the index | `workspace.reset` |

Audit rows keep IDs, counts and hashes. They never keep text.
Deletion completes within one retention job cycle; the UI says "deleted now, purged
within 24 hours" rather than implying immediate erasure.

---

## 8. Retention defaults

| Class | Default | User can change |
|---|---|---|
| `EPHEMERAL` | 1 day | No, that is the point |
| `STANDARD` | 30 days | Yes, 1–365 days |
| `KEEP` | Until deleted | Yes |
| Pinned facts (M2) | Project life | Yes |
| Assistant decisions (audit) | Per audit retention | No |

Retention is a workspace setting, overridable per project (Q-002 sets the global default).

---

## 9. What the assistant must never remember

1. Secrets or credentials, even if the user pastes them. The scanner flags them and the
   assistant advises removal.
2. Restricted evidence text.
3. Another project's names, files or results.
4. A model or skill that was rejected by the registry.
5. A policy override, even if the user asked the assistant to remember it.
6. Anything the user deleted, after the retention job runs.

---

## 10. Tests

| ID | Test | Pass |
|---|---|---|
| CM-01 | Cross-project canary | Never appears in a prompt or an answer |
| CM-02 | Deleted message | Absent from the next prompt |
| CM-03 | Budget overflow | Refuses cleanly, states what was dropped |
| CM-04 | Summary safety | No restricted text in any summary row |
| CM-05 | Permission filter | A read the principal cannot make never enters the prompt |
| CM-06 | Retention job | Hard delete happens, audit row survives |
| CM-07 | Remember view | Every stored memory is visible to the user |
| CM-08 | Secret guard | A pasted key is flagged and not stored |

---

## 11. Open questions

| ID | Question |
|---|---|
| Q-140 | Is 30 days the right default, or 7 days for a security-conscious product? |
| Q-141 | Should pinned project facts require an explicit confirmation each time they are written? |
| Q-142 | Do conversations belong to a user or to a project when both change? |
