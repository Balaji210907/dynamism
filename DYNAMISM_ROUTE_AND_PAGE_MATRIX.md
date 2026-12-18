# DYNAMISM — Route and Page Matrix

| Field | Value |
|---|---|
| Date | 2026-12-17 |
| Required routes | 48 |
| Build result | `npm run build` passed; all required routes compiled |
| Live smoke | All routes returned HTTP 200 on the local stack after the rebuild; dynamic routes checked with real IDs |

Status meaning: **COMPLETE** = implemented with live data and visually inspected or smoke-tested;
**PARTIAL** = page works and is honest about a backend gap or was not fully exercised.

## 01 Home

| Route | Page | Status | Notes |
|---|---|---|---|
| `/dashboard` | Home dashboard | COMPLETE | Real counts, lists, readiness, quick actions; visually inspected |
| `/login` | Login | PARTIAL | Local access explanation and links; form flow not exercised live |
| `/about` | About | COMPLETE | Product architecture and local-first explanation |

## 02 Create

| Route | Page | Status | Notes |
|---|---|---|---|
| `/transformations/new` | New transformation | COMPLETE | Full live run with pasted text; conversion mode at `?mode=convert` |

## 03 Workspace

| Route | Page | Status | Notes |
|---|---|---|---|
| `/transformations/:id/workspace` | Transformation workspace | COMPLETE | Live run inspected: timeline, warnings, tabs, review link |
| `/transformations/:id/result` | Result editor | PARTIAL | Uses existing result/editor backend; not edited live |
| `/tasks` | Tasks and transformations | COMPLETE | Real task list and filters |
| `/tasks/:id` | Task detail | PARTIAL | Real data load via API; not exercised interactively |

## 04 Projects

| Route | Page | Status | Notes |
|---|---|---|---|
| `/projects` | Projects | COMPLETE | Visually inspected; real counts |
| `/projects/:id` | Project detail | COMPLETE | Tabs, linked tasks/transformations/knowledge |
| `/projects/:id/knowledge` | Project knowledge | PARTIAL | Uses real sources/RAG endpoints; upload-index loop not run live |

## 05 Library

| Route | Page | Status | Notes |
|---|---|---|---|
| `/documents` | Document library | COMPLETE | Visually inspected; real source documents |
| `/documents/:id` | Document preview | COMPLETE | Real source detail and context |
| `/deliverables` | Deliverable catalogue | COMPLETE | Search/filter over 160 selectable definitions |
| `/deliverables/:id` | Deliverable details | COMPLETE | Metadata, formats, families, templates link |
| `/templates` | Template library | COMPLETE | Derived from real deliverable metadata |
| `/templates/:id` | Template detail | PARTIAL | Read-only; no backend template edit endpoint |
| `/outputs` | Output library | COMPLETE | Real artifacts and approval/validation status |
| `/outputs/:id` | Output detail | PARTIAL | Metadata, preview and download where supported |

## 06 Intelligence

| Route | Page | Status | Notes |
|---|---|---|---|
| `/assistant` | Ask DYNAMISM full workspace | COMPLETE | Visually inspected; shared conversation with side panel |
| `/knowledge` | Knowledge overview | COMPLETE | Visually inspected; RAG status and project tasks |
| `/knowledge/sources` | Sources and indexing | COMPLETE | Real source readiness and index actions |
| `/knowledge/playground` | Retrieval playground | PARTIAL | Calls real RAG search; live query not executed in QA |
| `/knowledge/evaluation` | Retrieval evaluation | PARTIAL | No evaluation endpoint; live stage metrics and gap notice |
| `/evidence` | Evidence center | COMPLETE | Real CES evidence list or honest empty state |
| `/evidence/:id` | Evidence detail | PARTIAL | Real claims and source context via API |

## 07 AI Studio

| Route | Page | Status | Notes |
|---|---|---|---|
| `/agents` | Agent directory | COMPLETE | Existing AgentConsole inside new shell |
| `/agents/:id` | Agent detail | PARTIAL | Real detail; console actions not re-run |
| `/skills` | Skills library | COMPLETE | Existing SkillsLibrary |
| `/skills/:id` | Skill detail | PARTIAL | Real detail via API |
| `/orchestrator` | Orchestrator | COMPLETE | Existing WorkflowConsole |
| `/orchestrator/:id` | Workflow detail | PARTIAL | Real detail via API |

## 08 AI Infrastructure

| Route | Page | Status | Notes |
|---|---|---|---|
| `/models` | Model hub | COMPLETE | Visually inspected; live 3 models, runtimes ok |
| `/models/:id` | Model detail | COMPLETE | Live model record and controls |
| `/models/runtime` | Runtime monitor | COMPLETE | Live gateway and resource data |
| `/models/router` | Model Router | COMPLETE | Live routing and resource data |

## 09 Control Center

| Route | Page | Status | Notes |
|---|---|---|---|
| `/review` | Review queue | COMPLETE | Visually inspected; real queue and activity |
| `/review/:id` | Review workspace | COMPLETE | Existing ReviewWorkspace at `/review/[versionId]`; live inspected |
| `/approvals` | Approval history | COMPLETE | Real approved/rejected versions |
| `/evaluations` | Evaluations | PARTIAL | No evaluations endpoint; live stage metrics + gap notice |
| `/evaluations/:id` | Evaluation detail | PARTIAL | No evaluation endpoint; honest gap state |
| `/security` | Security center | COMPLETE | Real findings, gates and decisions |
| `/security/access` | Access management | PARTIAL | Read-only environment configuration; no principal list endpoint |
| `/security/policies` | Privacy policies | COMPLETE | Real policy/gate data |
| `/audit` | Audit logs | COMPLETE | Real audit events |
| `/analytics` | Analytics | COMPLETE | Live metrics summary |
| `/settings` | General settings | PARTIAL | Shows real workspace/environment preferences; not all writable |
| `/settings/system` | System configuration | COMPLETE | Live health and environment data |

## Legacy and compatibility routes

| Route | Behaviour |
|---|---|
| `/` | Redirects to `/dashboard` |
| `/library` | Redirects to `/documents` |
| `/conversions` | Redirects to `/transformations/new?mode=convert` |
| `/workflows` | Redirects to `/orchestrator` |
| `/help` | Existing page retained |
| `/sources/[id]` | Existing source detail retained |
| `/tasks/new` | Existing task creation page retained |

## Build route list

`npm run build` compiled all required routes. `/transformations/new` is static; record routes
such as `/transformations/[id]/workspace`, `/documents/[id]`, `/projects/[id]`,
`/review/[versionId]` and other `[id]` routes are dynamic server-rendered routes.
