# Phase 03 Foundation Audit

## Purpose

This audit verifies the Phase 02 foundation before the universal ingestion engine was built.
It records what existed, what was missing and what had to change.

## Existing capabilities verified

- FastAPI application with versioned routers, problem+json errors and request IDs.
- SQLAlchemy models, Alembic migrations and SQLite in WAL mode.
- Content-addressed blob store with staging, hashing and path containment.
- SQLite job queue with leases, retries, cancellation and heartbeats.
- Durable append-only event log with Server-Sent Events replay.
- Local policy enforcer, audit hash chain and loopback-only binding.
- Project, task, input and plan models.
- Next.js 14 dashboard with the approved white-and-blue identity.
- 59 Python tests at the start of Phase 03.

## Missing capabilities found

- No source identity separate from `TaskInput`.
- No per-source status, error, hash or storage reference in the task model.
- Upload validation accepted a narrow format list and returned a generic rejection code.
- No extraction layer, archive inspection, URL fetcher or provenance records.
- `start_task` only queued one `task.prepare` job; one failure failed the whole task.
- No partial-success task status.
- No browser upload progress, URL checks, source list or extraction view.

## Integration points reused

- `Job` became the ingestion job by adding `source_id`; no second queue was built.
- `TaskInput` remains the composer record; one `IngestionSource` links to it.
- The existing event log carries `source.*` and `ingestion.completed` events.
- The existing blob store holds originals and derived artifacts.
- The existing policy enforcer and audit chain protect source endpoints.

## Architectural constraints

- Windows 11, CPU-only processing was assumed for ingestion.
- SQLite remains the single writer; long parsing must stay outside the API request.
- The local install has no converter for legacy `.doc`, `.xls` or `.ppt`.
- Network access is allowed only for explicit URL sources, never for local files.

## Corrections made

1. Added `IngestionSource`, `ExtractedContent`, `ExtractedSegment` and migration `5f1c9a2b7d10`.
2. Added centralized limits and stable ingestion error codes.
3. Added a format registry with signature detection and honest `full`, `metadata` and `unsupported` states.
4. Added per-source `source.ingest` jobs and task finalisation to `PLANNED`, `PARTIAL`, `FAILED` or `CANCELLED`.
5. Added SSRF-safe fetching, bounded ZIP expansion and source deletion.
6. Added upload progress, mixed-input composer, source list and source detail page.

## Conclusion

The Phase 02 foundation was reusable. Phase 03 adds ingestion without a second storage,
queue, event or policy system. No Phase 02 feature was removed.
