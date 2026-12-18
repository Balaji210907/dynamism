# Extraction Pipeline Specification

## Entry point

`services/ingestion/extract.py` dispatches one validated file. The ingestion service
owns storage, source state and persistence. Parsers never write database rows and never
apply their own size policy.

## Steps

1. Detect the format from bytes; enforce extension consistency and support state.
2. Check the extraction deadline and segment budget.
3. Read the file without trusting its extension.
4. Run the parser for the detected format.
5. Apply output caps in one place (`apply_caps`).
6. Return text, segments, structural metadata, warnings, media artifacts and metadata.
7. Persist one `ExtractedContent` and ordered `ExtractedSegment` rows.
8. Set the source to `COMPLETED` or `COMPLETED_WITH_WARNINGS`.

## Format behavior

- PDF: one segment per page with `page_number`; page count, metadata, scanned-page
  detection. Warnings always state that layout beyond text order is not preserved.
- DOCX: heading stack, paragraphs, lists, tables with section paths; headers and
  footers as separate segments; core properties.
- XLSX: sheet name, header row, row number and `A2:C2` cell range per segment; formulas
  are kept in cell metadata and never evaluated.
- PPTX: slide number, title, text blocks, tables, notes; shape ordering where available.
- CSV/TSV: header, typed values, sheet label and row number.
- JSON/XML/YAML: syntax validation, bounded hierarchy, normalized text. XML uses
  `defusedxml`; DTDs and external entities are refused.
- HTML: main-content heuristic, script/style removal, headings, lists, tables, links
  and metadata.
- Media: a manifest plus metadata. Images also get a bounded PNG thumbnail.

## Traceability

Segments are the bridge to Phase 04 and Phase 05. The pipeline records only locations
the parser can establish. It does not invent page, slide or cell positions.

## Error behavior

- Unsupported or mismatched input: `UNSUPPORTED_FILE_TYPE`, `INVALID_FILE_SIGNATURE`.
- Bad archive: `FILE_PARSE_FAILED` or `ARCHIVE_SECURITY_REJECTION`.
- Encrypted PDF: `PASSWORD_PROTECTED`.
- Deadline: `EXTRACTION_TIMEOUT`.
- Unknown bug: the source fails, the job fails, and sibling sources continue.

## Limits

All limits come from `Settings`: max characters, segments, sheet rows and columns,
extraction timeout, archive entries, archive expansion, archive depth. Truncation adds a
warning and a visible marker; it never happens silently.
