# DYNAMISM — User Journey Specification

| Field | Value |
|---|---|
| Date | 2026-12-17 |
| Scope | Designed journeys and live test evidence |
| Rule | Passed means executed against the running local stack and observed |

## Journey A — New user

Path: `/login` → `/dashboard` → `/about` → `/projects` (create project) → `/transformations/new`.

Design:
- Login explains the local single-user access model and links to Dashboard and About.
- Dashboard shows real counts, recent transformations, pending reviews, readiness and quick actions.
- Projects creates a project inline and selects it as context.
- Create starts with the newest project selected or lets the user create one inline.

Live status: **PARTIAL** — Dashboard, About, Projects creation path and Create project selector were
verified live. Login form submission and project creation submit were not exercised end to end.

## Journey B — PDF to Technical Report / Executive Brief

Path: `/transformations/new` → sources → goal and output → review plan → start →
`/transformations/:id/workspace` → output → review → approve → export.

Design:
- Three steps with persisted draft. Back/forward between steps keeps all values.
- Step 2 recommends deliverables from goal text and lets the user pick one or more (maximum four).
- Step 3 shows sources, outputs, formats, style and live readiness (API, model gateway, worker).
- Start creates a task, starts source preparation, waits for ingestion, creates the transformation
  and routes to the workspace.
- Workspace polls real transformation data. Tabs: Overview, Sources, Output, Evidence, Validation,
  Review and export. Header actions adapt to status.
- "Open editor and review" opens the existing review workspace with content, evidence,
  security, comments, versions, export and human decision.

Live status: **PARTIAL** — Executed with pasted source text and the Executive brief deliverable.
Task and transformation were created, generation completed in about 25 seconds, 1 output and
1 artifact were produced, and the review workspace opened. The backend reported
`NO_EVIDENCE_AVAILABLE`, `NO_PERMITTED_EVIDENCE`, `NO_VALIDATED_CITATIONS`, `EXECUTION_PARTIAL`,
`AGENT_PARTIAL` and `SECURITY_GATE_FAIL`, and blocked approval because classification INTERNAL
is above the PUBLIC audience ceiling. File upload, edit regeneration and approved export were
not completed live.

## Journey C — PDF to Presentation

Path: Create → upload → presentation deliverable → configure → generate slides/PPTX →
validate layout → correct → review → export.

Design:
- Presentation deliverables are selectable in step 2 and show their formats.
- Workspace Output tab previews generated artifacts; validation warnings and findings stay
  visible. No fake visual validation is shown.

Live status: **NOT EXECUTED** — The route and selection path are implemented; a presentation
generation run was not performed.

## Journey D — Social Media Transformation

Path: Create → source → publication format → audience/platform/tone → generate → inspect claims
→ edit → approve → export.

Design:
- Goal text recommends social/publication deliverables.
- Audience, tone, language, detail, style, instructions and exclusions are available with
  advanced options collapsed by default.

Live status: **NOT EXECUTED** — Implemented through the shared Create and Workspace flow; a
live social transformation was not run.

## Journey E — Project Knowledge

Path: `/projects/:id` → add documents → `/projects/:id/knowledge` → index → test retrieval →
ask assistant → inspect citations.

Design:
- Project detail lists tasks, transformations and documents and links to project knowledge.
- Project knowledge uses existing ingestion/source endpoints, RAG status, index and search.
- Retrieval playground calls the real RAG search endpoint and shows citations or keyword fallback.
- Assistant answers with the current page context; project questions route to grounded retrieval
  where the backend supports it.

Live status: **PARTIAL** — Knowledge overview, RAG status and existing indexed data were verified
live; a fresh document upload → index → retrieval → citation run was not executed.

## Journey F — Local AI Management

Path: `/models` → model detail → compatibility → install/enable → test → `/models/router` →
`/models/runtime`.

Design:
- Model hub shows Model Router health, resources, registered models, states, licences and controls.
- Runtime monitor and Model Router show live gateway, queue and routing data.
- Unsupported install or download actions are not faked; available backend controls are shown.

Live status: **PARTIAL** — Live model registry showed 3 usable models, both runtimes ok and real
resource data. No new model was installed or downloaded.

## Journey G — AI Assistant Navigation

Path: open any page → Ask DYNAMISM → ask how to use a feature → read answer → use navigation
action → return to work.

Design:
- Side panel keeps the current page and context line.
- Local navigation rules add action cards with real routes for common questions, combined with
  the local model answer.
- The same conversation is available in the side panel and `/assistant`.

Live status: **PARTIAL** — On `/dashboard`, asked "Where can I manage my local models?". A real
local model answer streamed back and the panel rendered the "Open AI Infrastructure" action card
for `/models`. The card's Open link was not clicked in the final checked build.

## Journey H — Contextual AI Assistance

Path: start transformation → open side panel → ask about processing → receive task-aware answer →
continue work.

Design:
- Workspace header and sidebar launcher open the same panel.
- Context line includes the active route; on wide screens the layout shifts instead of hiding
  controls behind the panel.

Live status: **PARTIAL** — The panel opened on the workspace and the current page context was
passed; a dedicated workspace processing question was not asked live.

## Journey I — Review and Approval

Path: open output → inspect evidence → inspect quality findings → edit if needed → revalidate →
approve → export.

Design:
- Review queue lists real versions awaiting review with filters and recent activity.
- Review workspace exposes content, evidence and verification, security, comments, versions,
  export and human decision with approval note or rejection reason.
- Approval and rejection call backend endpoints; policy blocks are shown as written by the backend.

Live status: **PARTIAL** — Review queue and review workspace were opened with real data.
Approval was blocked by the backend security gate for the test transformation, so approved
export was not observed.
