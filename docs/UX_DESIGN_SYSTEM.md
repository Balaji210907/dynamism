# DYNAMISM — UX Design System

| Field | Value |
|---|---|
| Document | UX_DESIGN_SYSTEM.md |
| Version | 1.0.0 (Phase 01) |
| Status | Specified — no UI exists |

---

## 1. Design intent

DYNAMISM is a professional workspace for work that has consequences. The interface must
look calm, dense enough for experts, and honest about system state. It must never imply
that something is verified, approved or complete when it is not.

Three principles:

1. **State is visible.** Every object shows its lifecycle state in words, not only colour.
2. **Evidence is one click away.** Any generated sentence can show its support.
3. **Controls are real.** A control that cannot act is disabled with a stated reason.

---

## 2. Visual language

### 2.1 Colour tokens

Semantic tokens, not raw colours. Both themes implement the same token names.

| Token | Light | Dark | Use |
|---|---|---|---|
| `--bg-canvas` | `#FFFFFF` | `#0B0D10` | App background |
| `--bg-surface` | `#F7F8FA` | `#14171C` | Panels, cards |
| `--bg-raised` | `#FFFFFF` | `#1B1F26` | Menus, popovers |
| `--border-subtle` | `#E4E7EC` | `#262C35` | Dividers |
| `--border-strong` | `#C9D0DA` | `#39414C` | Input borders |
| `--text-primary` | `#101828` | `#E8EBF0` | Body |
| `--text-secondary` | `#475467` | `#A3ACBA` | Labels, meta |
| `--text-tertiary` | `#667085` | `#7C8798` | Hints |
| `--accent` | `#1D4ED8` | `#4C8DFF` | Primary actions, focus |
| `--accent-subtle` | `#EAF0FF` | `#12233F` | Selected rows |
| `--success` | `#067647` | `#3DD68C` | Approved, supported |
| `--warning` | `#B54708` | `#F5A524` | Needs verification |
| `--danger` | `#B42318` | `#FF6B6B` | Blocked, contradicted |
| `--info` | `#175CD3` | `#6BA6FF` | Running, informational |
| `--restricted` | `#7A2E0E` | `#C4703E` | Highly restricted marking |

Contrast: body text ≥ 4.5:1, large text ≥ 3:1, focus ring ≥ 3:1 against adjacent colours
on both themes. Verified with an automated contrast test on the token pairs.

### 2.2 Typography

| Role | Size / line height | Weight |
|---|---|---|
| Display (empty state title) | 28 / 36 | 600 |
| Page title | 20 / 28 | 600 |
| Section title | 16 / 24 | 600 |
| Body | 14 / 22 | 400 |
| UI label | 13 / 18 | 500 |
| Meta | 12 / 16 | 400 |
| Mono (IDs, hashes, code) | 12.5 / 18 | 400 |

Font: one variable UI sans (Inter or system stack), one mono (JetBrains Mono or system
mono). No decorative fonts. No text in images.

### 2.3 Spacing and radius

4 px base scale: 4, 8, 12, 16, 24, 32, 48. Radius: 6 px controls, 10 px cards, 4 px chips.
Shadow: one soft elevation for popovers only. No glow, no glass, no gradient fills except a
single subtle header wash of `--accent-subtle` at ≤ 4% opacity in light theme (optional).

### 2.4 Iconography

One 16/20 px stroke icon set, 1.5 px stroke. Icons support text, never replace it in
primary navigation. No decorative illustrations except in empty states (line art, one
accent hue).

---

## 3. Layout

```text
┌──────────────────────────────────────────────────────────────────────────┐
│ Top bar: product, project switcher, search, theme toggle, account       │
├────────────┬────────────────────────────────────────────┬────────────────┤
│ Sidebar    │ Main workspace                             │ Context panel  │
│ (collapsible│                                            │ (collapsible)  │
│  240 / 64) │                                            │  320 px        │
│            │                                            │                │
│ New Task   │  Composer / Review / Library content       │  Plan, Skills, │
│ Projects   │                                            │  Agents,       │
│ Recent     │                                            │  Evidence,     │
│ Outputs    │                                            │  Verification, │
│ Skills     │                                            │  Security,     │
│ Templates  │                                            │  Review        │
│ Models     │                                            │                │
│ Settings   │                                            │                │
│ Help       │                                            │                │
└────────────┴────────────────────────────────────────────┴────────────────┘
```

