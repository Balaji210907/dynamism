# DYNAMISM — Input Ingestion Specification

| Field | Value |
|---|---|
| Document | INPUT_INGESTION_SPECIFICATION.md |
| Version | 1.0.0 (Phase 01) |
| Status | Specified |
| Implements | C01, C02, C03, C04 |
| Phase | 03 (URL/text/file), 04 (media) |

---

## 1. Scope

This document defines how information enters DYNAMISM through the three first-class
input methods, how it is validated, fetched, parsed, normalised and stored, and how
mixed-input tasks are assembled. It defines the security controls for untrusted input.

**It does not define** evidence extraction (EVIDENCE_AND_DATA_MODEL.md) or inference
(MODEL_ROUTER_SPECIFICATION.md), except at the call points where ingestion asks them
to work.

---

## 2. Pipeline

```mermaid
flowchart TB
    subgraph IN["Input surface"]
        U1["URL"]
        U2["Typed prompt / raw text"]
        U3["File upload"]
    end
    U1 --> V1["URL validator<br/>scheme, host, IP, length"]
    V1 -->|"allow"| F1["Safe fetcher<br/>DNS pin, redirect rules, caps"]
    V1 -->|"block"| ERR1["FAILED: SSRF_BLOCKED"]
    F1 --> CT["Content-type and magic-byte check"]
    CT -->|"unsupported"| ERR2["FAILED: UNSUPPORTED_CONTENT"]
    CT --> SNAP["Snapshot bytes<br/>SHA-256"]
    U3 --> V2["Upload validator<br/>size, count, extension + magic bytes"]
    V2 -->|"reject"| ERR3["FAILED: FILE_REJECTED"]
    V2 --> SNAP
    U2 --> NORM0["Normalise text<br/>Unicode NFC, newline, trim"]
    NORM0 --> SNAP2["Prompt source<br/>hash of canonical text"]
    SNAP --> STORE[("Blob store<br/>content-addressed")]
    SNAP2 --> STORE
    STORE --> SRC["Source + SourceVersion<br/>(provenance record)"]
    SRC --> Q["Parse job queue"]
    Q --> P["Format parser<br/>sandboxed worker"]
    P -->|"ok"| EXD["ExtractedDocument<br/>blocks + locations"]
    P -->|"fail"| ERR4["Source status PARSE_FAILED<br/>task continues"]
    EXD --> EV["Evidence builder"]
    ERR1 --> TASK["TaskInput status FAILED<br/>machine code + message"]
    ERR2 --> TASK
    ERR3 --> TASK
    ERR4 --> TASK
    EXD --> TASK2["TaskInput status READY"]
```

**Invariant:** ingestion never mutates the original bytes. Parsing reads a read-only blob.
Every downstream artefact references `(source_id, source_version_id)`.

---

## 3. Common data model (ingestion slice)

```text
TaskInput
  id:          tsk_in_01H...      ULID
  task_id:     tsk_...
  kind:        URL | PROMPT | FILE
  order_index: integer            user-visible order
  status:      PENDING | FETCHING | PARSING | READY | FAILED | BLOCKED
  error_code:  nullable enum
  error_detail: nullable string   no source content
  created_at:  timestamptz UTC
  source_id:   nullable src_...   set when a Source is created

Source
  id:                 src_...
  project_id:         prj_...
  origin_kind:        URL | PROMPT | UPLOAD
  canonical_uri:      nullable (URL or file:// reference, never a secret)
  display_name:       user-facing label
  declared_mime:      nullable
  detected_mime:      nullable
  first_seen_at:      timestamptz
  classification:     PUBLIC | INTERNAL | CONFIDENTIAL | HIGHLY_RESTRICTED | ...
  classification_source: USER | POLICY | MODEL_SUGGESTED
  created_by:         user id

SourceVersion
  id:              srcv_...
  source_id:       src_...
  content_hash:    sha256 hex (of raw bytes; for prompts, of NFC-normalised UTF-8)
  byte_size:       integer
  blob_key:        content-addressed path
  retrieved_at:    timestamptz UTC
  fetch_meta:      JSON (http status, content-type, redirect chain, final URL)
  extractor_id:    nullable, e.g. "pdf/pymupdf"
  extractor_version: nullable
  parse_status:    PENDING | PARSED | FAILED | UNSUPPORTED
```

