# DYNAMISM — Visual QA Report

| Field | Value |
|---|---|
| Date | 2026-12-17 |
| Environment | Production Next.js build served at `http://127.0.0.1:3000` |
| Browser | Local Chromium preview, 1440 × 900 desktop, mobile DOM check at 390 × 844 |
| Method | Open route, capture screenshot, inspect layout and hierarchy, check console/network, fix defects |

## 1. Pages inspected with screenshots

| Page | Result | Observations |
|---|---|---|
| `/dashboard` | PASS | White sidebar, light-blue hero with subtle grid, four KPI cards, real lists, readiness, quick actions. Clear hierarchy and spacing. |
| `/transformations/new` | PASS | Three-step stepper, two-column layout, readable form hierarchy, recommendations and selected deliverables work. |
| `/transformations/:id/workspace` | PASS | Status header, stage tabs, live timeline, planned outputs, next step and configuration all align. Warnings card readable. |
| `/review/:id` | PASS | Review workspace with version header, lifecycle, content preview, human decision, blocker and reviewer attention panels. |
| `/review` | PASS | Queue cards, filters and recent activity are readable. Activity timestamps were corrected for UTC parsing. |
| `/projects` | PASS | Creation bar and project cards with counts; empty areas are calm, not cluttered. |
| `/documents` | PASS | Search/filter bar and document cards with status chips; real data populated. |
| `/knowledge` | PASS | Index status counters, navigation tiles, project tasks and evidence snapshot are well grouped. |
| `/models` | PASS | Model Router summary, runtime chips, resource counters and model cards with capabilities and real notes. |
| `/assistant` | PASS | Conversation sidebar and full chat workspace; conversation from the side panel appears here. |
| Ask DYNAMISM side panel | PASS after fix | Initially covered the right-side controls. Fixed by shifting main content at ≥1280 px. Verified padding 430 px and screenshot. |

## 2. Mobile and responsive check

- Resized preview to 390 × 844. DOM exposed the "Open navigation" button and the mobile header
  controls. Horizontal overflow measured as `-15` (no content overflow; scrollbar allowance).
- The mobile screenshot capture returned the desktop frame in this session, so the mobile
  visual appearance was **not inspected visually**. Only the DOM/responsive class check passed.

## 3. Defects found and corrected

| Defect | Where | Fix | Verified |
|---|---|---|---|
| Audience HTTP 422 on Start transformation (`General` not in API enum) | Create | Enum defaults, label-to-enum aliases and draft normalisation | Live retry reached workspace |
| Raw `GENERATED_WITH_WARNINGS` status text | Dashboard and shared status badges | Added labels and tones for generation statuses and title-case fallback | Confirmed "Generated with warnings" in rebuilt page |
| Create bottom-right Continue button sat under the floating Ask launcher | Global layout | Increased desktop bottom padding of main (`lg:pb-28`) | Not separately re-screenshotted at 1440 after final build |
| Ask side panel covered page controls | Assistant panel | Added 430 px right shift on ≥1280 px and transition | Confirmed computed padding and screenshot |
| Internal `[Context: …]` line shown in user bubble | Assistant | Strip the context prefix from displayed user bubbles | Built and typechecked; not re-opened in browser after final build |
| UTC vs local time inconsistency | Review activity and lists | `formatDateTime` now treats suffix-less API times as UTC | Built; not re-screenshotted after final build |
| Floating launcher overlapped workbench footer on some pages | Shell | Larger bottom padding gives footer actions room above the launcher | Not verified on every page |

## 4. Console and network observations

- Initial page loads showed real API requests returning 200 for projects, transformations, tasks,
  reviews, health, models, assistant conversations and artifacts.
- One console 422 error was logged during the failed Create attempt before the audience fix;
  the retry succeeded and the error did not recur in inspected pages.
- Initial `/health` read "degraded" while the gateway was starting (read timeout). After the
  gateway settled, `/health` and `/models` returned ok with 3 usable models.
- No uncaught runtime exceptions or hydration errors were observed in the inspected pages.

## 5. Not visually inspected

- Detail pages for deliverables, templates, outputs, evidence, agents, skills, workflows,
  models, projects and documents were compiled and/or smoke-loaded but not all individually
  screenshotted.
- Mobile layouts visually; only DOM/overflow check was done.
- Tablet width (around 768–1024 px) and very wide screens above 1440 px.
- Dark mode is intentionally removed; the old theme maps to the light palette.

## 6. Visual verdict

Desktop visual quality of the inspected core pages meets the premium White + Light Blue
direction. Visual QA is **PARTIAL** because not every route and state was inspected and mobile
was not visually reviewed.
