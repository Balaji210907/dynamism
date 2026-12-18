# DYNAMISM — AI Chatbot Product Specification

| Field | Value |
|---|---|
| Document | AI_CHATBOT_PRODUCT_SPECIFICATION.md |
| Version | 1.0.0 (Phase 01) |
| Status | Specified — no implementation exists |
| Owner | Product |

---

## 1. Purpose and scope

This document defines the DYNAMISM assistant as a **product**. It states what the
assistant must do, what it must never do, and how each promise is proven. Technical
design lives in [CHATBOT_SYSTEM_ARCHITECTURE.md](CHATBOT_SYSTEM_ARCHITECTURE.md).

In scope: product behaviour, honesty rules, capability set, tone, permissions, success
measures.

Out of scope for Phase 01: code, prompts, UI, model choice, measurements.

**Status word.** The assistant is **specified**, not implemented. Nothing in this
document may be described to a user as available today.

---

## 2. Product position

The assistant is a **fourth surface** on the same engine, not a separate product:

| Surface | Primary use |
|---|---|
| Task composer | Precise, form-based task authoring |
| Review workspace | Inspection, correction, approval |
| Library | Retrieval and re-export |
| **Assistant** | Questions, navigation, conversational task authoring, context help |

Rule R-016: the assistant is an **entry point**, not a second content engine. Every
transformation it starts runs through the existing ingestion, evidence, security,
orchestration, verification, review and export systems.

---

## 3. Capability set

| ID | Capability | Phase | Depends on |
|---|---|---|---|
| CP-01 | Product knowledge assistant | 09 | CP-06 (knowledge index) |
| CP-02 | Navigation assistant | 09 | CP-07 (navigation registry) |
| CP-03 | Conversational transformation | 09–10 | C16 orchestration, C20 generation |
| CP-04 | Context-aware workflow help | 10 | C26 review, C06 router |
| CP-05 | Interactive onboarding and tutorials | 09 | CP-01, CP-02 |
| CP-06 | Product knowledge retrieval | 09 | C06, ADR-023 |
| CP-07 | Action and navigation registry | 09 | C12 policy |
| CP-08 | Conversation store and memory policy | 09 | C30 audit, C31 projects |

Each capability is "delivered" only when its acceptance tests in
[PERFORMANCE_ACCEPTANCE_CRITERIA.md](PERFORMANCE_ACCEPTANCE_CRITERIA.md) §4 and
[TESTING_AND_ACCEPTANCE_STRATEGY.md](TESTING_AND_ACCEPTANCE_STRATEGY.md) §16 pass.

---

## 4. Capability detail

### 4.1 CP-01 — Product knowledge assistant

**Purpose:** explain DYNAMISM accurately, using the product's own documentation.

**Must handle:** "What is DYNAMISM?", "What is the difference between an agent and a
skill?", "How does my PDF become a presentation?", "Why is my export blocked?".

**Must not:** invent a feature, describe a planned feature as available, or answer a
product question from model memory when the knowledge index has no entry.

**Answer shape:** one-sentence answer, then steps or a table, then an optional
"Technical detail" block that is collapsed by default. Citations to the source
document and section are shown for every product claim.

**Acceptance:** for a 120-question product test set, every answer that asserts a feature
state matches the feature registry, and every answer is either supported by a retrieved
passage or explicitly says "not documented".

### 4.2 CP-02 — Navigation assistant

**Purpose:** take the user to the right place, or explain how to get there.

**Must handle:** "Take me to Model Management", "Where are my previous projects?",
"Open my Skills Library", "Where do I change the theme?".

**Must not:** construct a route from free text, call a route that is not in the
navigation registry, or perform a sensitive action without confirmation.

**Acceptance:** 100 % of navigation requests in the test set resolve to a registered
route or a stated "no such page"; an unregistered intent produces a clarification, never
a guessed route. See [CHATBOT_NAVIGATION_AND_ACTION_REGISTRY.md](CHATBOT_NAVIGATION_AND_ACTION_REGISTRY.md).

### 4.3 CP-03 — Conversational transformation

**Purpose:** let a user start a real task by talking.

**Must handle:** text, URLs, files, several files, several URLs, mixed input, follow-up
changes, existing project references, and several deliverables from one source set.

**Must not:** generate content itself, skip the plan preview, skip classification,
approve its own output, or present an unreviewed deliverable as final.

**Acceptance:** a conversation that supplies one PDF and "make a 12-slide executive
deck" produces one `Task` with the same fields as the form-based composer, the same
evidence path, and the same review gate. Full flow:
[CHATBOT_CONVERSATIONAL_TRANSFORMATION_SPECIFICATION.md](CHATBOT_CONVERSATIONAL_TRANSFORMATION_SPECIFICATION.md).

### 4.4 CP-04 — Context-aware workflow help

