# Document Intelligence Tool Comparison

Status: **research**, checked 2026-12-13. No tool installed or run.
Related: [INPUT_INGESTION_SPECIFICATION.md](INPUT_INGESTION_SPECIFICATION.md),
[EVIDENCE_AND_DATA_MODEL.md](EVIDENCE_AND_DATA_MODEL.md). PoC: PoC-01 in
[PROOF_OF_CONCEPT_BACKLOG.md](PROOF_OF_CONCEPT_BACKLOG.md).

## 1. What ingestion must preserve

The Canonical Evidence State needs, for every extracted unit:

1. The exact text, verbatim.
2. The source document and page (or sheet, slide, timestamp).
3. The position in reading order.
4. Table structure where the unit is a table cell.
5. A stable locator so a reviewer can jump to it.

A tool that produces "nice Markdown" but loses page numbers cannot feed the CES. That is
the test used below.

## 2. Comparison

| Tool | Licence | Formats | Structure and order | Page provenance | OCR | Offline | Windows | Verdict |
|---|---|---|---|---|---|---|---|---|
| Docling | MIT `[V]` | PDF, DOCX, PPTX, XLSX, HTML, EPUB, images, email, audio/video `[M]` | yes, structured document model `[M]` | page and layout data `[M]` | pluggable `[M]` | yes, prefetch models `[M]` | x86-64, arm64 `[M]` | ADOPT |
| MinerU | custom Apache-2.0-based `[V]` | PDF, images, Office, EPUB, HTML `[M]` | yes, layout model `[M]` | citation locators `[M]` | yes `[M]` | yes `[M]` | Windows documented `[M]` | ADAPT |
| Marker | GPL (code), modified OpenRail-M (weights) `[V]` | PDF, images, PPTX, DOCX, XLSX, HTML `[M]` | yes `[M]` | not verified `[U]` | model-based `[M]` | yes `[M]` | CPU/GPU paths `[M]` | EXPERIMENT |
| PaddleOCR | Apache-2.0 `[V]` | images, PDF pages `[M]` | layout, table, formula pipelines `[M]` | not verified `[U]` | yes, its core purpose `[M]` | yes `[M]` | depends on runtime `[U]` | ADOPT (OCR) |
| PyMuPDF | AGPL-3.0 or commercial `[V]` | PDF, XPS, EPUB, images `[M]` | geometry, tables `[M]` | page numbers `[V]` | via Tesseract `[M]` | yes `[M]` | wheels `[M]` | REJECT |
| Unstructured | Apache-2.0 `[V]` | many `[M]` | element types `[M]` | inconsistent `[U]` | optional `[M]` | yes `[M]` | not verified `[U]` | LEARN FROM |
| Apache Tika | Apache-2.0 `[V]` | very many `[M]` | text and metadata only `[M]` | no `[M]` | via Tesseract `[M]` | yes `[M]` | JVM `[M]` | LEARN FROM |
| OCRmyPDF | not verified `[U]` | PDF `[M]` | adds text layer only `[M]` | keeps pages `[M]` | Tesseract `[M]` | yes `[M]` | documented `[M]` | LEARN FROM |
| FFmpeg | LGPL/GPL by build `[V]` | audio, video, images `[M]` | n/a | timestamps `[M]` | no | yes `[M]` | builds `[M]` | ADOPT (media) |
| pdfplumber | MIT `[V]` | PDF `[M]` | geometry, heuristic tables `[M]` | page numbers `[M]` | no | yes `[M]` | not verified `[U]` | EXPERIMENT |
| Camelot | MIT `[V]` | PDF tables `[M]` | table cells `[M]` | page numbers `[M]` | optional `[M]` | yes `[M]` | not verified `[U]` | EXPERIMENT |
| olmOCR | Apache-2.0 (code) `[V]` | PDF, images `[M]` | reading order, tables, equations `[M]` | not verified `[U]` | yes `[M]` | yes `[M]` | not verified `[U]` | EXPERIMENT |

## 3. The licence problem in one paragraph

Three of the strongest extractors carry licensing that blocks a closed desktop product:
Marker's code is GPL and its weights use a modified Open Rail-M licence with limits `[V]`;
PyMuPDF is AGPL-3.0 unless a commercial licence is bought `[V]`; MinerU's licence is
Apache-2.0 "with additional conditions" whose commercial effect is unverified `[V]`.
Docling is MIT `[V]`, which is why it is the default, not because it is necessarily the
most accurate.