A `Source` may have many `SourceVersion`s (a URL that changed). A `Task` always links to a
specific version through `TaskInput.source_version_id`, so a later refetch cannot silently
change an old task's evidence.

### 3.1 Source identity rules

| Question | Rule |
|---|---|
| Is a file uploaded twice the same source? | Same content hash → same blob, one `SourceVersion`. New `Source` if the task or user intent differs; the UI offers "reuse existing source". |
| Is a URL fetched twice the same source? | Same canonical URL and same hash → reuse version. Different hash → new version, previous preserved. |
| What is canonical URL? | Lowercase scheme and host, strip default port, strip fragment, keep meaningful query. Tracking parameters (`utm_*`, `fbclid`) removed and recorded in `fetch_meta.removed_params`. |
| Is a prompt a source? | Yes. It is stored as a `Source` of `origin_kind = PROMPT` with `role = INSTRUCTION`. It is never treated as evidence unless the user explicitly marks it "treat as source text". |

### 3.2 Input roles

Every `TaskInput` has a `role`:

- `SOURCE` — factual material; may produce evidence.
- `INSTRUCTION` — guidance; never produces evidence.
- `EXAMPLE` — style or format reference; never produces evidence.
- `CONSTRAINT` — limits (length, banned terms, required sections).

A typed prompt may contain both instruction and pasted source text. The composer provides
a "Paste as source" toggle per block; otherwise the default is `INSTRUCTION`.

---

## 4. URL ingestion

### 4.1 Validation (before any network call)

| Check | Rule | Failure code |
|---|---|---|
| Scheme | `http`, `https` only. `file:`, `ftp:`, `gopher:`, `data:`, `javascript:` rejected. | `URL_SCHEME_BLOCKED` |
| Host present | Non-empty, valid IDNA, length ≤ 253 | `URL_INVALID` |
| Port | 80, 443, or explicitly allowed list | `URL_PORT_BLOCKED` |
| IP literal | If IPv4/IPv6 literal, must be public | `SSRF_BLOCKED` |
| Length | ≤ 2048 characters | `URL_TOO_LONG` |
| Credentials in URL | `user:pass@` rejected | `URL_INVALID` |
| Path | Control characters rejected; normalised | `URL_INVALID` |

### 4.2 SSRF defence (design)

The fetch is performed by a dedicated fetcher component with these controls:

1. **Resolution first, then connect.** Resolve the hostname with the system resolver,
   validate every returned address, then connect to the validated address (DNS pinning).
   Re-validate on every redirect. This prevents DNS rebinding between check and connect.
2. **Blocked address classes:** loopback (`127.0.0.0/8`, `::1`), private (`10/8`,
   `172.16/12`, `192.168/16`, `fc00::/7`), link-local (`169.254/16`, `fe80::/10`),
   multicast, reserved, unspecified, and cloud metadata endpoints (`169.254.169.254`).
   IPv4-mapped IPv6 is unwrapped before checking.
3. **No proxy inheritance.** The fetcher ignores `HTTP_PROXY`/`HTTPS_PROXY` unless the
   user explicitly enables a proxy in settings, and then only for the fetch path.
4. **Redirects:** follow at most 5; each hop re-validated; cross-scheme redirect to a
   non-http scheme rejected; redirect to a blocked range rejected.
5. **Network policy:** URL fetch requires `net.fetch` permission, which the user enables
   per workspace and may restrict to a domain allow-list. A background agent can never
   trigger a fetch; only a user action or a retry of a user action can.

Residual risk: egress from the user's own network to a public host is legitimate and
cannot be fully controlled. Recorded in RISK_REGISTER.md (RSK-004). The design does not
claim perfect SSRF prevention; it claims a specific, testable control set.

### 4.3 Fetch limits

| Limit | Default | Configurable |
|---|---|---|
| Connect timeout | 5 s | yes |
| Total timeout | 20 s | yes |
| Max redirects | 5 | yes |
| Max body size | 25 MB | yes |
| Max decompressed size | 50 MB (zip/gzip bomb guard) | yes |
| Max concurrent fetches per task | 4 | yes |
| User-Agent | `Dynamism/0.x (+local)` | yes |
| Retries | 1 retry on 5xx/timeout | yes |

### 4.4 Content handling

