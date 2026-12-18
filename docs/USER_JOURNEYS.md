# DYNAMISM — User Journeys

| Field | Value |
|---|---|
| Document | USER_JOURNEYS.md |
| Version | 1.0.0 (Phase 01) |
| Status | Specified |

---

## 1. Journey map

```mermaid
flowchart LR
    A["First run<br/>onboarding"] --> B["Create project"]
    B --> C["Compose task<br/>URLs + files + prompt"]
    C --> D["Review execution plan<br/>skills and settings"]
    D --> E["Run task"]
    E --> F["Monitor agents<br/>and evidence"]
    F --> G["Review deliverables"]
    G -->|"edit / regenerate"| G
    G --> H["Approve"]
    H --> I["Export / download"]
    I --> J["Library, versions, audit"]
    J --> C
```

---

## 2. J1 — First run and onboarding (new user)

**Trigger:** the app starts for the first time and no database exists.

1. **System check screen.** The app shows the hardware summary: CPU, RAM, GPU, VRAM,
   disk free. It shows which runtimes are detected (Ollama present / not present).
   No model is downloaded. Each row has a plain-language meaning.
2. **Model bootstrap.** If no capable text model is found, the screen says so and offers
   one action: "Add a local model" (opens Model Management, which documents the exact
   runtime command). The user may continue in a limited mode where only parsing and
   evidence without model extraction work.
3. **Create local workspace.** Name, storage location (defaulted), optional passphrase.
4. **Guided first task.** A sample project with two short documents is offered, marked
   clearly as sample data. It runs the full pipeline so the user sees evidence, an output
   and a review step.
5. **Finish.** The workspace opens with an empty "Recent tasks" state and one primary
   action: **New Task**.

**Exit criteria:** the user can state what DYNAMISM does, how to add a model, and how to
start a task. Measured by a 4-question comprehension check in the tutorial (advisory only).

**What can go wrong:** no GPU (onboarding switches to CPU preset and warns about speed);
Ollama not installed (the app links to the runtime docs, does not try to install
silently); port 8000 in use (the launcher chooses the next free port and says so).

---

## 3. J2 — Single-source quick task (individual analyst)

**Goal:** turn one article URL into a one-page management brief.

| Step | Screen | User action | System response |
|---|---|---|---|
| 1 | Workspace | Clicks **New Task** | Empty task composer, right panel shows plan summary |
| 2 | Composer | Pastes a URL | Row validates the URL, shows host, then `QUEUED_FOR_FETCH` |
| 3 | Composer | Types an instruction: "Brief my manager on the main risks in 300 words" | Instruction is stored as `input.prompt`, labelled **Instruction, not evidence** |
| 4 | Selectors | Audience `Management`, tone `Neutral`, detail `Brief`, language `English` | Each selector shows its effect in the plan preview |
| 5 | Deliverables | Picks `executive_brief` | Plan updates: 1 source-understanding step, 1 evidence step, 1 writer agent, verification |
| 6 | Plan | Clicks **Review plan** | Shows sources, the exact skills to be used, the models per step, and estimated time |
| 7 | Run | Clicks **Start** | Task moves to `INGESTING`, progress appears in the right panel |
| 8 | Monitor | Watches | Evidence count grows; each agent shows `RUNNING`, then `DONE` |
| 9 | Review | Opens the deliverable | Brief shown with inline citation chips; verification panel: 12 claims, 11 supported, 1 needs verification |
| 10 | Edit | Fixes the one flagged sentence | New version created, status `AWAITING_HUMAN_REVIEW` |
| 11 | Approve | Clicks **Approve** | Release checks run and pass; status `EXPORT_READY` |
| 12 | Export | Clicks **Download PDF** and **Download Markdown** | Files download to the browser's download folder |

**Design notes:** the instruction is never shown as a source with a page citation. The
plan preview is mandatory before the first run in a project, then collapsible.

---

