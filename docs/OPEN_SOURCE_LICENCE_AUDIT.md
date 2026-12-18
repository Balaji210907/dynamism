# Open-Source Licence Audit

Status: **research**, checked 2026-12-13. Licence metadata read from each repository's
licence detection on GitHub and from project documentation. This is engineering
assessment, not legal advice. Q-063 records the missing legal review.

## 1. Why this document exists

`[A]` Licence is a product constraint, not a footnote. A copyleft library in a
distributed desktop application can require source disclosure. A model weight licence can
forbid commercial use. A missing licence grants no rights at all.

## 2. Licence inventory

### 2.1 Permissive (safe for a closed product, subject to notices)

| Project | Licence | Verified |
|---|---|---|
| Docling | MIT | 2026-12-13 `[V]` |
| Ollama | MIT | `[V]` |
| llama.cpp | MIT | `[V]` |
| sqlite-vec | Apache-2.0 | `[V]` |
| PaddleOCR | Apache-2.0 | `[V]` |
| pdfplumber | MIT | `[V]` |
| Camelot | MIT | `[V]` |
| WeasyPrint | BSD-3-Clause | `[V]` |
| python-docx | MIT | `[V]` |
| python-pptx | MIT | `[V]` |
| openpyxl | MIT | `[V]` |
| PptxGenJS | MIT | `[V]`; last push 2025-11-28 `[V]` |
| Typst | Apache-2.0 | `[V]` |
| Bandit | Apache-2.0 | `[V]` |
| pip-audit | Apache-2.0 | `[V]` |
| GuardDog | Apache-2.0 | `[V]` |
| ModelScan | Apache-2.0 | `[V]` |
| Presidio | MIT | `[V]` |
| Gitleaks | MIT | `[V]` |
| OSV-Scanner | Apache-2.0 | `[V]` |
| OpenSSF Scorecard | Apache-2.0 | `[V]` |
| Trivy | Apache-2.0 | `[V]` |
| NVIDIA SkillSpector | Apache-2.0 | `[V]` |
| Pipelock (core) | Apache-2.0; enterprise directory ELv2 | `[V]` |
| GraphRAG | MIT | `[V]` |
| LightRAG | MIT | `[V]` |
| Agent Skills specification | Apache-2.0 code, CC-BY-4.0 docs | `[V]` |

Obligation: keep a third-party notices file, preserve copyright lines, and state changes
where a licence requires it (Apache-2.0 requires a NOTICE-style attribution).

### 2.2 Weak or conditional copyleft

| Project | Licence | Effect on us |
|---|---|---|
| OCRmyPDF | MPL-2.0 `[V]` | File-level copyleft: modifications to its files must be published. Use unmodified, as a separate tool |
| Semgrep CE | LGPL-2.1 `[V]` | Dynamic linking allowed; modifications to Semgrep itself must be shared |
| FFmpeg | LGPL-2.1+ by default, GPL if GPL components enabled `[V]` | Ship an LGPL build and record the build flags |
| Pandoc | GPL-2.0 `[V]` | Cannot link into our code. CLI use in a separate process is the only acceptable path, and that still needs review |
| LibreOffice | MPL-2.0 `[V]` | Fine as an optional external converter, not as a linked library |
| wkhtmltopdf | LGPL-3.0 `[V]` | Archived; rejected |

### 2.3 Strong copyleft (blocked)

| Project | Licence | Decision |
|---|---|---|
| PyMuPDF | AGPL-3.0 or commercial `[V]` | REJECT; AGPL network clause is incompatible with a closed desktop product |
| Marker | **conflicting evidence**: GitHub licence metadata reports Apache-2.0 `[V]`, while the project's commercial-use documentation is reported to state GPL `[V]`; model weights use a modified OpenRAIL-M with use limits `[V]` | EXPERIMENT only; resolve in writing before any use |
| Marker weights | OpenRAIL-M derivative `[V]` | Separate from code; use restrictions apply |

### 2.4 Custom or unclear

| Project | Status | Action |
|---|---|---|
| MinerU | Licence detection: NOASSERTION `[V]`; stated as Apache-2.0 based with additional conditions `[V]` | Legal read required (Q-070) |
| Gemma models | Gemma Terms of Use, gated `[V]` | Not OSI open; allow only as user-supplied model |
| Llama models | Llama Community Licence, 700M MAU clause `[V]` | Same |
| DeepSeek R1 distills | MIT for the distill release, base model licence also applies `[V]` | Check the base model per checkpoint |
| ClearlyDefined service | Licence of service repos unverified `[U]` | Metadata use only |
| Anthropic skills repository | Notices file, per-skill terms `[U]` | Inspect before any reuse |

## 3. Model weight licences are a separate audit

`[A]` The code licence says what you may do with the software. The weight licence says
what you may do with the model. They are not the same, and a permissive code licence does
not make the weights permissive.

| Tier | Examples | Commercial use | Redistribution |
|---|---|---|---|
| Permissive | Qwen3, Mistral Small 3.1, Phi-4, BGE, Qwen3-Embedding, PaddleOCR-VL, Qwen3-VL | yes | yes, with notice |
| Community terms | Gemma 3, Llama 3.3/4 | yes, with acceptable-use terms | yes, with terms passed on |
| Restricted | Marker weights, some research models | limited | limited |
| Unknown | many small checkpoints | no assumption | no assumption |

Rule: a model enters the registry only with its licence URL and a recorded review.

## 4. Obligations we must implement

1. Third-party notices generated at build time, not hand-written.
2. A licence field in every SBOM component.
3. A CI check that fails on a new copyleft dependency in the product graph.
4. A documented exception list with an owner and a review date.
5. Separation of "tools we run" from "libraries we link". A GPL CLI in its own process is
   a different risk from a GPL library in our binary, and the distinction is recorded.

## 5. Conflict log

| Item | Conflict | Resolution |
|---|---|---|
| Marker | Repository metadata says Apache-2.0; documentation reportedly says GPL | Treat as unresolved; no shipping use; ask maintainers in writing |
| sqlite-vec | Metadata says Apache-2.0; several secondary sources say MIT or Apache-2.0 | Read the LICENSE file at the pinned commit before release |
| MinerU | "Apache-2.0 based with conditions" | Legal review |
| Trivy | Widely described as Apache-2.0; not read from the licence file in early research | Metadata confirms Apache-2.0 `[V]` |

## 6. What would change the picture

- A commercial PyMuPDF licence would make it usable, at a cost and with a vendor
  dependency.
- A written clarification from Datalab on Marker's code licence.
- A change from Apache-2.0 to a source-available licence in any core dependency. Qwen and
  Mistral have not done this, but the register tracks licence changes.

## 7. Gaps

- No legal review has happened `[U]`.
- Patent clauses (Apache-2.0 §3) were not analysed.
- Transitive dependency licences were not enumerated; only direct candidates were read.
- Model weight licences were read from model cards, not from legal texts.

## 8. Open questions

| ID | Question |
|---|---|
| Q-063 | Is legal review available before Phase 02? |
| Q-070 | Who approves MinerU's additional conditions? |
| Q-098 | Do we allow GPL tools as separate processes, and who records the exception? |
| Q-099 | Is a third-party notices generator part of the Phase 02 build? |
