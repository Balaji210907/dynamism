# DYNAMISM — Nine Workspace Design

| Field | Value |
|---|---|
| Date | 2026-12-17 |
| Design language | Premium White + Light Blue |
| Implementation | `apps/web/components/*` and `apps/web/app/*` |

Each workspace has its own composition while sharing shell, tokens and components.

## 01 — Home

- **Routes:** `/dashboard`, `/login`, `/about`.
- **Composition:** light-blue outlined hero with subtle grid, four real KPI links, recent
  transformations list, system readiness card, pending reviews, recent projects, recent outputs
  and quick actions.
- **Primary action:** Create a transformation.
- **States:** loading skeleton, error with retry, empty lists point to Create.
- **Files:** `components/home/home-dashboard.tsx`, `app/dashboard/page.tsx`.

## 02 — Create

- **Route:** `/transformations/new` (also `?mode=convert` for file conversion).
- **Composition:** compact stepper, two-column working area (source material vs goal and
  readiness), selected deliverables rail, review plan with stages and readiness checks.
- **Features:** project select/create, file upload via existing artifact upload, URL checks,
  pasted text, recommendations, searchable deliverable catalogue, format selection, audience,
  tone, language, detail, advanced style/instructions/exclusions, draft persistence.
- **Primary action:** Start transformation.
- **Files:** `components/create/create-workflow.tsx`.

## 03 — Workspace

- **Routes:** `/transformations/:id/workspace`, `/transformations/:id/result`, `/tasks`,
  `/tasks/:id`.
- **Composition:** transformation header with status and actions, stage-aware tabs, execution
  timeline, planned outputs, next step, configuration, warnings, source list, artifact preview
  and validation.
- **Behaviour:** polls the transformation and artifact endpoints; edits use existing version
  endpoints where available; review links to `/review/:versionId`.
- **Files:** `components/workspace/transformation-workspace.tsx`, `tasks-overview.tsx`,
  `task-detail.tsx`.

## 04 — Projects

- **Routes:** `/projects`, `/projects/:id`, `/projects/:id/knowledge`.
- **Composition:** inline project creation, project cards with real task/transformation counts,
  project detail with context and linked work, project knowledge with sources, indexing and
  retrieval status.
- **Files:** `components/projects/project-pages.tsx`.

## 05 — Library

- **Routes:** documents, deliverables, templates and outputs with detail pages.
- **Composition:** search and filters above responsive card grids; detail pages show metadata,
  preview or source context, and actions.
- **Backend:** documents list from task sources; deliverables catalogue; templates from
  deliverable metadata; outputs and artifacts from existing artifact endpoints.
- **Gaps shown:** no template editing endpoint; artifact preview depends on supported formats.
- **Files:** `components/library/library-pages.tsx`.

## 06 — Intelligence

- **Routes:** `/assistant`, `/knowledge`, `/knowledge/sources`, `/knowledge/playground`,
  `/knowledge/evaluation`, `/evidence`, `/evidence/:id`.
- **Composition:** conversation sidebar plus full chat workspace; knowledge dashboard with index
  status, navigation tiles, project tasks and evidence snapshot; RAG playground with query,
  results and citations; evidence center and detail with claims, links and source context.
- **Gaps shown:** retrieval evaluation endpoint absent; evaluation page uses live stage metrics
  and a gap notice.
- **Files:** `components/intelligence/*`, `components/assistant/*`.

## 07 — AI Studio

- **Routes:** `/agents`, `/agents/:id`, `/skills`, `/skills/:id`, `/orchestrator`,
  `/orchestrator/:id`.
- **Composition:** technical management layout with catalogues, run consoles and detail views.
  Reuses existing AgentConsole, SkillsLibrary and WorkflowConsole inside the new shell.
- **Files:** `components/studio/studio-pages.tsx`.

## 08 — AI Infrastructure

- **Routes:** `/models`, `/models/:id`, `/models/runtime`, `/models/router`.
- **Composition:** operations view with Model Router status banner, resource counters, model
  cards with capability tags and licence/resource data, runtime monitor and router configuration.
- **Reuse:** ModelAdmin controls for enable/load/unload where supported.
- **Files:** `components/infrastructure/infra-pages.tsx`.

## 09 — Control Center

- **Routes:** review, approvals, evaluations, security center, access, policies, audit, analytics,
  settings, system settings.
- **Composition:** administrative layouts with filters, tables and detail panels. Review reuses
  ReviewQueue and ReviewWorkspace. Security, audit and analytics show live findings, gates,
  decisions, events and metrics.
- **Gaps shown:** evaluations endpoints, principal listing and member accounts.
- **Files:** `components/control/control-pages.tsx`.
