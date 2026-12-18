# DYNAMISM — Chatbot UX and Interaction Specification

| Field | Value |
|---|---|
| Document | CHATBOT_UX_AND_INTERACTION_SPECIFICATION.md |
| Version | 1.0.0 (Phase 01) |
| Status | Specified — no UI exists |
| Owner | Design |

---

## 1. Placement decision

Three options were compared:

| Option | Strength | Weakness | Verdict |
|---|---|---|---|
| Floating bubble | Always reachable | Covers content, feels like a support widget, hard for long tasks | Rejected as primary |
| Global slide-over panel | Reachable from every page, keeps context, does not cover the main column | Narrow for plans and previews | **Adopted** |
| Full-page workspace | Room for plans, previews, long conversations | Leaves the current page | **Adopted for deep work** |

R-024: the assistant has two surfaces — a docked panel (default, 400 px) and a full page
at `/assistant`. The panel expands to the full page when a task plan, a preview or a long
answer needs room.

The panel is resizable between 360 and 560 px, collapsible to a 48 px rail, and never
covers the review workspace's approve control.

---

## 2. Layout

```text
┌─────────────────────────────────────────────┬───────────────────────┐
│ Main workspace                              │ Assistant panel       │
│                                             │ ┌───────────────────┐ │
│                                             │ │ Context chip      │ │
│                                             │ │ Project · Page    │ │
│                                             │ ├───────────────────┤ │
│                                             │ │ Messages          │ │
│                                             │ │ Steps, tables,    │ │
│                                             │ │ citations, cards  │ │
│                                             │ ├───────────────────┤ │
│                                             │ │ Plan card         │ │
│                                             │ │ [Edit] [Start]    │ │
│                                             │ ├───────────────────┤ │
│                                             │ │ Composer          │ │
│                                             │ │ files, url, @skill│ │
│                                             │ └───────────────────┘ │
└─────────────────────────────────────────────┴───────────────────────┘
```

---

## 3. Components

| Component | Behaviour |
|---|---|
| Context chip | Shows current project and page. Click opens a scope menu. Never shows restricted titles |
| Message list | Virtualised after 200 messages; the streaming message is isolated from list measurement |
| Composer | Multi-line, grows to 8 lines, `Enter` sends, `Shift+Enter` newline, `Cmd/Ctrl+K` clears |
| Attachment tray | Thumbnails or type icons, size, remove, and an extraction-capability badge |
| URL input | Paste detection, host preview, validation state |
| Skill mention | `@` opens the skill picker; chosen skills become chips with activation mode |
| Suggested prompts | At most 3, context-specific, dismissible |
| Plan card | Steps, models, evidence counts, estimate or "no estimate yet" |
| Progress card | Per-stage state with text, not a lying percentage |
| Result card | Preview thumbnail, deliverable state, review link |
| Citation chip | `[1]` to `[8]`, opens the passage in a side popover |
| Feature-state badge | `Available` / `Planned for Phase 11` / `Turned off` |
| Error card | What happened, what to do, one action |
| Action proposal | Name, effect, arguments summarised, Confirm and Cancel |

---

## 4. Response formats

| Format | When | Rules |
|---|---|---|
| Short prose | Default | Two sentences, then optional detail |
| Steps | Procedures | Numbered, one action per step, imperative verb |
| Table | Comparisons, states | Header always visible, no merged cells |
| Citation list | Product answers | `doc §section`, clickable |
| Plan card | Before a task | Structured, editable, never free text |
| Progress card | During a task | Stage name, state, elapsed, next |
| Diff summary | After regeneration | What changed, by section |
| Error card | Any failure | Code, plain meaning, recovery |
| Tutorial step | Onboarding | One instruction, one target, Skip and Next |

The assistant must not dump a wall of text. Detail is available behind "Technical detail",
collapsed by default.

---

## 5. Streaming and responsiveness

| Rule | Value | Basis |
|---|---|---|
| Show a thinking state immediately | < 300 ms after send | Perceptual guidance: below 1 s feels immediate |
| First token | Target < 1 s; never silent beyond 4 s | Controlled studies report degraded experience above ~4 s |
| Never exceed 8 s with no content | Show stage, or an honest "still working" | Waiting studies report negative evaluation past ~8 s |
| Token cadence | Smooth; do not batch a full answer then paint | Batching hides load and feels broken |
| Long task | Event-driven stages, not a token stream | Tokens are not progress |
| Stalled stream | After 10 s with no event, show "waiting for the model" and a cancel | Silence is a defect |

**Do not conflate two speeds.** Token streaming speed is not task completion speed. The
UI must show stage progress for the pipeline and token streaming for text, separately.