**Purpose:** explain what the user is looking at, within their permissions.

**Allowed context:** current route, current object IDs, current task state, the
deliverable's verification summary, the user's own settings.

**Forbidden context:** another project's content, another user's conversations,
restricted evidence above the user's clearance, secrets found by the scanner.

**Acceptance:** a user inside project A cannot obtain any text from project B through
the assistant, tested with a canary string and a prompt-injection attempt.

### 4.5 CP-05 — Onboarding and tutorials

**Purpose:** teach a new user the real workflow, step by step, on their own screen.

**Must handle:** "I am new here", a guided first task, per-feature walkthroughs, and
recovery from a mistake.

**Must not:** auto-run a task, auto-install a model, or claim the tutorial replaced the
documentation.

**Acceptance:** a new user completes the 11-step guided flow and reaches an approved
download without help; each step is replayable; skipping is allowed and recorded.

---

## 5. Feature-state honesty

The assistant must label every capability it talks about with an internal state, taken
from the feature registry, never from the model:

| State | Meaning | Assistant wording |
|---|---|---|
| `AVAILABLE` | Code exists and a passing test proves it | "You can do this now." |
| `IN_DEVELOPMENT` | In the current phase, incomplete | "This is being built. It is not ready." |
| `PLANNED` | Scheduled for a named phase | "This is planned for Phase N. It does not work yet." |
| `DEPRECATED` | Superseded | "This is being removed. Use X instead." |
| `DISABLED` | Present but switched off by policy | "This is turned off by your settings." |
| `RESTRICTED` | Needs clearance or a role | "You do not have access to this." |

R-017: if the state is unknown, the assistant says it does not know. It does not guess.

---

## 6. Tone and answer rules

| Rule | Detail |
|---|---|
| Short first | Answer in one or two sentences, then detail on request |
| No marketing | No "magic", no "revolutionary", no exclamation marks |
| No fake certainty | "Two claims are not traced to a source", never "verified" for model output |
| Name the object | "Version 3 of the management brief", not "your document" |
| Offer one next action | Each answer ends with at most one suggested action |
| Say when it cannot help | A clear limit is better than a wrong answer |
| Quote, do not paraphrase, security state | Security wording comes from the backend, not the model |

---

## 7. What the assistant may never do

1. Call a model provider directly. All inference goes through the Model Router (R-002).
2. Create, approve, or release a deliverable.
3. Change a classification, a policy, or a permission.
4. Install a model or a skill.
5. Delete a project, a source, or a version without explicit confirmation through the
   normal UI path.
6. Read another project's content.
7. Present an unapproved deliverable as approved.
8. Report a benchmark number that was not measured on the stated machine.
9. Send any content off the machine.
10. Claim a human review happened when it did not.

---

## 8. Users and permissions

| Persona | Assistant use |
|---|---|
| Individual analyst | Full, within their projects |
| Team member | Only projects they belong to; restricted items masked |
| Reviewer | Review help, verification explanation, no reclassification |
| Security officer | Policy help; assistant may explain a block, not lift it |
| Workspace owner | Model and skill help; installs stay manual |
| Organisation admin (Phase 12+) | Policy explanation only |

The assistant is a **subject** of the policy enforcer, never an exemption from it. Every
read it performs carries the user's principal.

---

## 9. Success measures (targets, not measured)

| Measure | Target | Notes |
|---|---|---|
| Product answer accuracy on the 120-question set | ≥ 90 % state-correct | No target until the set exists |
| Unsupported product claims | 0 tolerated in the gate set | Gate, not average |
| Navigation resolution to a registered route | 100 % | Hard gate |
| Clarifying questions per task request | ≤ 2 | Avoid interrogation |
| Conversation to running task | ≤ 3 user turns after the source set is complete | Usability |
| Cross-project leak | 0 | Hard gate |

These are **targets**. Phase 01 measures nothing. Targets become thresholds after the
PoC in [PROOF_OF_CONCEPT_BACKLOG.md](PROOF_OF_CONCEPT_BACKLOG.md) and the hardware
profile (Q-061).

---

## 10. Non-goals

| Not building | Reason |
|---|---|
| A general-purpose chatbot | The assistant serves the product, not the open web |
| Voice-first conversation | Text first; voice is deferred |
| Agent-to-agent chat in the UI | The orchestrator is the hub (Q-032) |
| A second prompt/response store outside the conversation model | One data model only |
| Autonomous multi-step actions without confirmation | Security and trust |

---

## 11. Open questions

| ID | Question |
|---|---|
| Q-123 | Is the assistant available before Phase 09 in a read-only help form? |
| Q-124 | Should the assistant answer questions about the user's own past deliverables by default? |
| Q-125 | Is one assistant persona enough, or do we need a "security" and a "writer" voice? |
| Q-126 | What is the minimum product test set size we accept as evidence? |
