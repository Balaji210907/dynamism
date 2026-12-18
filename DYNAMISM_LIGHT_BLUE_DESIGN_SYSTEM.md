# DYNAMISM — Light Blue Design System

| Field | Value |
|---|---|
| Date | 2026-12-17 |
| Theme | Premium White + Light Blue |
| Sources of truth | `apps/web/app/globals.css`, `apps/web/tailwind.config.ts`, `apps/web/app/layout.tsx` |

## 1. Palette tokens

| Purpose | Hex | CSS variable |
|---|---|---|
| Main canvas | `#FFFFFF` | `--canvas` |
| Secondary background | `#FAFCFF` | `--canvas-soft` |
| Soft canvas | `#F5F9FF` | `--surface-soft` |
| Ice blue | `#EDF6FF` | `--ice` |
| Pale blue | `#E6F2FF` | `--pale` |
| Light blue surface | `#D9ECFF` | `--surface-blue` |
| Soft blue | `#C9E3FF` | `--soft-blue` |
| Primary brand | `#A9D2F7` | `--brand` |
| Interaction | `#92C3F2` | `--interaction` |
| Hover interaction | `#7EB5EC` | `--interaction-hover` |
| Light azure | `#B8DEFF` | `--azure` |
| Border | `#E1EAF4` | `--border` |
| Main text | `#29394D` | `--text` |
| Secondary text | `#6B7D91` | `--text-secondary` |
| Muted text | `#91A0B1` | `--text-tertiary` |
| Success | `#2C9972` | `--success` |
| Warning | `#C18A3D` | `--warning` |
| Error | `#D35C67` | `--error` |

Additional derived tokens: `--surface` (`#FFFFFF`), `--accent` (`#3F7FBF` for readable links and
icons) and button ink `#1C3A58` on light-blue primary buttons.

## 2. Colour rules

- White dominates page and card surfaces; pale and ice blue create grouping.
- Primary buttons use `#92C3F2` with dark ink `#1C3A58`, not white text.
- Status uses tinted background + darker readable text, never pale text on pale blue.
- Old CSS variable names map to the light palette so reused components inherit the new look.
- The sidebar is white. There is no dark navy surface.
- Gradients are limited to the subtle hero grid and faint panel sheen.

## 3. Typography

- System sans stack with Inter preferred; headings use semibold weight and tight tracking.
- Page title 24–28 px; hero headline larger only on Home; section titles 15–16 px;
  body 13–14 px; metadata 11–12 px.
- Technical values and IDs use monospace only for identifiers.

## 4. Shape, spacing and depth

- Cards: white surface, 1 px `#E1EAF4` border, 14–18 px radius, subtle shadow.
- Controls: 10–12 px radius, 36–40 px height for primary inputs and buttons.
- Layout: 4 px base spacing; page padding 16–24 px; section gaps 16–24 px.
- Shadows: soft blue-tinted, low opacity; popovers use a stronger but still soft shadow.

## 5. Shared classes

- `.card`, `.card-soft`, `.surface-ice`, `.btn-primary`, `.btn-secondary`, `.btn-ghost`,
  `.field`, `.label`, `.badge`, `.status-dot`, `.skeleton`, `.fade-up`, `.hero-grid`.
- Status tone helper `statusTone` and label helper `humanStatus` in `lib/format.ts`.

## 6. Interaction states

- Hover: light-blue background or one-step darker blue for primary actions.
- Focus: visible 2 px focus ring in interaction blue on inputs, buttons and links.
- Disabled: reduced opacity with no hover change.
- Motion: 160–200 ms transitions; `prefers-reduced-motion` reduces all animation and transitions.
- Side assistant open on screens 1280 px and wider shifts main content by 430 px instead of
  covering page controls.

## 7. Accessibility

- Body text contrast is at least 4.5:1 on white and soft blue surfaces.
- Icons that carry meaning have text labels or `aria-label`.
- Dialogs/panels use semantic landmarks or labels; status regions use `role="status"`.
- Keyboard: global search shortcut, assistant shortcut (`Ctrl/Cmd + J`), focus-visible states,
  native controls for forms.
- Full keyboard-only and screen-reader audits were not performed.

## 8. Responsiveness

- Sidebar collapses to an off-canvas navigation drawer below 1024 px; header keeps the menu
  button, search, assistant and profile.
- Cards move from 3 columns to 2 to 1 as width decreases.
- Assistant panel is full screen on small viewports and a 400 px side card on larger screens.
- Tables use scroll containers or card alternatives in new pages.
