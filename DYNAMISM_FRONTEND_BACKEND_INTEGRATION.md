# DYNAMISM — Frontend / Backend Integration

| Field | Value |
|---|---|
| Date | 2026-12-17 |
| Frontend | Next.js 15, React 19, Tailwind CSS 3 in `apps/web` |
| Backend | FastAPI + SQLAlchemy + SQLite in `apps/api`, worker, local gateway, Ollama |
| Service layer | `apps/web/lib/api.ts` |
| Types | `apps/web/lib/types.ts` |

## 1. Integration approach

The existing backend was preserved. The new frontend calls the existing REST API under
`NEXT_PUBLIC_API_BASE_URL` (default `http://127.0.0.1:8000/api/v1`). No backend endpoint,
database table, migration or model was added or renamed for this frontend work.

Existing complex UI components were reused inside the new shell where they already match
backend contracts. New pages use `lib/api.ts` adapters and never call undocumented endpoints.

## 2. Backend services used

| Capability | Frontend use | Existing API surface |
|---|---|---|
| Health and readiness | Header, Home, Create plan, Settings | `/health`, `/health/ready` |
| Projects | Home, Projects, Create selector | `/projects`, `/projects/:id` |
| Tasks and sources | Create, Tasks, Project detail, Documents | `/tasks`, `/tasks/:id`, `/tasks/:id/start`, `/tasks/:id/sources` |
| Ingested documents | Library, Document detail | existing sources/documents endpoints |
| Deliverables | Create, Library, Templates | `/deliverables`, deliverable metadata |
| File conversion | Home quick action, Create conversion mode | `/conversions` |
| Transformations | Workspace, Home, Project detail | `/transformations`, `/transformations/:id`, `/artifacts`, `/approve`, `/cancel` |
| Artifacts and outputs | Workspace, Outputs, Output detail | `/artifacts`, `/artifacts/:id`, download endpoints |
| Review and versions | Review queue/workspace, Workspace review tab | `/reviews/queue`, `/reviews/versions/:id`, decisions, edits, exports |
| Assistant | Ask DYNAMISM panel and `/assistant` | `/assistant/conversations` and streaming message endpoints |
| Knowledge and RAG | Knowledge pages, Project knowledge | `/rag/status`, `/rag/projects/:id/index`, `/rag/search` |
| Evidence | Evidence center/detail, Workspace Evidence tab | `/evidence`, `/evidence/:id`, source context |
| Agents / skills / workflows | AI Studio pages | existing `/agents`, `/skills`, `/workflows` endpoints |
| Models and router | AI Infrastructure pages | `/models`, `/models/:id`, gateway/health data via API |
| Security | Security center, access, policies | `/security/meta`, findings, gates, decisions, events |
| Audit and analytics | Audit, Analytics | `/audit`, `/metrics/summary` |
| System settings | Settings, System configuration | `/health`, `/capabilities`, `/hardware` |

## 3. Frontend data patterns

- `api.ts` centralises fetch, JSON parsing, error mapping to `ApiError` and base URL resolution.
- Create uses a controlled draft with `localStorage` persistence, polls task sources up to 45 s,
  then creates a transformation with an idempotency key and routes to the workspace.
- Workspace polls transformation detail, artifacts, evidence and validation while active and
  exposes real stage events in the timeline.
- Review pages reuse the existing review workspace flows for content edits, decisions and export.
- Lists render loading, empty and error states; missing endpoints show `GapNotice`.

## 4. Issues found during live integration and fixed

| Issue | Cause | Fix |
|---|---|---|
| Create returned HTTP 422 "Audience must be one of: GENERAL_PUBLIC, …" | Default and fallback audience used display labels (`General`, `Executive`) and old drafts persisted them | Added `normalizeAudience`; default is `GENERAL_PUBLIC`; enum fallback list matches API; hydrated drafts are normalised |
| Raw `GENERATED_WITH_WARNINGS` labels | Missing status labels and fallback returned raw codes | Added generation status labels/tones and a readable title-case fallback |
| Times in some lists showed UTC while others showed local time | `formatDateTime` did not append `Z` to suffix-less API timestamps | Normalised suffix-less timestamps as UTC, matching `relativeTime` |
| Assistant panel covered right-side page controls | Fixed overlay on desktop | Main content shifts by 430 px at 1280 px and wider while panel is open |
| Assistant bubble showed internal context line | Context is prepended to message content for the API | Display strips the `[Context: …]` prefix from user bubbles |

## 5. Honest backend gaps exposed in the UI

- No evaluation list/detail or retrieval evaluation endpoints.
- No principal/member listing or member account management endpoints.
- No template editing endpoint; template detail is read-only.
- No general writable settings endpoint for all settings.
- Pasted prompt sources in the live test produced no permitted CES evidence, so generation
  completed with warnings and review approval was blocked by the security gate.
- Audio/video deliverables remain unavailable in the existing catalogue (not introduced here).

## 6. Live stack observed

- Gateway `http://127.0.0.1:8100/health`: `status: ok`, 3 registered models usable, Ollama and
  Transformers runtimes ok, RTX 5060 Laptop GPU visible.
- API `http://127.0.0.1:8000/api/v1/health`: `status: ok` (after gateway startup settled;
  initial call during gateway boot reported degraded with read timeout).
- Web `http://127.0.0.1:3000`: served the rebuilt production app.
