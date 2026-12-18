# DYNAMISM — Frontend Design System (Implementation Notes)

| Field | Value |
|---|---|
| Document | FRONTEND_DESIGN_SYSTEM.md |
| Phase | 11 |
| Status | Implemented tokens/classes; primary specification: [UX_DESIGN_SYSTEM.md](UX_DESIGN_SYSTEM.md) |

`UX_DESIGN_SYSTEM.md` is the normative design specification. This document records the
implemented conventions in `apps/web` and the Phase 11 review additions without
duplicating the full specification.

## 1. Tokens and themes

Semantic tokens are defined in `app/globals.css` for light and dark themes:
`--bg-canvas`, `--bg-surface`, `--bg-raised`, `--border-subtle`, `--text-primary`,
`--text-secondary`, `--text-tertiary`, `--accent`, `--accent-subtle`, `--success`,
`--warning`, `--danger`, `--info`, `--restricted`. Theme switch sets `data-theme` on the
document element and persists in local storage.

Tailwind aliases map tokens to utility classes such as `bg-surface`, `text-primary`,
`text-secondary`, `text-tertiary`, `border-subtle`, `rounded-card`, `rounded-control`,
`rounded-chip`, `shadow-popover`.

## 2. Shared classes and components

- Layout: `.card`, `.panel-title`, `.page-title`, `.page-subtitle`, `.eyebrow`.
- Forms: `.field`, `.label`, `.btn-primary`, `.btn-secondary`, `.btn-ghost`.
- Status: `StatusBadge`, `.chip`; `statusTone` and `humanStatus` map backend states to
  colour and words. Review lifecycle states and security states have explicit mappings.
- Feedback: `EmptyState`, `ToastProvider`/`useToast` (`info`, `success`, `danger`),
  inline `role="alert"` errors, loading text states.
- Shell: `AppShell` with dark navy sidebar, top bar, search, theme toggle, status and
  notification bell. Navigation includes Review & Approve (`/review`).

## 3. Review workspace patterns

- Six semantic tabs with ARIA roles; panels are cards with `min-w-0` to allow wrapping.
- Status is always written in words plus colour for review states, not colour alone.
- Blocked/approval-denied states list exact backend reasons in a bordered danger panel.
- Evidence above clearance renders as withheld with a reason; masked findings only.
- Tables and diffs scroll horizontally on narrow screens; long hashes truncate with full
  value in `title` where useful.
- Export is visibly unavailable before approval and explains the missing condition.
- Destructive/irreversible actions need input: rejection requires a reason; edit requires
  valid JSON and produces a new version rather than mutating the old one.

## 4. Accessibility and responsiveness

- Native controls for buttons, inputs, selects and links; labels are associated with
  inputs; tabs expose selection state.
- Focus styles come from shared CSS; icons that carry meaning are paired with text or
  `aria-label`.
- Responsive behaviour relies on wrapping flex rows, responsive grid breakpoints
  (`sm`, `md`, `xl`) and overflow containers rather than fixed widths where possible.
- **Verification status:** no automated axe/contrast suite and no browser visual pass ran
  in Phase 11. Desktop/tablet/mobile visual checks remain outstanding and are listed in
  `PHASE_11_COMPLETION_REPORT.md`.
