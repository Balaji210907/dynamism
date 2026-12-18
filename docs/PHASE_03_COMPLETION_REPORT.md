# Phase 03 Completion Report

## Status

Phase 03 universal file, URL and text ingestion is implemented and working. It is not
claimed to be complete for formats or features listed as unsupported or deferred.

## Implemented

- One canonical source per input with stable ID, original hash, safe filename, format,
  size, storage reference, statuses and provenance.
- File picker, drag-and-drop, multi-file upload, progress, size/type display, duplicate
  warning, remove, retry and cancel in the dashboard composer.
- Multiple URLs with public-address checks, status, retry and remove.
- Manual text with explicit `instruction` / `source` role; mixed inputs in one task.
- 15 fully parsed formats and 14 metadata-only formats, with signature detection and
  honest unsupported states.
- Page, slide, sheet, row, cell and section locations in extracted segments.
- Per-source background jobs, partial success, retry, cancel, archive children,
  duplicate detection and controlled deletion.
- SSRF-safe URL fetch with manual redirects, IP validation, size, time and content-type
  limits, plus provenance (submitted/final/canonical URL, HTTP status, redirects).
- ZIP traversal, symlink, encryption, ratio, entry and expansion limits.
- Source list, per-source status, error detail, retry/cancel/delete, source detail page
  with provenance, extracted text, warnings and locations.
- Local-only processing. No external AI call is made.

## Architecture changes

- `TaskInput` remains the composer input; new `IngestionSource`, `ExtractedContent` and
  `ExtractedSegment` tables; `Job.source_id`; `TaskInput.text_role`.
- `start_task` now queues per-source jobs; task can become `PARTIAL`.
- New `source.*` and `ingestion.completed` events; SSE stream terminates on ingestion.
- Storage now validates through the format registry and supports derived artifacts.

## Dependencies and licences

pypdf 5.1.0 (BSD-3), python-docx 1.1.2 (MIT), openpyxl 3.1.5 (MIT), python-pptx 1.0.2
(MIT), beautifulsoup4 4.12.3 (MIT), lxml 5.3.0 (BSD-3), Pillow 11.1.0 (MIT-CMU),
tinytag 2.1.0 (MIT), striprtf 0.0.27 (BSD-3), defusedxml 0.7.1 (PSF), PyYAML (MIT).
All are local libraries; no runtime service or external API was added.

## Migration

`5f1c9a2b7d10_phase_03_ingestion.py` creates the three tables, adds `job.source_id` and
`task_input.text_role`, with indexes and foreign keys. It ran successfully on a fresh
test database and on the local development database.

## Security

SSRF protections on every hop; signature and extension checks; bounded archives;
parser timeouts; extracted content treated as data; prompt-injection strings flagged as
metadata, never executed; policy and audit checks on source endpoints; no absolute
storage paths in responses.

## Test results

96 Python tests pass (83.05 s). Typecheck and production build pass. See
`PHASE_03_TEST_REPORT.md`.

## Performance

Mixed six-file task (155 KB, 81,667 extracted chars): ~0.68–0.69 s ingestion after a
~36–49 ms queue wait on this machine. Upload 4.2 MB/s / 1.96 MB/s. Full data and limits
in `INGESTION_PERFORMANCE_REPORT.md`.

## Known issues

- Legacy `.doc`, `.xls`, `.ppt` are rejected; no converter is installed.
- Upload is one request per file; very large files are capped at 200 MB.
- HTML main-content extraction is heuristic and may keep or drop edge-case blocks.
- Prompt-injection detection is pattern-based metadata, not a guarantee.
- A browser-driven upload/retry run was not automated.
- In-process tests use a local URL test server; public network behavior is not tested.

## Deferred work (Phase 04+)

OCR, speech recognition, video frame analysis, visual interpretation, semantic document
understanding and full model routing. Ingestion prepares the traceable inputs for those
steps and makes no claim to perform them.

## Conclusion

The app starts, the API and worker run, and the ingestion endpoints are live. Phase 03
prepares traceable sources for Phase 04.