The research caveat is recorded: faster first-token is not always better perceived. One
controlled study found 2 s first-token rated *less* thoughtful than 9 s. DYNAMISM chooses
honesty over theatre: no artificial delay, but also no fake "thinking" animation that
implies work that is not happening.

---

## 6. Progress honesty

| Situation | Show | Never show |
|---|---|---|
| Deterministic stage list, unknown duration | Steps with current step marked | A percentage |
| Measured comparable task exists | Range with machine and date | A single exact number |
| Two of five stages done | "2 of 5 stages" | "40 %" implying time |
| Stage waiting on a model load | "Loading model, first use" | Frozen spinner |
| Failure | Error card with code | A spinner that continues |

If a stage ends without its event, the UI shows `Unexpected end` after the timeout, not a
completed state. No indicator may claim completion that the backend did not send.

---

## 7. Accessibility

| Requirement | Implementation |
|---|---|
| Streaming text | Tokens render in a non-live node; a separate `role="status"` region announces "Response complete" |
| Message log | `role="log"`, `aria-live="polite"`, `aria-relevant="additions"` |
| Progress | `role="progressbar"` with `aria-valuetext` when determinate; a status region when not |
| Keyboard | `Alt+A` toggles the panel; `Esc` closes; focus returns to the trigger |
| Focus | A new message does not steal focus; the composer keeps it |
| Reduced motion | No typing animation when `prefers-reduced-motion` is set |
| Contrast | Same tokens and thresholds as the product |
| Screen reader testing | NVDA on Windows at each phase gate |
| Timeout | No action requires a response within a time limit |

W3C basis: WCAG 2.2 SC 4.1.3 requires status messages to be programmatically
determinable without focus; `log` and `status` are the accepted roles. Announcing every
token is explicitly discouraged as "chatty".

---

## 8. Performance of the chat surface

| Concern | Rule |
|---|---|
| Long transcripts | Virtualise beyond 200 messages; keep the streaming message outside the measured list |
| Markdown | Incremental parsing of the tail only; no full re-parse per token |
| Code blocks | Highlight after the block closes, not per token |
| Images and previews | Lazy, with fixed aspect boxes to avoid layout shift |
| Panel open | Must not re-render the main workspace; separate React subtree |
| Streaming | Batch DOM updates per animation frame, not per token |
| Memory | A conversation over 1,000 messages is paginated, not held whole |

Measured context: per-token full-document markdown re-parsing is the dominant cost in
published streaming-render benchmarks; block memoisation and tail-only parsing remove most
of it. Sources: [DEVELOPER_COMMUNITY_INTELLIGENCE.md](DEVELOPER_COMMUNITY_INTELLIGENCE.md).

---

## 9. Empty, loading and error states

| State | Copy |
|---|---|
| No conversation | "Ask about DYNAMISM, or start a task. I can read what is on this page." |
| No model | "Text generation is unavailable. I can still show help pages." |
| No project | "Create a project first, so your task has a home." |
| Denied | "That page needs a permission you do not have." |
| Retrieval empty | "I do not have that in the product documentation." |
| Model error | "The model stopped. Your draft is safe. Retry?" |

No exclamation marks, no emoji, no "Oops".

---

## 10. Tutorial flow

```text
1 Project     → create or choose
2 Sources     → add one file or URL
3 Instruction → write what you want
4 Audience    → pick one
5 Output      → pick one deliverable
6 Skills      → review suggestions
7 Plan        → read the steps
8 Start       → run
9 Agents      → watch stages
10 Review     → inspect claims
11 Download   → export the approved file
```

Each step: title, one sentence, the target element highlighted, `Next`, `Skip`, and a
"why this matters" line. Progress is stored per user, so a tutorial resumes.

A tutorial never performs a real action without the user's click, and never marks an
output approved.

---

## 11. Tests

| ID | Test | Pass |
|---|---|---|
| CX-01 | Keyboard only | Panel, composer, cards and citations usable without a mouse |
| CX-02 | Screen reader | Completion announced once, not per token |
| CX-03 | Long transcript | 1,000 messages scroll at 60 fps target, no unbounded growth |
| CX-04 | Progress honesty | No percentage appears without a measurement |
| CX-05 | Streaming failure | Stalled stream shows a waiting state and cancel |
| CX-06 | Layout | Panel does not cover the approve control at 1024 px |
| CX-07 | Reduced motion | No typing animation with the preference set |
| CX-08 | Error recovery | Every error card has one working action |

---

## 12. Open questions

| ID | Question |
|---|---|
| Q-143 | Is a 400 px default panel wide enough for the plan card on 1280 px screens? |
| Q-144 | Do we keep a conversation sidebar, or is one conversation per project enough? |
| Q-145 | Should the assistant appear inside the review workspace at all, given the risk of distraction? |
