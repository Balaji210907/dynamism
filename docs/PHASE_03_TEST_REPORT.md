# Phase 03 Test Report

## Result

`PYTHONPATH=apps/api .venv/Scripts/python.exe -m pytest -q`
=> **96 passed** in 83.05 s. Phase 02 had 59 tests; Phase 03 adds 37.

## Coverage added

### Unit

- Format detection from bytes for PDF, DOCX, XLSX, PPTX, PNG, WAV, MP4, TXT, MD, CSV,
  JSON, YAML, XML, HTML and ZIP.
- Rejection of a PDF disguised as `.txt` and of legacy `.doc`.
- PDF pages, page count and warnings; DOCX headings and tables; XLSX sheet, row, cell and
  formula metadata; PPTX slide numbers and notes; CSV row locations; JSON validation.
- Image metadata and thumbnail artifact; WAV duration; MP4 duration and resolution.
- ZIP expansion, traversal rejection, uncompressed-size rejection.
- Filename sanitisation, content-extension mismatch, unsupported extension, dedupe,
  traversal-safe blob paths and size limits.

### Integration

- Mixed task with two files, an instruction and source text: 4/4 complete, `PLANNED`.
- DOCX and XLSX content and source locations through the API.
- Encrypted PDF fails alone; task is `PARTIAL`; retry remains isolated.
- Missing blob -> `STORAGE_UNAVAILABLE`, terminal failure; restore and retry -> success.
- Duplicate file bytes -> two sources, duplicate flag, no discard.
- ZIP child ingestion and skipped unsupported entry.
- ZIP traversal -> `ARCHIVE_SECURITY_REJECTION`, no child, task `PARTIAL`.
- Source deletion removes children, content and unreferenced blobs.
- Registry and limits endpoints match implemented behavior.
- URL article, redirect and PDF retrieval with local server; title, author, canonical,
  redirect chain, HTTP status and content checks.
- URL XSS text, cookie banner, footer and script removed from extracted content.
- Default install rejects localhost and metadata URLs.
- Oversized declared URL response rejected.
- DNS answer to a private address and redirect to a private address blocked.

### Regression

- Existing projects, tasks, jobs, events, SSE replay, metrics, assistant mock, audit
  chain, token gate, CSRF origin check, storage and health tests pass.
- 8 older tests were updated for the new source-job model and stable error codes.

## Frontend checks

- `npm run typecheck` passes.
- `npm run build` passes; `/sources/[id]` is generated as a dynamic route.
- The dashboard was opened at 1648 × 928. The composer renders the new mixed-input
  fields, role toggle and upload limits. No horizontal overflow was measured
  (`scrollWidth == clientWidth`).
- The task page renders the ingestion sources panel and shows the empty state for an
  older task with no sources.

## Not covered by automated UI tests

- A browser-driven drag-and-drop upload and progress run.
- A full task creation from the dashboard with a live upload.
- Dark mode and every viewport size for the new panels.
- URL check UI against a public host.

These remain manual checks. The backend behavior under them is covered by tests.
