# DYNAMISM — Frontend Architecture

| Field | Value |
|---|---|
| Document | FRONTEND_ARCHITECTURE.md |
| Phase | 11 |
| Stack | Next.js 15 App Router, React 19, TypeScript, Tailwind CSS 3, Vitest 2 |
| Status | Implemented and checked by typecheck, Vitest and production build; browser review not run |

## 1. Application structure

```text
apps/web/
├── app/
│   ├── layout.tsx                 # global shell, providers, theme bootstrap
│   ├── page.tsx + components/dashboard/
│   ├── projects/ tasks/ tasks/new/ tasks/[id]/
│   ├── deliverables/ library/ review/ review/[versionId]/
│   ├── skills/ templates/ models/ agents/ workflows/
│   ├── assistant/ settings/ help/ sources/[id]/
│   └── globals.css                # design tokens and shared classes
├── components/
│   ├── app-shell.tsx              # sidebar navigation, top bar, search, status, notifications
│   ├── review/review-queue.tsx
│   ├── review/review-workspace.tsx
│   ├── deliverables/artifact-library.tsx
│   ├── deliverables/deliverable-console.tsx
│   ├── composer.tsx, task-progress.tsx, assistant-workspace.tsx
│   └── ... module components
├── lib/
│   ├── api.ts                     # typed fetch client, CSRF/session, ApiError
│   ├── types.ts, review-types.ts, deliverable-types.ts, workflow-types.ts, agent-types.ts, ces-types.ts
│   └── format.ts                  # status labels/tones, date/byte formatting
└── tests/                         # api, components, workflows, review
```

## 2. Conventions

- Pages under `app/` are thin wrappers. Interactive logic lives in `"use client"`
  components.
- Every backend call goes through `lib/api.ts`. There is no backend business logic
  duplicated in components: eligibility, permissions, lifecycle transitions, gating and
  validation are returned by the API and rendered as-is.
- Dynamic routes read params with `useParams<{...}>()` in a client page.
- Mutations use the API client's CSRF/session handling; errors surface `ApiError.code` and
  a readable message without stack traces, file paths, secrets or raw payloads.
- After a mutation, the component uses the response or re-fetches the affected resource.
  No optimistic fake state is shown.
- All server state is real; demo/mock labels are shown when the backend marks a runtime or
  artifact as mock.

## 3. Phase 11 review integration

- `ReviewWorkspace` loads `GET /reviews/{version_id}` and renders six panels: content,
  evidence/verification, security, comments, versions/compare, export.
- The action rail shows backend permissions and eligibility reasons and calls
  approve/reject/regenerate/edit/comment/export endpoints.
- Edit uses a JSON editor for stored structured content, sends the parsed object with a
  change summary, and navigates to the new version id returned by the backend.
- Export uses `POST /exports` with version id(s) and selected rendered formats; download
  links point to backend export routes. The UI states that browsers choose the download
  location.
- `ReviewQueue` loads the project-scoped queue and real event activity. The shell
  notification bell shows the real awaiting-review count and runtime component issues.

## 4. Output Library and Deliverable Console

- `ArtifactLibrary` loads `/artifacts`, `/projects` and (when permitted) `/reviews/queue`.
  It supports search, project/format/security/review-status filters, sorting, grouping by
  project or format, text preview, and links to the linked review workspace through
  `content_version_id`.
- Direct artifact links are labelled preview copies; approved export happens only through
  Review & Approve.
- `DeliverableConsole` links each output with a content version to `/review/{id}`.

## 5. Shared state and error handling

- Loading, empty, error and permission-denied states exist for the queue, workspace,
  library, dashboard stats and all pre-existing modules. `EmptyState`, `StatusBadge`,
  `PlanPreview` and the toast provider are shared.
- Status labels and tones for review states (`AWAITING_HUMAN_REVIEW`, `EDITED`,
  `REGENERATION_REQUESTED`, `APPROVED`, `REJECTED`, `EXPORT_READY`, `DOWNLOADED`,
  `APPROVAL_REVOKED`, `SECURITY_QUARANTINED`, `PASS`, `NEEDS_REVIEW`, `INCOMPLETE`) live in
  `lib/format.ts`.

## 6. Theme, responsive layout and accessibility

- Light/dark themes use token classes and CSS variables; `ThemeProvider` persists choice.
- Layout uses responsive grids (`xl:grid-cols-[minmax(0,1fr)_340px]`), wrapping forms,
  horizontally scrollable tables/diffs, and `min-w-0` on content columns to avoid clipping.
- Tabs use `role="tablist"`, `role="tab"`, `aria-selected`, `aria-controls` and
  `role="tabpanel"`. Inputs have labels; action errors use `role="alert"`; controls are
  native buttons/selects/links with visible focus styles from the design system.
- No new UI framework or dependency was added.

## 7. Performance

- Pages remain statically prerenderable except dynamic detail routes; the review route is
  11.4 kB / 124 kB first load JS in the production build.
- Content preview is read-only client rendering of the stored object; there is no polling
  loop on the review workspace. The shell notification poll is every 30 s and only
  fetches health and review queue count. Dashboard, library and queue use single batched
  loads; queue search is debounced 200 ms.

## 8. Testing

`tests/review.test.tsx`, `tests/components.test.tsx`, `tests/api.test.ts` and
`tests/workflows.test.ts` run with Vitest + Testing Library. A browser E2E suite does not
exist (ADR-041); this is a documented gap.
