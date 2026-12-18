# DYNAMISM — Information Architecture

| Field | Value |
|---|---|
| Date | 2026-12-17 |
| Primary navigation | Nine workspaces |
| Route coverage | 48 required routes plus preserved legacy routes |

## 1. Nine primary workspaces

| # | Workspace | Purpose | Primary route |
|---|---|---|---|
| 01 | Home | Workspace overview, readiness, quick actions, onboarding | `/dashboard` |
| 02 | Create | Start any semantic transformation or file conversion | `/transformations/new` |
| 03 | Workspace | Run, inspect and finish active transformations and tasks | `/tasks` |
| 04 | Projects | Organise long-term work, documents and project knowledge | `/projects` |
| 05 | Library | Find source documents, deliverables, templates and outputs | `/documents` |
| 06 | Intelligence | Assistant, knowledge retrieval and evidence | `/assistant` |
| 07 | AI Studio | Agents, skills and orchestrated workflows | `/agents` |
| 08 | AI Infrastructure | Local models, runtime and Model Router | `/models` |
| 09 | Control Center | Review, approvals, evaluations, security, audit, analytics, settings | `/review` |

## 2. Sidebar behaviour

- Shows the nine workspace names, numbers and icons.
- The active workspace expands to show its main child links. Other workspaces stay compact.
- Each workspace header also opens its primary route.
- The header shows the workspace context label, for example `01 — HOME`, and a short subtitle.
- "New transformation" is the single persistent primary action at the top of the sidebar.

## 3. Global header

- Workspace label and description.
- Global search (pages, projects and tasks) with `Ctrl K`.
- Ask DYNAMISM button and `Ctrl/Cmd + J` shortcut.
- System readiness indicator from `/health` (ready, needs attention, offline).
- Notifications link with the real count of versions awaiting review.
- Profile and workspace menu (About, settings, local privacy statement).

## 4. Context preservation

| Context | Mechanism |
|---|---|
| Create draft | `localStorage` key `dynamism.create.draft.v1` (project, sources, selected deliverables, formats, options) |
| Assistant conversation | `localStorage` key `dynamism.ask.conversationId` shared by side panel and `/assistant` |
| Side panel state | React context in `AskDynamismProvider`; remains open across navigation |
| Project context | URL parameters and project selectors; deep links work |
| Detail views | Full routes for records; browser back/forward and refresh work |
| Active transformation | Workspace polls the API and updates from real events |

## 5. Route groups and legacy redirects

- Required routes follow the nine-workspace map in `DYNAMISM_ROUTE_AND_PAGE_MATRIX.md`.
- `/` redirects to `/dashboard`.
- `/library` redirects to `/documents`; `/conversions` redirects to `/transformations/new?mode=convert`;
  `/workflows` redirects to `/orchestrator`.
- Existing pages `/help`, `/sources/[id]`, `/tasks/new` and `/review/[versionId]` remain
  available. `/review/[versionId]` is the review workspace used for `/review/:id`.
- `/settings/system` is the System Configuration page.

## 6. Search and discoverability

- Header search searches the static route catalogue, loaded projects and tasks.
- Result groups: pages, projects, tasks. Selecting a result navigates directly.
- Library pages provide their own local search and filters over API data.
- Related records link across workspaces, for example Home → review queue, workspace → result
  and review, project → knowledge, deliverable → templates.

## 7. Permission and error states

- Every data page renders loading, empty and error states.
- API errors show a readable message and a retry action where available.
- Missing backend capability is shown with a `GapNotice` rather than placeholder data.
- The backend remains authoritative for permissions and review gates.
