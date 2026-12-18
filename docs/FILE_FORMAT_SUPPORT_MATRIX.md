# File Format Support Matrix

The registry in `services/ingestion/registry.py` is the source of truth. A format is
`full` only when a parser exists and a test covers it. `metadata` means the file is
validated and a media manifest is produced, without semantic interpretation.
`unsupported` is rejected with a clear message.

## Documents

| Format | Parser | State | Extracted |
|---|---|---|---|
| PDF | pypdf | full | Page text, page count, metadata; scanned-page warning |
| DOCX | python-docx | full | Headings, paragraphs, lists, tables, links, headers/footers, metadata |
| TXT | stdlib | full | Paragraphs |
| Markdown | stdlib | full | Headings, paragraphs, lists |
| RTF | striprtf | full | Plain paragraphs; formatting and images dropped |
| HTML | bs4 + lxml | full | Main content, headings, lists, tables, links, metadata |
| EPUB | zipfile + bs4 | full | Chapters in reading order and book metadata |
| DOC | none | unsupported | No reliable converter on this machine |

## Spreadsheets and structured data

| Format | Parser | State | Extracted |
|---|---|---|---|
| XLSX | openpyxl | full | Sheets, headers, rows, cells, formulas, cached values |
| CSV / TSV | stdlib | full | Header, typed values, row locations |
| JSON | stdlib | full | Validated hierarchy and normalized text |
| XML | defusedxml | full | Safe element hierarchy; DTD and entities refused |
| YAML | PyYAML safe_load | full | Validated hierarchy |
| XLS | none | unsupported | Save as `.xlsx` |

## Presentations

| Format | Parser | State | Extracted |
|---|---|---|---|
| PPTX | python-pptx | full | Slide numbers, titles, text boxes, tables, notes, images count |
| PPT | none | unsupported | Save as `.pptx` |

## Images

PNG, JPEG/JPG, WEBP, TIFF and BMP are `full` for validation and metadata: dimensions,
mode, frames, EXIF count, GPS presence (not stored), thumbnail artifact. OCR and visual
interpretation are Phase 04 work and are not claimed here.

## Audio

WAV, MP3, M4A, FLAC and OGG are `metadata`: duration, tags, bitrate, sample rate,
channels. Speech recognition is not part of Phase 03.

## Video

MP4, MOV, MKV and WEBM are `metadata`: container identity, duration and resolution where
the container exposes it. Frame analysis and transcription are not part of Phase 03.

## Archives

ZIP is `full` as a container. Entries are expanded into child sources only if supported
and safe. Nested ZIP depth is limited by configuration.

## Limits

Central settings: 200 MB per file, 1 GB total task bytes, 30 files and 20 URLs per task,
200,000 text characters, 500 MB archive expansion, 200 archive entries, depth 2,
1,000,000 extracted characters, 10,000 segments, 2,000 sheet rows, 100 sheet columns.

## Not supported

- Legacy binary Office `.doc`, `.xls`, `.ppt`.
- Encrypted or password-protected containers (reported, not bypassed).
- DRM-protected EPUB.
- Executables and unknown binary formats.
