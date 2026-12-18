# DYNAMISM — Product UX Blueprint

| Field | Value |
|---|---|
| Date | 2026-12-17 |
| Status | Implemented in `apps/web`; see Final Acceptance Report for gate status |
| Scope | Frontend and UX reconstruction over the existing FastAPI/SQLite/Model Router backend |

## 1. Product promise

DYNAMISM is one local-first workspace for turning source material into traceable, reviewable
deliverables. AI inference stays on this machine through the existing Model Router. Source
documents, evidence, generated outputs and approvals stay connected from Create to Export.

The interface does not expose the internal architecture. It uses task language: sources,
goal, output, evidence, validation, review, export. Technical terms stay inside AI Studio,
AI Infrastructure and Control Center.

## 2. Experience principles

1. **One product, nine workspaces.** Every work area belongs to one of nine primary
   destinations. The sidebar never shows all 48 routes at once.
2. **Complete tasks, not isolated pages.** Create, Workspace, Review and Export are connected.
   Context (project, draft, transformation, conversation) survives route changes.
3. **Obvious next action.** Each screen has one primary action and supporting secondary actions.
4. **Progressive disclosure.** Advanced settings and technical details open on request.
5. **Honest states.** Missing backend capability shows a gap notice. No fake progress, scores,
   counts, model states or approvals.
6. **White and light blue identity.** Calm surfaces, strong typography, restrained accents.
7. **Local companion everywhere.** Ask DYNAMISM is available on every authenticated page.

## 3. The core transformation journey

`CREATE → CONFIGURE → UNDERSTAND → EXECUTE → INSPECT → IMPROVE → REVIEW → APPROVE → EXPORT`

| Stage | Where | User outcome |
|---|---|---|
| Create | `/transformations/new` step 1 | Add files, URLs, pasted text, project and goal |
| Configure | step 2 | Pick recommended deliverables, formats, audience, tone, language, detail and advanced options |
| Understand | step 3 | Review sources, outputs, processing stages and real execution readiness |
| Execute | `/transformations/:id/workspace` | Watch real events in the execution timeline |
| Inspect | workspace tabs | Check Overview, Sources, Output, Evidence and Validation |
| Improve | workspace Output / review editor | Edit or regenerate where the backend supports it |
| Review | workspace Review tab and `/review/:id` | Inspect content, evidence, verification and security findings |
| Approve | review workspace | Approve, reject or request regeneration. Backend policy can block approval |
| Export | review workspace Export tab | Download validated artifacts and keep version history |

## 4. Navigation budget

- One entry into Create.
- One transition into the active transformation workspace.
- Inspection, editing and review start inside that workspace.
- Deep review opens the existing review workspace (`/review/:id`) only when a separate
  evidence and decision view is needed.
- Ask DYNAMISM opens a side panel without leaving the current page. On desktop widths of
  1280 px and above the main content shifts so the panel does not cover controls.

## 5. Semantic transformation vs file conversion

- **Semantic transformation** (`/transformations/new`): PDF to Technical Report, PDF to
  Executive Brief, research to slides, multi-document comparison. Uses ingestion, CES,
  Model Router, generation and validation.
- **File conversion** (`/transformations/new?mode=convert`): DOCX to PDF, XLSX to CSV,
  Markdown to DOCX. Deterministic; bypasses the model.

The Create page has a visible link to file conversion, and Home has a dedicated quick action.

## 6. Component architecture

- Shell: `components/app-shell.tsx`, `components/workspace-nav.tsx`, `components/search-box.tsx`.
- Assistant: `components/assistant/ask-dynamism.tsx`, `components/intelligence/assistant-page.tsx`.
- Workspaces: `components/home`, `components/create`, `components/workspace`,
  `components/projects`, `components/library`, `components/intelligence`, `components/studio`,
  `components/infrastructure`, `components/control`.
- Reused existing functional console components are wrapped in the new light-blue pages
  instead of being rewritten: AgentConsole, SkillsLibrary, WorkflowConsole, ModelAdmin,
  ReviewQueue, ReviewWorkspace, ArtifactLibrary, DeliverableConsole, Converter,
  SourcesPanel, EvidencePanel, UnderstandingPanel.
- Data access stays behind `lib/api.ts`; types are in `lib/types.ts`; display helpers are in
  `lib/format.ts`.

## 7. Out of scope and known limits

- Backend services, database schema, model registry, ingestion and rendering were not rewritten.
- No external AI inference or cloud analytics were added.
- No new npm or Python packages were added for this reconstruction.
- Evaluations and retrieval evaluation have no dedicated backend endpoint; pages show live
  stage metrics or a clear gap notice.
