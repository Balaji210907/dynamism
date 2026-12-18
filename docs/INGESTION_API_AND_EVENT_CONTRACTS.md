# Ingestion API and Event Contracts

Base path: `/api/v1`. Errors use the existing problem+json envelope with a stable
`code`, readable `detail` and `request_id`.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| POST | `/uploads` | Stream, hash, signature-check and store one file |
| GET | `/uploads/limits` | Current upload limits and allowed extensions |
| GET | `/ingestion/formats` | Registry with support state and limitations |
| POST | `/urls/check` | Syntax and public-address check, no fetch |
| GET | `/tasks/{id}/sources` | Sources, latest job, extraction summary |
| GET | `/tasks/{id}/ingestion` | Counts, characters, formats, readiness |
| GET | `/sources/{id}` | Full source provenance |
| GET | `/sources/{id}/content` | Text, structural data and segments |
| POST | `/sources/{id}/retry` | Requeue failed, cancelled or warned source |
| POST | `/sources/{id}/cancel` | Cancel active work |
| DELETE | `/sources/{id}` | Delete source, content, artifacts and unused blobs |

Task start is still `POST /tasks/{id}/start`; it now queues one job per source.

## Events

All events use the existing durable log and SSE stream. Types:

`source.registered`, `source.validating`, `source.security_checking`, `source.queued`,
`source.extracting`, `source.normalizing`, `source.completed`,
`source.completed_with_warnings`, `source.failed`, `source.cancelled`,
`ingestion.completed`, `task.partial`.

Payloads include `task_id` in the envelope and `source_id`, `status` and, when known,
`progress`, `name`, `format`, `chars`, `warnings`, `code` or `detail`. No full document
text is placed in an event.

## Idempotency

- SSE replay uses event sequence IDs.
- `sync_sources` creates one source per task input.
- Re-extraction deletes prior content before writing the replacement.
- Task finalisation early-returns when the terminal state did not change.
- Duplicate file bytes share a blob but keep two source identities.

## Status and retry semantics

`POST /sources/{id}/retry` accepts `FAILED`, `CANCELLED` and `COMPLETED_WITH_WARNINGS`
and sets the task back to `QUEUED`. `DELETE` cancels jobs first, then removes content and
unreferenced blobs. A missing blob is a terminal `STORAGE_UNAVAILABLE` failure.