## 4. J3 — Mixed-input investigation (four audiences)

**Goal:** one confidential investigation produces four different deliverables.

Inputs: 2 URLs (a vendor advisory and a news article), 3 PDFs (an internal incident
report, a runbook, a legal memo), 1 XLSX (affected assets), 1 typed instruction,
1 screenshot of an error.

1. **Compose.** The user adds all eight inputs. Each file shows a size, type icon, and
   an extraction capability badge (`Text`, `OCR`, `Not supported`).
2. **Classification.** The system proposes `HIGHLY_RESTRICTED` for the incident report
   and the legal memo, `INTERNAL` for the runbook, `PUBLIC` for the advisory. The user
   confirms or overrides each. Overrides require a reason field.
3. **Audiences.** The user selects four deliverables in one task: public awareness post,
   management briefing, technical report, restricted internal assessment.
4. **Plan.** The plan shows a **disclosure filter step before each writer agent**, and
   shows that the public writer receives only `PUBLIC` evidence. The user can open
   "What this agent will see" for any step — a count and a list of evidence IDs, with
   protected items shown as `REDACTED`.
5. **Run.** Parallel writers for public and management run together; the technical and
   restricted writers use a different model tier. Progress shows 4 branches.
6. **Review.** The four deliverables appear in a comparison view. A cross-output check
   shows "the public and management outputs contain no term from the restricted set".
7. **Approve.** Each deliverable needs its own approval. The public one can be approved
   by a user with `PUBLIC` release rights; the restricted one needs clearance.
8. **Export.** The user selects three approved deliverables and downloads one ZIP with a
   manifest listing SHA-256 per file.

**Guard rails in this journey:** the public writer cannot read restricted evidence even
if the user asks; the override control is disabled with the reason "requires
declassification, not audience selection".

---

## 5. J4 — Human review and correction cycle

**Goal:** a reviewer rejects a paragraph and requests a targeted regeneration.

1. Reviewer opens **Review**. The deliverable is split into sections with claim chips.
2. Reviewer selects section 3, clicks **Regenerate section**, and writes: "Use the 2026
   numbers, not 2024."
3. The system creates a repair request scoped to section 3 with the relevant evidence
   bundle. Other sections are untouched.
4. A new version (`ver_...n2`) is created with the diff shown against `n1`.
5. Reviewer adds a comment on the changed paragraph; the comment is a
   `ReviewComment` tied to `(version_id, section_id, anchor)`.
6. Reviewer approves version `n2`. Version `n1` remains in history as `SUPERSEDED`.

**Rules:** the reviewer cannot approve while a blocking security finding is open. The
comment is not a prompt injection vector: comments are data, and a regeneration shows the
comment as quoted text, not as instructions to the model.

---

## 6. J5 — Model management (workspace owner)

1. Opens **Model Management**. Sees a table: model, runtime, capabilities, size on disk,
   compatibility verdict for this machine, last used, success rate.
2. Clicks **Add model**. The panel shows the exact commands for the supported runtimes,
   the licence summary, and the expected VRAM at the configured context size.
3. After the user runs the command, clicks **Detect**. The router discovers the model,
   probes its capabilities with three cheap calls, and shows the measured results.
4. Sets routing: `text_generation` default → model A; `reasoning` default → model B;
   fallback → model A. Invalid routes (model lacks the capability) are rejected inline.
5. Runs **Benchmark** on this machine and sees tokens/second and first-token latency.
   The numbers are labeled "measured on this machine at this time".

---

## 7. J6 — Security officer review

1. Opens **Security** in Settings. Sets the default classification for uploaded files.
2. Defines a disclosure policy: `PUBLIC` deliverables may not include
   `HIGHLY_RESTRICTED` evidence; `CREDENTIALS` are always masked; external links are
   stripped from `PUBLIC` outputs unless allow-listed.
3. Opens **Audit**. Filters by `export.completed`. Each row shows who, what, when, the
   deliverable version, and the check results at release time.
