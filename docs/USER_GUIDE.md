# DYNAMISM — User Guide

| Field | Value |
|---|---|
| Document | USER_GUIDE.md |
| Phase | 11 |
| Scope | Local web application at `http://127.0.0.1:3000` |

## 1. Start the application

Run `scripts\dev.ps1` (or `./scripts/dev.sh`) from the repository root. It starts the API
(`127.0.0.1:8000`), the worker and the web app (`127.0.0.1:3000`). The API applies
database migrations at startup. If the model gateway is needed for local generation,
start it as described in [DEVELOPMENT_SETUP.md](DEVELOPMENT_SETUP.md).

## 2. Create a project

Open **My Projects**, create a project and optionally open it. Tasks, sources and
outputs stay inside their project; every page respects project scope and clearance.

## 3. Submit sources and start a transformation

1. Open **New Task** (dashboard composer or workspace).
2. Choose or create a project.
3. Add inputs: upload files, paste text or use supported URL ingestion. Uploaded files
   show real parsing/ingestion status; nothing is reported ingested until the backend
   confirms it.
4. Open **Deliverables** to choose an operational deliverable, audience, tone, language,
   detail level, style and requested formats from the loaded registry. Unsupported formats
   are not offered.
5. Start the transformation. The task runs through the Phase 08 orchestrator and Phase 09
   deliverable engine. Monitor real task status and timeline in **Recent Tasks** and
   **Deliverables**. Failures show safe error details; no progress is fabricated.

## 4. Review a generated version

1. Open **Review & Approve** (`/review`). New versions appear as *Awaiting human review*.
2. Open a version to see:
   - **Content**: structured preview of the generated deliverable.
   - **Evidence & verification**: cited evidence, source/location links, CES claims,
     contradictions and stored verification results. Withheld items explain why.
   - **Security**: classification, audience, gate outcome, mandatory blockers, per-file
     checks and masked findings. A failed, incomplete, pending or stale check blocks
     release.
   - **Comments**: add general/section comments and resolve them.
   - **Versions & compare**: history and diff between versions.
   - **Export**: available after approval only.
3. **Edit**: if your role allows editing the latest version, open the JSON editor, make
   the change, give a change summary and save. This creates a new version, renders new
   files and re-runs security checks. Review and approval are required again.
4. **Regenerate**: request full or section regeneration with guidance. The backend creates
   a real transformation request from the same sources/configuration; monitor it under
   Deliverables. Section scope is request-level and other sections are not guaranteed
   byte-identical.
5. **Comment / reject**: comments describe what needs attention. Rejection requires a
   reason.
6. **Approve**: enabled only when the backend permits it for the exact latest version.
   Approval is bound to the version and its content hash.

## 5. Export approved files

1. In the review workspace **Export** tab (or through `POST /api/v1/exports`), select one
   or more formats rendered for the approved version.
2. Create the export package. Download individual files or the ZIP (which contains
   `MANIFEST.json` and `README.txt`).
3. The browser saves downloads to its download folder. DYNAMISM cannot write to an
   arbitrary disk location.
4. If the content hash, approval, security decision or evidence classification changes,
   export is refused with a reason. A revoked approval needs a new review and approval.

## 6. Output Library

Open **Output Library** to search, filter (project, format, security state, review state),
sort and group generated files. **Review** links open the linked version workspace.
**Preview copy** downloads are review copies, not approved exports; blocked files do not
offer a download.

## 7. Other modules

- **Recent Tasks / task detail**: real status, timeline, errors, outputs.
- **Skills Library**: installed skills with description, version, permissions and status;
  enable/disable follows backend permission checks.
- **Templates**: registered templates and supported inputs.
- **Model Management**: local Model Router registry, availability and runtime state.
- **Chat Workspace**: local assistant; shows provider; cannot approve or export.
- **Settings**: runtime health and preferences; light/dark theme toggle is in the shell.
- **Help & Tutorials**: this workflow in brief and common questions.

## 8. Honest limits

- Audio/video/subtitle/archive/STIX/SQL/notebook/script output formats are not available.
- Version restoration is not implemented.
- Phase 11 headless Edge verification reviewed the dashboard, review queue and review workspace; a real browser click-download was not automated. Light theme was not separately screenshotted. See `PHASE_11_KNOWN_LIMITATIONS.md`.
- Higher-classification content (`CREDENTIALS_SECRETS`) requires a sufficiently cleared
  principal; the default local principal is `RESTRICTED`.
