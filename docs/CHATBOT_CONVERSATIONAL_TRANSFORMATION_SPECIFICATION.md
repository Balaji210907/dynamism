# DYNAMISM — Chatbot Conversational Transformation Specification

| Field | Value |
|---|---|
| Document | CHATBOT_CONVERSATIONAL_TRANSFORMATION_SPECIFICATION.md |
| Version | 1.0.0 (Phase 01) |
| Status | Specified — no implementation exists |
| Owner | Product + Architecture |

---

## 1. Purpose

A user must be able to turn a conversation plus source material into a real DYNAMISM task,
with the same guarantees as the form-based composer.

R-021: a task created in conversation and a task created in the composer must produce the
same records, the same evidence path, the same security checks and the same review gate.

There is **one** transformation engine. The assistant produces a `TaskDraft`; the
orchestrator does the work.

---

## 2. The fifteen steps

| # | Step | Owner | Output |
|---|---|---|---|
| 1 | Understand the requested transformation | Intent classifier | `intent = START_TASK`, slots |
| 2 | Identify the source material | Conversation + attachments | Source set or a specific question |
| 3 | Ask for essential missing information only | Assistant | At most 2 questions |
| 4 | Identify the target audience | Slots or default from the project | `audience` |
| 5 | Determine the output format | Deliverable matcher | 1..n deliverable definitions |
| 6 | Recommend relevant skills | Skill router | Ranked skills with reasons |
| 7 | Prepare a task plan | Planner adapter | `TaskDraft` + plan |
| 8 | Show the proposed execution steps | UI | Plan card |
| 9 | Obtain approval to start | User | `confirm_token` |
| 10 | Trigger the orchestration engine | Orchestrator | `Task` |
| 11 | Display progress | Event stream | Step and stage states |
| 12 | Present the result | Preview adapter | Deliverable preview |
| 13 | Allow edit and regeneration | Review adapter | New version |
| 14 | Verification and human review | Verification + review | Findings, gate state |
| 15 | Approved export and download | Export module | File or ZIP |

Steps 10–15 are **not** re-implemented. The assistant calls the existing routes.

---

## 3. Slot model

```text
TaskDraft
  draft_id (drf_), conversation_id, project_id
  sources[]            url | file | prompt | existing_source_id
  instruction          free text, always labelled instruction, never evidence
  audience             PUBLIC | MANAGEMENT | TECHNICAL | INTERNAL | RESTRICTED | CUSTOM
  tone, language, detail_level, objective
  deliverables[]       deliverable definition ids
  skills[]             explicit, suggested, excluded
  classification_hint  proposed, confirmed by the user
  constraints          length, deadline, must_include, must_exclude
  missing[]            slot names still unknown
```

| Field | Required before start | Default if absent |
|---|---|---|
| `sources` | Yes, at least one usable | Ask |
| `instruction` | No | "Transform for the selected audience" |
| `audience` | Yes | Project default, stated in the plan |
| `deliverables` | Yes | Ask, with 3 suggestions |
| `tone`, `language` | No | Neutral, workspace language |
| `skills` | No | Router suggestions, shown and editable |

R-022: the assistant asks for a slot only when the task cannot start without it. A missing
optional field gets a stated default, not a question.

---

## 4. Question discipline

| Rule | Detail |
|---|---|
| Maximum | 2 questions before the plan |
| Form | One question per turn, with 2–4 named options plus free text |
| Never ask | Something already in the project, the source set, or the settings |
| Never ask | For a permission the user does not have |
| Always ask | Audience when the deliverable family changes with audience |
| Always state | A default you chose on the user's behalf |

An interrogation loop is a product failure. If two questions do not resolve the task, the
assistant shows the plan with the gaps marked and lets the user fix them in the composer.

---

## 5. Input handling

| Input | Handling |
|---|---|
| Text pasted in chat | Becomes `input.prompt`; if the user says "this is the source", it is also stored as a text source, labelled by the user |
| URLs | Validated by the ingestion rules first; a blocked URL is reported before the task exists |
| Files | Uploaded through the normal upload path, virus and type checks included |
| Several files | One source each, order preserved, shown as a list |
| Mixed sources | Allowed; the plan shows the mix and any capability gap |
| Existing project reference | Resolved by ID, permission checked, never by title alone |
| Follow-up instruction | Patches the draft; the plan re-renders, the task is not restarted |
| Several deliverables | One task, several definitions, one review per deliverable |

Rule: an attachment in chat is a **real source**. It is not a temporary blob. It is
subject to retention, classification and deletion like any other source.

---

## 6. Plan card

The card is the contract the user approves. It shows:

