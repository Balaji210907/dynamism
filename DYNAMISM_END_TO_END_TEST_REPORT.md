# DYNAMISM — End-to-End Test Report

| Field | Value |
|---|---|
| Date | 2026-12-17 |
| Stack | Gateway 8100, API 8000, worker, web 3000, Ollama 11434 |
| Test data | Existing local database; one new transformation created for this test |
| Rule | Only observed results are marked PASS |

## 1. Automated checks

| Check | Command | Result |
|---|---|---|
| TypeScript | `npx tsc --noEmit` in `apps/web` | PASS (exit 0) |
| Production build | `npm run build` in `apps/web` | PASS (exit 0, all routes compiled) |
| Unit/component tests | `npm test` in `apps/web` | PASS (4 files, 20 tests) |
| Production web start | `next start --hostname 127.0.0.1 --port 3000` | PASS (HTTP 200) |

## 2. Live service checks

| Check | Observed |
|---|---|
| Gateway `/health` | `status: ok`, 3 registered models usable, Ollama and Transformers ok, RTX 5060 Laptop GPU 8 GB |
| API `/health` | `status: ok` with database, storage, worker and models ok after gateway settled |
| API `/models` | Real registry response with gateway ok and model list |
| Static web routes | 32 routes returned HTTP 200; legacy `/library`, `/conversions`, `/workflows` returned 307 redirects |
| Dynamic routes | Workspace, project, document and review routes were opened in the browser with real IDs |

## 3. Live transformation run

Steps executed in the browser against the production build:

1. Opened `/transformations/new`; existing project was selected from the API.
2. Pasted a 354-character Acme Robotics Q4 2026 source text.
3. Entered the goal: "Create an executive brief for the board summarising the results, risks
   and next steps."
4. Continued to step 2; searched deliverables; selected **Executive brief**; continued.
5. Step 3 showed real readiness (API ok, model gateway ready, worker ok, project and deliverable
   selected).
6. Clicked Start transformation.
7. First attempt failed with HTTP 422 because the audience value was `General`. Fixed the
   audience mapping and rebuilt.
8. Second attempt created task `tsk_…`, started it, polled sources, created transformation
   `trq_01MA1BVXS88NJ6W2CQQG0FPVD2` and routed to `/transformations/trq_01MA1BVXS88NJ6W2CQQG0FPVD2/workspace`.
9. Workspace showed real stages: Created, Source Resolution, Planning, Generating, Content
   Validation, Rendering, Artifact Validation, Generated With Warnings. Completion took about
   25 seconds and produced 1 output and 1 artifact.
10. Opened "Open editor and review", which routed to `/review/dvr_01MA1BWRVTVNPNS187QXXJDGYE`.
11. Review workspace showed generated structured content, warnings, a security block
    ("Classification INTERNAL is above the PUBLIC audience ceiling") and a disabled approval
    button with the reason visible.

Observed warnings from the backend: `NO_EVIDENCE_AVAILABLE`, `NO_PERMITTED_EVIDENCE`,
`NO_VALIDATED_CITATIONS`, `EXECUTION_PARTIAL`, `AGENT_PARTIAL`, `SECURITY_GATE_FAIL`.

Result: **PARTIAL** — creation, execution, workspace inspection and review handoff passed.
Approval and export did not pass because the backend blocked approval and reported no permitted
evidence for the pasted source; file-upload sourcing was not tested.

## 4. Assistant checks

1. Opened Ask DYNAMISM from the dashboard header.
2. Asked: "Where can I manage my local models?".
3. A real local model reply streamed back and described `/models` and the 3 local models.
4. The panel rendered the action card "Open AI Infrastructure" with an Open link to `/models`.
5. `/assistant` showed the same conversation and messages.
6. Opened the panel on the transformation workspace; context line updated to the workspace URL
   and main content shifted by 430 px at 1440 px width.

Result: **PASS for open, ask, answer, shared history, context and layout shift**. Clicking the
action card link and asking a task-specific processing question were not executed.

## 5. Journey summary

| Journey | Result | Evidence / gap |
|---|---|---|
| A New user | PARTIAL | Dashboard, About and project selection verified; login and project creation submit not run |
| B PDF/report to deliverable | PARTIAL | Pasted-text Executive brief run completed generation and review; approval blocked; file upload/edit/export not run |
| C Presentation | NOT EXECUTED | Flow shared with Create; presentation run not performed |
| D Social media | NOT EXECUTED | Flow shared with Create; social run not performed |
| E Project knowledge | PARTIAL | Knowledge and RAG status verified; upload → index → retrieve loop not run |
| F Local AI management | PARTIAL | Live registry, runtime and router verified; install/download/test not run |
| G Assistant navigation | PARTIAL | Real answer and action card verified; action click not re-run |
| H Contextual assistant | PARTIAL | Workspace context and layout verified; task-aware question not run |
| I Review and approval | PARTIAL | Queue and review workspace verified; approval/export blocked by backend gate |

## 6. Regression and resource notes

- Existing API, worker, database and model files were not modified.
- No new dependencies, packages or model weights were downloaded by the frontend work.
- One new task and one new transformation record were created in the local database during the
  live test; the gateway and API logs show no crashes.
- `npm run build` and all 20 existing tests passed after the final code edits.
