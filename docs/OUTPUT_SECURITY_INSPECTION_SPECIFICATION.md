# DYNAMISM — Output Security Inspection Specification (Phase 10)

---

## 1. Purpose

Every generated file is inspected before it can proceed to review or download. Inspection
covers the whole supported file, not just its visible body text.

## 2. Formats

| Format | Content read | Extra checks | Status |
|---|---|---|---|
| md, txt, csv, json, yaml, xml | Full text | Detection | COMPLETE |
| html, svg | Full text | Detection, unsafe link schemes | COMPLETE |
| pdf | Page text (up to 500 pages) | Metadata, encrypted file refusal, no text layer | COMPLETE or INCOMPLETE |
| docx | Paragraphs, tables, headers, footers | Core metadata, comments, embedded objects | COMPLETE or INCOMPLETE |
| pptx | Slide text, notes | Core metadata, hidden slides (`show="0"`), embedded objects/media | COMPLETE or INCOMPLETE |
| xlsx | All sheets, formulas, comments | Hidden and very hidden sheets, workbook metadata | COMPLETE or INCOMPLETE |
| png, jpg, jpeg | Metadata and size | No OCR text read | INCOMPLETE |
| other | None | None | UNSUPPORTED |

## 3. Checks

1. Sensitive information (PII, credentials, internal infrastructure).
2. Classification and audience-policy violations.
3. Unauthorised source references (through CES verification).
4. Hidden or embedded content (slides, sheets, objects, comments).
5. Unsafe links (`javascript:`, `data:text/html`, `vbscript:`).
6. Output integrity (SHA-256 against the stored artifact hash).
7. Filename keywords.
8. Unsupported or uninspectable content.

## 4. Result

`InspectionResult` holds status, extracted text, findings, checks, metadata keys, embedded
entry names and notes. The stored gate row keeps a summary. Source text is not copied to
the audit payload.

## 5. Release policy

- BLOCK findings (credential, unsafe link) → gate BLOCKED.
- Hidden/embedded content → review flag.
- INCOMPLETE → gate INCOMPLETE; download allowed unless
  `DYNAMISM_SECURITY_BLOCK_ON_INCOMPLETE=true`.
- UNSUPPORTED → gate BLOCKED.

Inspection never claims a format is safe when the inspector could not read it.

## 6. Tests

`tests/unit/test_security_engines.py` covers hidden slides, hidden sheets, HTML links,
unsupported formats and image metadata. The transformation integration tests prove the
result reaches the stored artifact and the download route.