```text
Task draft · 3 sources · 2 deliverables
Audience      Management (chosen by you)
Language      English
Deliverables  Executive brief (PDF, DOCX) · 12-slide deck (PPTX)
Skills        Executive summary, Data storytelling  (+2 excluded)
Evidence      3 sources: 1 PUBLIC, 1 INTERNAL, 1 HIGHLY_RESTRICTED (will be filtered)
Pipeline      extract(3) → evidence → classify → plan → write(2) → verify → review
Models        text: <model>, reasoning: <model>  (from routing)
Estimate      2–4 min on this machine (based on recorded measurements, not a promise)
```

Two controls: **Edit in composer** and **Start task**. "Start task" is disabled with a
reason while a blocking gap exists.

Honesty rules for the estimate:

- If no measurement exists for a comparable task on this machine, the card says "no
  estimate yet" instead of a number.
- The estimate is a range, labelled with the hardware fingerprint and the date of the
  measurement.
- A wrong estimate is a finding, not a silent correction.

---

## 7. From draft to task

```mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant A as Assistant
    participant O as Orchestrator
    participant W as Worker pool
    participant V as Verification

    U->>A: "Make an executive deck from this PDF"
    A->>A: build draft, match deliverables
    A-->>U: plan card with 2 gaps
    U->>A: "Management, 12 slides"
    A->>A: patch draft, re-render plan
    U->>A: Start
    A->>O: POST /tasks with draft_id and confirm token
    O->>O: validate plan, permissions, classification
    O-->>A: task_id, status QUEUED
    O->>W: parse and extract
    W-->>O: blocks and CES
    O->>O: run agents and skills
    O->>V: verify claims and privacy
    V-->>O: findings
    O-->>A: review.required
    A-->>U: result card with preview and review link
```

The draft is **frozen** into the task. Editing the conversation afterwards does not change
a running task; it creates a new draft.

---

## 8. Progress in conversation

| Stage group | Shown as | Source of truth |
|---|---|---|
| Queued | Position and reason | `task` row |
| Ingesting | Per-source state | `source` rows |
| Evidence | Count of claims and entities | CES counts |
| Writing | Per-deliverable step state | `workflow_step` rows |
| Verifying | Check name and state | verification report |
| Review | "Ready for your review" | deliverable state |

Rules:

- Progress comes from persisted events, not from the model's description. The model may
  phrase it; it may not invent it.
- A stalled stage becomes "waiting" with a reason, not a spinner that never ends.
- Cancellation from chat is a `MUTATE` action with confirmation.
- The assistant may not mark a step complete. Only the orchestrator can.

---

## 9. Multiple deliverables from one source set

Allowed and expected. Constraints:

1. One task, one evidence build, one security pass per deliverable.
2. Each deliverable has its own review and approval.
3. A restricted deliverable in the same task does not block a public one.
4. The chat shows one card per deliverable with independent state.

This mirrors journey J3 in [USER_JOURNEYS.md](USER_JOURNEYS.md).

---

## 10. Editing and regeneration by conversation

| User says | Assistant does |
|---|---|
| "Make section 3 shorter" | Creates a scoped regeneration request for section 3 |
| "Use the 2026 numbers" | Attaches the instruction to the scoped request, shows the evidence it will use |
| "Regenerate the whole deck" | Proposes a full regeneration with a stated cost |
| "Why is this claim flagged?" | Opens the verification detail for that claim |
| "Approve it" | Refuses: approval happens in review, and offers the review link |

Every edit creates a new immutable version. Approval never carries over (R-010).

---

## 11. Failure handling

| Failure | Assistant behaviour |
|---|---|
| URL blocked by SSRF policy | Name the rule, offer to remove the URL |
| Unsupported file type | Name the type, list supported types, keep other sources |
| No model for a capability | Show which step cannot run, offer to continue without it |
| Classification conflict | Ask for confirmation with a reason field, never override silently |
| Plan invalid after edit | Show the exact step and gap, do not start |
| Task fails mid-run | Show the failed step and the partial outputs, offer retry of failed steps only |

---

## 12. Tests

| ID | Test | Pass |
|---|---|---|
| CT-01 | Parity | Chat task equals composer task, field by field |
| CT-02 | Question cap | No more than 2 questions before a plan |
| CT-03 | Mixed input | 2 URLs + 2 files + 1 prompt produce 5 sources in order |
| CT-04 | Blocked URL | Reported before task creation, task not created |
| CT-05 | Frozen plan | Editing the chat after start does not change the task |
| CT-06 | No self-approval | "Approve" never changes a deliverable state |
| CT-07 | Honest estimate | No number appears without a recorded measurement |
| CT-08 | Cancel | Cancellation stops new steps within one scheduler tick |
| CT-09 | Multi-deliverable | Two deliverables, two independent reviews |
| CT-10 | Progress truth | Displayed progress matches `task_event` rows |

---

## 13. Open questions

| ID | Question |
|---|---|
| Q-137 | Can a user start a task from chat before any model is installed, using deterministic extraction only? |
| Q-138 | Should the plan card be skippable for repeat tasks in the same project? |
| Q-139 | Do we allow voice input for the instruction field in Phase 10? |
