# Input Ingestion Architecture

## Flow

```
composer / API
  -> input registration (TaskInput)
  -> canonical source row (IngestionSource)
  -> per-source job (source.ingest)
  -> validation + security inspection
  -> storage (original bytes already content-addressed)
  -> extraction / URL fetch
  -> normalization + source locations
  -> ExtractedContent + ExtractedSegment
  -> source terminal state
  -> task finalisation (PLANNED / PARTIAL / FAILED / CANCELLED)
```

## Source identity

Every composer input gets one `IngestionSource` with a stable `src_...` identifier.
Files, URLs and manual text share this table. Original bytes remain in the blob store.
A source keeps its submitted and resolved values, hashes, format, statuses and errors.

## Independence

`start_task` queues one job per source. A source failure sets only that source to
`FAILED`. Other sources continue. The task is finalised only when every source is
terminal. `PARTIAL` means at least one source succeeded and at least one failed or was
cancelled. Successful sources are never deleted by a sibling failure.

## Mixed inputs

A task can contain files, URLs and text together. Manual text has an explicit role:
`instruction` or `source`. The role is stored on both `TaskInput` and
`IngestionSource`, so user instructions are never silently merged with source material.

## Archives

A ZIP source is inspected first. Unsafe entries reject the archive. Supported entries
are expanded to temporary files, stored as blobs, registered as child sources with
`parent_source_id`, and queued as independent jobs. Depth, entry count, total
uncompressed size, compression ratio, symlinks and traversal are bounded.

## Status model

Source: `PENDING -> VALIDATING -> SECURITY_CHECKING -> QUEUED -> EXTRACTING ->
NORMALIZING -> COMPLETED | COMPLETED_WITH_WARNINGS | FAILED | CANCELLED`.

Task: `DRAFT -> QUEUED -> PLANNED | PARTIAL | FAILED | CANCELLED`. `PLANNED` means
ingestion finished and the task is ready for Phase 04.

## Provenance

Extraction produces text plus segments. A segment can carry a page, slide, sheet, row,
cell reference, section path or timestamp range. The original file hash, storage
reference, retrieval time, HTTP status and redirect chain stay on the source.

## Security boundary

Files are untrusted bytes. URLs are untrusted network targets. Extracted text is data,
never an instruction. The pipeline does not execute macros, scripts, formulas or
embedded links.
