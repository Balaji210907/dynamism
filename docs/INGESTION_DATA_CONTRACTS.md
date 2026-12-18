# Ingestion Data Contracts

Schema version: 1. Migration: `5f1c9a2b7d10_phase_03_ingestion.py`.

## IngestionSource

| Field | Meaning |
|---|---|
| `id` | Stable `src_...` identifier |
| `project_id`, `task_id` | Ownership and task link |
| `task_input_id` | Composer record; null for archive children |
| `parent_source_id` | Archive parent; null for top-level sources |
| `source_type` | `file`, `url` or `text` |
| `source_name` | Display label |
| `text_role` | `instruction` or `source` for manual text |
| `original_filename`, `normalized_filename` | User label and safe label |
| `submitted_url`, `resolved_url`, `canonical_url` | URL provenance |
| `media_type`, `detected_format` | Declared and detected types |
| `content_hash`, `file_size`, `storage_reference` | Original material |
| `submitted_at`, `retrieved_at` | Timestamps |
| `ingestion_status`, `extraction_status`, `security_status` | Independent states |
| `error_code`, `error_detail` | Honest failure |
| `http_status`, `redirect_chain_json` | Network result |
| `metadata_json` | Format, title, author, links, duplicate flag, warnings |
| `schema_version` | Contract version |
| `deleted_at`, `created_at`, `updated_at` | Lifecycle |

## ExtractedContent

One row per source: `content_type`, `text_content`, `structural_json`,
`extraction_method`, `extraction_version`, `content_hash`, `char_count`, `word_count`,
`warnings_json`, `created_at`. Re-extraction replaces the row and its segments.

## ExtractedSegment

Ordered blocks with `ordinal`, `location_type`, optional `page_number`,
`slide_number`, `sheet_name`, `row_number`, `cell_reference`, `section_path`,
`timestamp_start_ms`, `timestamp_end_ms`, `text` and `meta_json`.

## Job

Existing Phase 02 `job` table, extended with nullable `source_id`. Job types:
`source.ingest` and the legacy `task.prepare`.

## API shapes

`IngestionSource` JSON exposes identity, provenance, statuses, metadata, an extraction
summary and the latest job. Full text and segments come from the content endpoint. Raw
absolute storage paths are never exposed.

## Compatibility

- `TaskInput.kind` remains `prompt`, `url` or `file`.
- `TaskInput.text_role` defaults to `instruction`.
- Existing task and event payloads keep their fields; new fields are additive.
- Source events carry `source_id`; ingestion events carry counts.