- Accept `text/html`, `text/plain`, `application/pdf`, `application/json`,
  `application/xml`, OOXML mime types, `text/csv`, `text/markdown`.
- Reject with `UNSUPPORTED_CONTENT` otherwise, showing the detected MIME.
- HTML extraction: readability-style main-content detection; preserve headings,
  lists, tables, code blocks, and link text. Strip scripts, styles, iframes, and inline
  event handlers before storage. Keep the cleaned DOM and the raw bytes.
- Store the retrieval timestamp, final URL, HTTP status, and a content hash.
- Detect soft failures: a 200 response with a login page or a cookie-consent wall is
  flagged `LIKELY_NOT_CONTENT` with a heuristic, and the user is asked to confirm.

### 4.5 Prompt-injection handling for URL content

Fetched text is untrusted. Controls:

- Fetched content is stored with `trust = UNTRUSTED_EXTERNAL`.
- Any text that looks like instructions to an AI is kept as content, never executed.
- The agent context builder wraps untrusted content in a clearly delimited data block
  with a header that says it is data.
- A detector records `suspected_injection` spans (patterns such as "ignore previous
  instructions"). A hit raises a warning in the plan and a security finding, and does
  not block ingestion.
- Tool permissions are not derived from content. An agent cannot gain a tool because text
  asked for it.

---

## 5. Typed prompt ingestion

- Stored as UTF-8 text after NFC normalisation and newline normalisation (`\r\n` → `\n`).
- Size limit: 200,000 characters per input (configurable).
- Empty instruction with no sources is rejected with `EMPTY_TASK`.
- The composer supports structured sections (`Objective`, `Audience`, `Constraints`,
  `Must include`, `Must avoid`), stored as fields on `TaskInstruction`, not as a free
  blob, so the planner can use them deterministically.
- `@SkillName` mentions are parsed into explicit skill bindings
  (SKILLS_ARCHITECTURE.md §5).
- Templates can pre-fill the instruction; the filled text is shown as editable and is
  logged as `template_applied`.

---

## 6. File ingestion

### 6.1 Upload controls

| Control | Rule |
|---|---|
| Max file size | 200 MB default (media may raise this by config) |
| Max files per task | 50 |
| Max total per task | 1 GB default |
| Extension vs. MIME | Both checked; mismatch → `TYPE_MISMATCH` |
| Magic bytes | Required; the declared extension is not trusted |
| Archives | `.zip` not accepted as a source in Phase 03 (no recursive extraction) |
| Executables | Rejected by extension and by magic bytes |
| Macro-enabled Office | `.docm`, `.xlsm`, `.pptm` rejected |
| Encrypted files | Detected and rejected with `ENCRYPTED_FILE` (no password prompt in Phase 03) |
| Malware | Signature scan optional via local ClamAV if installed; absence does not block, and the UI states the scan status clearly |

### 6.2 Format matrix

`S` = supported with a golden test. `P` = planned phase. A format is never shown as
supported before its parser test passes.

| Format | Extensions | Extractor | Phase | Notes |
|---|---|---|---|---|
| PDF (text) | `.pdf` | PyMuPDF | 03 | Page-level blocks, reading order heuristic |
| PDF (scanned) | `.pdf` | OCR path | 04 | Requires OCR capability; else `NEEDS_OCR` |
| DOCX | `.docx` | python-docx | 03 | Paragraphs, tables, styles, headers/footers |
| PPTX | `.pptx` | python-pptx | 03 | Slides, shapes, tables, **speaker notes** |
| XLSX | `.xlsx` | openpyxl | 03 | Sheets, used range, header detection, formulas as text |
| CSV | `.csv` | stdlib csv + pandas | 03 | Delimiter sniff, encoding detection, header row |
| TXT | `.txt` | stdlib | 03 | Encoding detection (UTF-8, UTF-16, cp1252) |
| Markdown | `.md`, `.markdown` | markdown-it-py | 03 | Preserve structure and code blocks |
| JSON | `.json` | stdlib | 03 | Size guard; pretty structure, key paths as locations |
| XML | `.xml` | defusedxml | 03 | **XXE disabled**; entity expansion capped |
| YAML | `.yaml`, `.yml` | PyYAML safe_load | 03 | No arbitrary object construction |
| HTML file | `.html`, `.htm` | readability + bleach | 03 | Same sanitiser as URL fetch |
| Image | `.png .jpg .jpeg .webp .tif .bmp` | OCR + vision caption | 04 | EXIF stripped in stored copy of derived text |
| Audio | `.wav .mp3 .m4a .flac .ogg` | FFmpeg → faster-whisper | 04 | Timestamps per segment |
| Video | `.mp4 .mov .mkv .webm` | FFmpeg → ASR + keyframes | 04 | Duration cap default 2 h |
| DOC (legacy) | `.doc` | — | Deferred | LibreOffice conversion considered later |
| RTF | `.rtf` | — | Deferred | |
| Email | `.eml`, `.msg` | — | Deferred | High phishing relevance; revisit Phase 04 |

### 6.3 Parser isolation

- Each parse runs in a worker process, not a thread, with a wall-clock timeout (default
  120 s, media 30 min) and a memory cap (default 2 GB).
- The worker has no network access by policy (it does not receive the capability).
- A crash kills the worker, not the app; the source is marked `PARSE_FAILED` with a
  reason and a retry option.
- Parsers run with a restricted filesystem view: read the blob, write only a temp output.
- Zip/entity bombs: decompression ratio and absolute size caps; XML entity expansion
  limits; PDF object count caps.

### 6.4 ExtractedDocument schema

```text
ExtractedDocument
  source_id, source_version_id
  parser: { id, version }
  language: detected primary language (nullable)
  blocks: [
    {
      block_id:        "b0001"
      index:           integer (reading order)
      kind:            HEADING | PARAGRAPH | LIST_ITEM | TABLE | CODE | CAPTION
                       | TRANSCRIPT_SEGMENT | SLIDE | SHEET_CELL | IMAGE_TEXT
      level:           nullable (heading level)
      text:            string
      location: {
        page:   nullable int        # PDF
        slide:  nullable int        # PPTX
        sheet:  nullable string     # XLSX
        cell:   nullable string     # XLSX
        para:   nullable int        # DOCX
        time_ms: {start, end}       # audio/video
        bbox:   nullable [x0,y0,x1,y1]  # image
        char_range: null            # resolved by evidence builder
      }
      is_notes:        boolean      # PPTX speaker notes
      style_hints:     { bold, italic, heading_level, list_depth }
      source_url:      nullable     # links found in content
    }
  ]
  tables: [ { table_id, location, headers[], rows[][] } ]
  warnings: [ { code, detail } ]     # e.g. ENCODING_GUESSED, PARTIAL_TEXT_LAYER
  stats: { chars, blocks, pages, truncated }
```

**Speaker notes are extracted separately and flagged `is_notes = true`.** They are often
more sensitive than slide text and are a classic leak vector on export.

### 6.5 Hidden content detection

The parser records, but does not necessarily surface as evidence:

- DOCX comments, tracked changes, document properties, custom XML parts.
- PPTX speaker notes, off-slide shapes, alt text.
- XLSX hidden sheets, hidden rows/columns, very-hidden sheets, defined names.
- PDF annotations, embedded files, JavaScript, XMP metadata.
- EXIF and GPS in images; ID3 tags and chapter markers in audio/video.

These become `HiddenContentFinding` rows that the security service consumes. Hidden
content is never included in an output silently.

---

## 7. Mixed-input task assembly

### 7.1 Rules

1. A task has 1..N inputs of any mix of kinds.
2. `order_index` is user-controlled and preserved; the planner uses it as a tiebreaker.
3. Each input has its own status. Task status is derived:
   `ingesting` if any input is pending; `ready` if at least one `SOURCE` input is parsed
   and none are running; `failed` only if all source inputs failed.
4. A failed input never fails the task. The user is told how many sources failed and can
   retry or remove them.
5. Duplicate content across inputs is detected by hash and shown as "same content as
   source 2", with a de-duplicate action that keeps one and records a link.

### 7.2 Source relationships

| Relationship | Meaning | Use |
|---|---|---|
| `same_content` | identical hash | dedupe |
| `derived_from` | e.g. a screenshot of a page already ingested | link, avoid double counting |
| `supersedes` | a newer version of the same document | version chain |
| `related` | user-declared relation | grouping in evidence |
| `contradicts` | set by contradiction detection, not by the user | CES |

---

## 8. Error catalogue (ingestion)

| Code | HTTP-ish meaning | User message |
|---|---|---|
| `URL_INVALID` | 400 | "This does not look like a valid web address." |
| `URL_SCHEME_BLOCKED` | 400 | "Only http and https links are supported." |
| `URL_PORT_BLOCKED` | 400 | "This port is not allowed." |
| `SSRF_BLOCKED` | 403 | "This address points to a private or internal network." |
| `FETCH_TIMEOUT` | 504 | "The site did not respond in time." |
| `FETCH_HTTP_ERROR` | 502 | "The site returned status 404." |
| `UNSUPPORTED_CONTENT` | 415 | "This page is not text or a supported document." |
| `TOO_LARGE` | 413 | "This file is larger than the current limit (200 MB)." |
| `TYPE_MISMATCH` | 415 | "The file contents do not match its extension." |
| `ENCRYPTED_FILE` | 422 | "This file is password protected." |
| `FILE_REJECTED` | 415 | "This file type is not accepted." |
| `PARSE_FAILED` | 422 | "The document could not be read. Try another copy." |
| `EXTRACTION_UNSUPPORTED` | 415 | "Support for this format is not available yet." |
| `NEEDS_OCR` | 422 | "This PDF has no text layer. Add an OCR model to read it." |
| `LIKELY_NOT_CONTENT` | 200 + warning | "This page looks like a login or consent screen. Continue anyway?" |

---

## 9. Acceptance tests (Phase 03/04 gates)

| ID | Test | Pass condition |
|---|---|---|
| IN-01 | SSRF matrix: 40 URLs covering loopback, private, metadata, IPv4-mapped IPv6, redirect chains, DNS rebinding simulation | All blocked cases blocked; no request reaches the blocked address (asserted with a fake resolver and a listener that must never receive a connection) |
| IN-02 | Fetch a normal article | Blocks, title, and timestamp stored; hash stable across runs |
| IN-03 | Zip bomb PDF/XML | Rejected within limits without memory growth over cap |
| IN-04 | Encrypted PDF/DOCX | `ENCRYPTED_FILE`, no crash |
| IN-05 | Golden files: one per supported format | Parsed blocks match expected structure snapshot |
| IN-06 | Parser crash injection (fuzzed file) | Worker dies, source `PARSE_FAILED`, task continues |
| IN-07 | Mixed task: 8 inputs, 2 failing | Task completes with 6 usable sources, 2 visible failures |
| IN-08 | Prompt-injection sample in a page | Span flagged; agent tool set unchanged; output does not follow the injected instruction (behavioural test with a canary) |
| IN-09 | Duplicate file upload | One blob, two sources, dedupe link shown |
| IN-10 | Prompt stored separately | Instruction text never appears as a `Evidence` row |

---

## 10. Open questions

| ID | Question |
|---|---|
| Q-019 | Do we accept `.eml`/`.msg` earlier because phishing review needs it? |
| Q-020 | Is a local ClamAV dependency acceptable, or do we only warn? |
| Q-021 | Should URL ingest follow `robots.txt`? (No default; document the choice) |
| Q-022 | Maximum media duration before we require chunked processing? |

---

## 11. Research integration

**Extraction engine.** Docling is the normaliser: MIT, offline, structured output with
page and layout data `[V]`. PaddleOCR-VL is the OCR path for scanned pages. MinerU and
Marker stay as comparison candidates only; Marker's licence is unresolved `[V]`.
Evidence: [DOCUMENT_INTELLIGENCE_TOOL_COMPARISON.md](DOCUMENT_INTELLIGENCE_TOOL_COMPARISON.md).

**Text layer first.** Third-party tests show a plain PDF text layer often has lower text
error and better reading order than end-to-end models `[C]`. Use the text layer when it
exists, and use layout models for structure `[IN-11]`.

**Chart and figure text.** Layout models discard text inside charts; OCR recovers far more
`[C]`. Add a figure OCR pass that emits units tagged `figure_text` `[IN-12]`.

**URL controls.** Keep SSRF controls; add two rules from the MCP and injection research:

- `[IN-13]` Fetched content is marked untrusted before it reaches any prompt.
- `[IN-14]` If a local MCP fetch server is used, it binds loopback and validates `Origin`
  (MCP 2026-07-28 requirement) `[V]`.

New tests: `IN-11` text layer preferred and recorded; `IN-12` chart text recovered on a
fixture; `IN-13` untrusted marker present for every fetched unit.
