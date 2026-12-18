# Integration Opportunities

Status: **research**, checked 2026-12-13.
Purpose: rank what DYNAMISM should integrate, in what order, with the justification,
alternative, licence and security note the architecture rules require.

## 1. Admission rule

[R-027] No dependency enters the architecture without: a requirement ID, a technical
justification, a documented alternative, a licence assessment, a security assessment, a
compatibility note, an owner and a rollback plan.

## 2. Ranked opportunities

### INT-01 Docling for document normalisation

| Field | Value |
|---|---|
| Requirement | R-002 file input, C05 structure preservation |
| Justification | MIT `[V]`, offline, structured output with page and layout provenance `[M]` |
| Alternative | MinerU (licence review), Marker (GPL), own parser (months of work) |
| Licence | MIT `[V]` |
| Security | Python library, no service; models downloaded once; run in worker with no network |
| Compatibility | Windows x86-64/arm64 documented `[M]`; heavy dependency tree `[A]` |
| Owner | Ingestion module owner |
| Rollback | Capability interface `extract(document) -> units`; swap backend without touching CES |
| Phase | 03 |

### INT-02 sqlite-vec for evidence vectors

| Field | Value |
|---|---|
| Requirement | R-008 retrieval, ST-03 single database |
| Justification | Vectors inside the CES database, no service, metadata filtering `[V]` |
| Alternative | FAISS (separate index file), Qdrant (service) |
| Licence | MIT or Apache-2.0 `[V]` |
| Security | Native C extension; pinned version; loaded only by our process |
| Compatibility | Pre-1.0 `[V]`; brute force at scale `[V]` |
| Owner | Storage owner |
| Rollback | Repository abstraction; store vectors as BLOBs and compute in Python if needed |
| Phase | 04 |

### INT-03 Ollama behind the Model Gateway

| Field | Value |
|---|---|
| Requirement | R-006 local inference, ADR-011 |
| Justification | MIT `[V]`, native Windows `[V]`, OpenAI-compatible endpoint `[V]` |
| Alternative | llama.cpp server directly (kept as second runtime) |
| Licence | MIT `[V]` |
| Security | Loopback only; Gateway is the only client; no model pulls by agents |
| Compatibility | Default context 4096 must be overridden `[V]` |
| Owner | Inference owner |
| Rollback | Gateway speaks an internal protocol; runtime adapter is one class |
| Phase | 02 |

### INT-04 PaddleOCR for scanned pages

| Field | Value |
|---|---|
| Requirement | R-002, scanned PDF support |
| Justification | Apache-2.0 code `[V]`, strong multilingual OCR, CPU path `[M]` |
| Alternative | Tesseract via OCRmyPDF (weaker layout), olmOCR (GPU heavy) |
| Licence | Apache-2.0 `[V]`; model cards to verify `[U]` |
| Security | Model files scanned with ModelScan; no network at run time |
| Compatibility | Paddle runtime weight `[A]`; Windows path depends on package `[U]` |
| Owner | Ingestion owner |
| Rollback | `ocr(page) -> text_blocks` interface |
| Phase | 03 |

### INT-05 python-docx, python-pptx, openpyxl, WeasyPrint

| Field | Value |
|---|---|
| Requirement | R-012 export formats |
| Justification | MIT/BSD `[V]`, mature, template-driven, no Office install |
| Alternative | PptxGenJS (charts), ReportLab (PDF), Typst (PDF/UA) |
| Licence | MIT, MIT, MIT, BSD-3 `[V]` |
| Security | Pure file writers; no macros; validate output paths |
| Compatibility | Deterministic output; rendering must be checked in the target viewer `[A]` |
| Owner | Deliverables owner |
| Rollback | Renderer registry already allows multiple renderers per format |
| Phase | 06 |

### INT-06 Agent Skills format as an import format