- Sidebar collapses to icons at < 1280 px, to a drawer at < 900 px.
- Context panel becomes a bottom sheet at < 1024 px, or a tab set at < 768 px.
- Main column max width 960 px for reading, full width for tables and review diffs.
- Minimum supported viewport: 1280×720 comfortably; 1024×768 usable; mobile is
  read-and-approve only, not task authoring.

### 3.1 Navigation model

Sidebar items map 1:1 to PRODUCT_REQUIREMENTS capabilities:

| Item | Route | Phase available |
|---|---|---|
| New Task | `/tasks/new` | 03 |
| My Projects | `/projects` | 02 |
| Recent Tasks | `/tasks` | 02 |
| Output Library | `/library` | 09 |
| Skills Library | `/skills` | 07 |
| Templates | `/templates` | 09 |
| Model Management | `/models` | 06 |
| Settings | `/settings` | 02 |
| Help & Tutorials | `/help` | 02 |

Items not yet built are hidden, not shown disabled, in their phase. A disabled control
only appears when the feature exists but the current state blocks it.

---

## 4. Core screens

### 4.1 Task composer

Order is fixed so users learn it once:

1. **Sources** — three tabs: `URL`, `Text`, `Files`. Tabs are not exclusive; a unified
   source list below shows everything added, in order, with drag-to-reorder.
2. **Instruction** — a labelled composer with a hint: "Instructions guide the
   transformation. They are not treated as facts."
3. **Audience and style** — Audience (Public, Management, Technical, Internal,
   Restricted, Custom), Tone, Language, Detail level, Objective, Style.
4. **Deliverables** — searchable catalogue filtered by family; multi-select; each chip
   shows the required render capability.
5. **Skills** — suggested skills with a reason, plus a searchable library. Explicit
   `@` mentions appear as chips in the instruction composer.
6. **Plan** — a summary bar with **Review plan** and **Start**.

Progressive disclosure: steps 3–5 are collapsed to a summary line after first use, with
"Change" to expand. The plan summary always shows counts: `3 sources · 2 instructions ·
4 skills · 2 deliverables`.

### 4.2 Plan preview

A step list, each row: step name, agent, model capability, inputs (counts by
classification), expected duration, and a "What this step will see" link. A public-tagged
step visibly shows `0 restricted items`.

### 4.3 Context panel tabs

`Plan` · `Agents` · `Evidence` · `Verify` · `Security` · `Review`.

Each tab is a real view of backend state, not a mock. Empty states say what will appear
and when ("Evidence appears after the first source is parsed").

### 4.4 Review workspace

- Left: section outline with status badges per section.
- Centre: rendered content with inline claim chips (`1`, `2`, …) and change bars.
- Right: tabs for Evidence, Verification, Security, Comments, Versions.
- Toolbar: `Request regeneration` (section or full), `Add comment`, `Compare versions`,
  `Approve`, `Reject`.
- Approve is disabled with a reason until blocking checks pass.

### 4.5 Library

Table with columns: Name, Type, Audience, Classification, Status, Updated, Actions.
Filters persist per user. Row click opens a detail drawer with versions and exports.

---

## 5. Component inventory (Phase 02 baseline)

| Component | Notes |
|---|---|
| `AppShell` | Top bar, sidebar, context panel, skip link |
| `Sidebar`, `NavItem` | Collapsible, keyboard navigable |
| `ThemeToggle` | Light, dark, system; persists locally |
| `SourceCard` | Type, order, bytes, extraction status, classification chip |
| `DropZone` | File picker with drag, progress, per-file errors |
| `Selector` | Single-select with description per option |
| `SkillChip` | Name, activation mode (`AUTO`/`MANUAL`/`EXPLICIT`), remove |
| `PlanStep` | Step row with state and blocker reason |
| `AgentStatusRow` | State, model, duration, tokens, retry |
| `EvidenceCard` | Snippet with location, classification, confidence |
| `ClaimChip` | Inline anchor to a claim; shows status on hover/focus |
| `VerificationBadge` | Counts and colours from tokens |
| `StatusPill` | Text-first lifecycle state |
| `DiffView` | Side-by-side and inline, keyboard navigable |
| `CommentThread` | Anchored comments with resolve |
| `VersionList` | Immutable list with approver and time |
| `EmptyState` | Title, one sentence, one primary action |
| `ErrorPanel` | Code, message, recovery action |
| `Toast` | Non-blocking confirmations; never for errors that need action |
| `ProgressBar` | Determinate when known; labelled `Indeterminate` otherwise |

---

## 6. Content and microcopy rules