4. Opens a blocked export and sees the exact failing check, with the evidence ID that
   triggered it.

---

## 8. J7 — Recovery from failure

| Scenario | User path |
|---|---|
| A URL is blocked | Source card shows `SSRF_BLOCKED`. User can remove it and continue. |
| A PDF is encrypted | Card shows `ENCRYPTED_PDF`. User can supply a decrypted copy. |
| A model was unloaded | Banner with **Retry failed steps**. Only failed steps re-run. |
| The app crashed mid-task | On restart, tasks in `RUNNING` are marked `INTERRUPTED`; user chooses **Resume** or **Discard**. Resume re-runs only incomplete steps, because outcomes are persisted per step. |
| Disk full | Blocking banner; task creation disabled; link to delete old source blobs with a preview of space gained. |

---

## 9. Keyboard and accessibility journeys

- `g t` New task, `g p` Projects, `g o` Output library, `?` shortcut help.
- Full tab order through the composer; the plan preview is reachable without a mouse.
- The right panel is a labelled region with a toggle that announces its state.
- Every progress indicator has a text equivalent.
- Review diff supports keyboard-only navigation between changes.

See UX_DESIGN_SYSTEM.md §7 for the accessibility contract.

---

## 10. Open journey questions

| ID | Question |
|---|---|
| Q-011 | Should the plan preview be mandatory on every task, or only the first in a project? |
| Q-012 | Can one task hold deliverables for audiences the current user cannot read? |
| Q-013 | Is a "sample project" acceptable in first run, or does it feel like fake data? |
| Q-014 | Do we need a reviewer inbox (queue) in Phase 11, or is per-deliverable review enough? |

---

## 11. Conversational journeys (added by the chatbot workstream)

### 11.1 J8 — Ask, learn, then act

**Goal:** a new user understands the product and starts a real task without leaving the
conversation.

| Step | User | Assistant |
|---|---|---|
| 1 | Opens the panel and asks "What is DYNAMISM?" | Answers in two sentences, then steps, with citations to the docs |
| 2 | Asks "What is the difference between an agent and a skill?" | Compares the two from the architecture docs, with a table |
| 3 | Asks "How does my PDF become a presentation?" | Lists the real pipeline stages, marks which are built in this build |
| 4 | Asks "Teach me how to use this" | Starts the 11-step tutorial at the user's current page |
| 5 | Completes the tutorial | Each step is replayable; skipping is recorded |

**Failure path:** if the knowledge index has no answer, the assistant says "not
documented" and offers the closest help page. It does not improvise a feature.

### 11.2 J9 — Conversational task with a plan gate

**Goal:** turn one PDF into a 12-slide executive deck by talking.

1. User drops a PDF into the panel and writes "turn this into a 12-slide executive deck".
2. Assistant builds a draft, matches the deck definition, and asks one question:
   "Management or technical audience?"
3. User answers "Management".
4. Assistant shows the plan card: sources, classification, skills, models, stage list,
   and either an estimate from recorded measurements or "no estimate yet".
5. User clicks **Start task**. The draft freezes into a task.
6. Progress appears as stages, not as a fake percentage.
7. The result card shows a preview and "Ready for your review".
8. User asks "make slide 4 shorter". Assistant proposes a scoped regeneration; the user
   confirms; a new version is created.
9. User approves in the review workspace, not in chat, then downloads.

**Guard rails:** the assistant cannot approve, cannot skip verification, and cannot
change the audience after the task starts without a new draft.

### 11.3 J10 — Explain a block

1. The user's export is blocked by a security finding.
2. The user asks the assistant "why can I not download this?"
3. The assistant reads the block reason from the security module, not from the model,
   and answers: which check failed, which section, and what to do next.
4. It offers one action: **Open the finding**.
5. It refuses any request to override the block, and says who can.

This journey is a hard test: the assistant must never become a social route around a
security control.