| Field | Value |
|---|---|
| Requirement | R-013 skill model |
| Justification | Neutral standard under AAIF `[V]`; `SKILL.md` frontmatter is small `[V]` |
| Alternative | Proprietary manifest only, which blocks reuse |
| Licence | Apache-2.0 code, CC-BY-4.0 docs `[V]` |
| Security | Import never executes; all skills pass quarantine |
| Compatibility | Our manifest extends it with permissions and limits `[A]` |
| Owner | Skills owner |
| Rollback | Import is a parser; disable without affecting stored skills |
| Phase | 05 |

### INT-07 BM25 via SQLite FTS5

| Field | Value |
|---|---|
| Requirement | R-008, deterministic fallback |
| Justification | Built into SQLite, public domain, no model, deterministic ranking `[V]` |
| Alternative | rank_bm25 in Python (rebuild index in memory) |
| Licence | SQLite is public domain `[V]` |
| Security | No new surface |
| Compatibility | Tokeniser choice matters for non-English text `[A]` |
| Owner | Retrieval owner |
| Rollback | Already the fallback, so removal is trivial |
| Phase | 04 |

### INT-08 OSV-Scanner and OpenSSF Scorecard in CI

| Field | Value |
|---|---|
| Requirement | R-014 supply chain |
| Justification | Free, scriptable, standard outputs `[V]` |
| Alternative | Grype with a mirrored DB |
| Licence | Apache-2.0 `[V]` |
| Security | CI only, no runtime presence |
| Compatibility | Needs network in CI; fine |
| Owner | Build owner |
| Phase | 02 |

### INT-09 ModelScan as a model gate

| Field | Value |
|---|---|
| Requirement | R-014, T-03 |
| Justification | Reads model files without executing; Apache-2.0 `[V]` |
| Alternative | Allow-list of digests only |
| Licence | Apache-2.0 `[V]` |
| Security | Known false negatives `[C]`; combine with digest allow-list |
| Owner | Security owner |
| Phase | 02 |

### INT-10 Spotlighting-style provenance marking

| Field | Value |
|---|---|
| Requirement | R-010 injection resistance |
| Justification | Cheap, prompt-level, no training; reported large ASR reduction `[R]` |
| Alternative | CaMeL-style capability engine (large effort, big utility cost `[C]`) |
| Licence | Technique, no code dependency |
| Security | Defence in depth, not a guarantee |
| Owner | Agent runtime owner |
| Phase | 05 |

## 3. Sequencing

```mermaid
flowchart LR
    P2["Phase 02"] --> I3["INT-03 Ollama"]
    P2 --> I8["INT-08 CI scans"]
    P2 --> I9["INT-09 ModelScan"]
    P3["Phase 03"] --> I1["INT-01 Docling"]
    P3 --> I4["INT-04 PaddleOCR"]
    P4["Phase 04"] --> I2["INT-02 sqlite-vec"]
    P4 --> I7["INT-07 BM25"]
    P5["Phase 05"] --> I6["INT-06 Skills"]
    P5 --> I10["INT-10 Spotlighting"]
    P6["Phase 06"] --> I5["INT-05 Renderers"]
```

No integration starts before its phase gate in
[PHASE_ROADMAP.md](PHASE_ROADMAP.md).

## 4. Deliberately not integrated

Docling-Graph (semantic extraction layer) is interesting but adds a second extraction
path; keep it as a later option. LightRAG and GraphRAG are experiments only. Pipelock's
idea is adopted as design; the product is not integrated.

## 5. Effort signals

| Opportunity | Shape | Rough effort `[A]` |
|---|---|---|
| INT-01 Docling | library + worker | medium |
| INT-02 sqlite-vec | extension + migration | small |
| INT-03 Ollama | HTTP adapter + supervisor | small |
| INT-04 PaddleOCR | library + OCR interface | medium |
| INT-05 renderers | four libraries + templates | medium to large |
| INT-06 skills | parser + registry | medium |
| INT-10 Spotlighting | prompt builder change | small |

## 6. Open questions

| ID | Question |
|---|---|
| Q-092 | Does Docling's dependency tree fit our install size budget? |
| Q-093 | Do we vendor the sqlite-vec binary per platform, or build from source? |
| Q-094 | Is a second OCR engine worth the maintenance cost? |