| Situation | Rule | Example |
|---|---|---|
| Button | Verb + object | "Start task", "Approve version 3" |
| Status | Noun phrase, consistent casing | `Awaiting human review` |
| Error | What happened, then what to do | "This URL points to a private network address. Remove it or use a public URL." |
| Security block | Name the check, not the secret | "Export blocked: a possible API key was found in section 2." |
| AI uncertainty | State the uncertainty plainly | "2 claims could not be traced to a source." |
| Never | Never say "verified" for model output | Use "checked against evidence" |

No exclamation marks. No emoji in the product UI. No "AI magic" language.

---

## 7. Accessibility contract

| Requirement | Target |
|---|---|
| Standard | WCAG 2.2 AA for all core flows |
| Keyboard | Every action reachable; visible focus; no traps |
| Screen reader | Landmarks, labelled regions, live region for progress |
| Motion | Respect `prefers-reduced-motion`; no essential meaning in motion |
| Forms | Labels, descriptions, error linked with `aria-describedby` |
| Colour | Never the only signal; status always has text |
| Target size | ≥ 24×24 px, ≥ 44×44 px for primary touch actions |
| Zoom | Usable at 200% zoom at 1280×720 |

Test method: automated axe checks in CI on key routes plus a manual keyboard pass per
phase gate. Neither is "certification".

---

## 8. Themes

Theme is a user preference: `light | dark | system`, persisted in local settings (small
key-value store, not file storage). `system` follows `prefers-color-scheme` and updates
live. No theme-specific layout differences. Print styles use light tokens.

---

## 9. Honest-state rules (product integrity)

1. A generated deliverable is labelled `AI-generated, not yet reviewed` until a human
   approves it.
2. Model performance numbers are labelled with machine, date and context size.
3. A "supported" input format appears only after its parser test passes.
4. Any control without a backend shows as unavailable, with the phase in the tooltip.
5. Progress that cannot be estimated shows an indeterminate bar with the current step.

---

## 10. Open UX questions

| ID | Question |
|---|---|
| Q-015 | Dark theme default for a security audience, or follow system? |
| Q-016 | Should the composer become a three-pane wizard on small screens? |
| Q-017 | Do we need a table density toggle in the library? |
| Q-018 | Is an inline diff good enough for DOCX/PPTX review, or is a rendered preview required? |

---

## 11. Assistant surface (added by the chatbot workstream)

### 11.1 Placement

The assistant is a **docked right panel** (400 px default, resizable 360–560, collapsible
to a 48 px rail) plus a **full-page workspace** at `/assistant`. No floating bubble: it
covers content and reads as a support widget.

The panel never covers the review workspace's approve control. At < 1024 px it becomes a
full-height sheet with a visible close control.

### 11.2 Component additions

| Component | Notes |
|---|---|
| `AssistantPanel` | Resizable, keyboard toggled, separate React subtree |
| `AssistantComposer` | Files, URLs, `@skill` mention, send on Enter |
| `ContextChip` | Project and page scope; never shows a restricted title |
| `PlanCard` | Sources, audience, deliverables, models, stages, estimate |
| `ActionProposal` | Action name, effect class, arguments, Confirm and Cancel |
| `ProgressCard` | Stage list with text states; no invented percentage |
| `CitationChip` | Opens the passage popover |
| `FeatureStateBadge` | `Available`, `Planned for Phase 11`, `Turned off` |
| `TutorialStep` | One instruction, one target, Skip and Next |
| `MemoryView` | "What the assistant remembers", editable and deletable |

### 11.3 Additional microcopy rules

| Situation | Rule | Example |
|---|---|---|
| Planned feature | Name the phase | "Planned for Phase 11. It does not work yet." |
| No answer in docs | Say it plainly | "I do not have that in the product documentation." |
| No model | Offer the fallback | "Text generation is unavailable. I can show help pages." |
| Denied action | Name the permission | "This needs the security role." |
| Estimate | State the basis or refuse | "No estimate yet on this machine." |

### 11.4 Additional accessibility rules

- Streaming text goes into a non-live node; a separate `role="status"` region announces
  completion once.
- The message list uses `role="log"` with `aria-live="polite"`.
- `Alt+A` toggles the panel; `Esc` closes it; focus returns to the trigger.
- A new message never steals focus from the composer.
- Reduced motion removes typing animation.

### 11.5 Additional honest-state rules

6. The assistant never shows a progress percentage that the backend did not send.
7. A partial answer is labelled as partial.
8. A tutorial never marks an output approved.
9. An assistant answer never carries a verification badge.

Full specification: [CHATBOT_UX_AND_INTERACTION_SPECIFICATION.md](CHATBOT_UX_AND_INTERACTION_SPECIFICATION.md).