## 4. Ingestion pipeline design (research-informed)

```mermaid
flowchart TD
    A["File or URL"] --> B["Type detect + size limit"]
    B --> C{"Native text?"}
    C -->|"PDF with text layer"| D["Docling: layout + reading order"]
    C -->|"Scanned"| E["Render pages, PaddleOCR-VL"]
    C -->|"Office"| F["Docling native parsers"]
    C -->|"Audio/video"| G["FFmpeg + ASR"]
    D --> H["DoclingDocument JSON"]
    E --> H
    F --> H
    G --> I["Timestamped transcript"]
    H --> J["Evidence units: ev_ nodes<br/>text, page, order, bbox"]
    I --> J
    J --> K["Hash + immutable blob"]
    K --> L["CES ingest record"]
```

The key decision: **Docling is the normaliser, not the truth.** Every unit carries the
original page and bounding box so the reviewer sees the source, not a re-render.

## 5. URL ingestion is a different problem

Nothing in the table above fetches the web. The ingestion workstream found these
requirements `[A]`:

- Fetch through one controlled client with a size cap, a timeout and a content-type allow list.
- Resolve DNS once, pin the IP for the request, and re-check after redirects to stop
  DNS rebinding `[R-SEC, SEC-07]`.
- Strip scripts and hidden text before extraction; mark all fetched text as untrusted in
  the model prompt (Spotlighting, see
  [ACADEMIC_RESEARCH_AND_TECHNIQUES.md](ACADEMIC_RESEARCH_AND_TECHNIQUES.md)).
- Treat JavaScript-rendered pages as a separate, optional browser path, because it needs
  a full browser process.
- Respect robots and site terms; record the fetch time and final URL in provenance.

## 6. Evidence from third-party tests

- DEV Community benchmark, 2026-10-16, 27 documents up to 487 pages `[C]`
  (https://dev.to/harshith_raju/i-benchmarked-8-pdf-extractors-on-27-documents-from-1-to-487-pages-heres-what-broke-and-what-won-ca8):
  table TEDS 0.83 Docling, 0.80 MinerU, 0.74 Marker without OCR, 0.11 pdfplumber. Tesseract 5
  gave the best OCR on clean scans; layout models discarded chart text (Docling recovered
  3% of chart facts, EasyOCR 84%).
- GitHub notes, https://github.com/tmnestor/parsing-benchmark-notes `[C]`: on synthetic
  documents a plain text layer had the lowest text edit distance and best reading order;
  MinerU VLM had the best table TEDS.
- Community comparison on five PDFs, r/Rag 2026-11-11 `[C]`: Docling best tables, slowest
  on a long report (~4 min); MinerU ~60 s; Marker ~80 s; PyMuPDF4LLM fast but no OCR by
  default.
- olmOCR-Bench publishes results for several tools but is run by a vendor in the space `[M]`.
- Marker's own release notes report its own scores `[M]`; not comparable.
- These are single-author, small-sample tests. PoC-01 still runs on **our** documents with
  page-level truth, but the direction is consistent: Docling for structure, a text layer
  when present, and a separate OCR pass for chart and figure text.

## 7. What to measure in PoC-01

| Metric | Definition | Pass |
|---|---|---|
| Text recall | share of ground-truth words recovered | ≥ 0.98 for born-digital |
| Reading order | Kendall tau against manual order on 20 pages | ≥ 0.90 |
| Page attribution | share of units with correct page | 1.00 |
| Table fidelity | cell-level F1 on 15 tables | ≥ 0.85 |
| Runtime | seconds per 20-page PDF on target hardware | recorded, no threshold |
| Peak RAM | measured | must fit device |

## 8. Limits

- Format coverage claims are maintainer claims; only some are tested here.
- Windows support is "documented" for some tools and "unknown" for others.
- OCR quality on poor scans is not established by any source read.

## 9. Open questions

| ID | Question |
|---|---|
| Q-076 | Do we accept Docling's model download at first run, or ship a prefetched bundle? |
| Q-077 | Is the browser path for JavaScript pages in scope for Phase 04? |
| Q-078 | Who writes the ground-truth set for PoC-01? |
