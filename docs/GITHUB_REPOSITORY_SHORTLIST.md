# GitHub Repository Shortlist

Status: **research**, checked 2026-12-13.
Purpose: the repositories worth a serious look, with the evidence behind each entry.
This is a shortlist, not an approved dependency list. Nothing here is installed.

## 1. How to read this document

Each entry uses the record template from
[RESEARCH_METHODOLOGY.md](RESEARCH_METHODOLOGY.md) §5, shortened. Scores come from
[TECHNOLOGY_EVALUATION_SCORECARD.md](TECHNOLOGY_EVALUATION_SCORECARD.md).
A shortlisted repository still needs a security review and a proof of concept before
it enters `pyproject.toml` or `package.json`.

## 2. Tier A — strong candidates (score 80+)

### SH-01 Docling

- Repository: https://github.com/docling-project/docling `[V]`
- Licence: **MIT** `[V]`
- What it does: converts PDF, DOCX, PPTX, XLSX, HTML, EPUB, images and more into one
  structured `DoclingDocument`, with layout, reading order, tables and page provenance,
  exportable to lossless JSON and Markdown `[M]`
- Local: yes, models can be prefetched for air-gapped use `[M]`
- Windows: x86-64 and arm64 documented `[M]`
- OCR: pluggable (RapidOCR, EasyOCR, Tesseract); some engines are Linux/CUDA only `[M]`
- Strengths: permissive licence, single document model, good provenance fields, active
- Weaknesses: model download size `[U]`; speed on CPU `[U]`; citation-grade provenance
  is page and layout, not bibliographic `[A]`
- DYNAMISM use: R-002 (file input), C05 (structure preservation), CES `ev_` nodes
- Decision: **ADOPT**, subject to PoC-01
- Score: 90 (see scorecard §7 worked example)

### SH-02 Ollama


- Repository: https://github.com/ollama/ollama `[V]`
- Licence: **MIT** `[V]`
- Latest release seen: v0.40.21, 2026-12-04 `[V]`
- What it does: local model server, model pull and management, OpenAI-compatible
  `/v1` endpoint on port 11434 `[V]`
- Windows: native app, requires Windows 10 22H2 or newer `[V]`
- Default context: 4096, configurable `[V]`
- Concurrency: `OLLAMA_NUM_PARALLEL` (default 1), `OLLAMA_MAX_LOADED_MODELS` `[V]`
- Strengths: lowest integration cost; one process the Model Gateway can manage
- Weaknesses: default context truncation is a real trap `[V]`; daemon lifecycle must be
  supervised `[A]`; model store outside our controlled blob store `[A]`
- DYNAMISM use: R-006 (local inference), ADR-011 (runtime, proposed)
- Decision: **ADOPT** as the first runtime, behind the Model Gateway
- Score: 88

### SH-03 sqlite-vec

- Repository: https://github.com/asg017/sqlite-vec `[V]`
- Licence: MIT or Apache-2.0 `[V]`
- Status: **pre-v1**, breaking changes expected `[V]`
- What it does: `vec0` virtual tables for float, int8 and binary vectors inside SQLite;
  pure C, no dependencies, runs on Windows `[V]`
- Index: brute force only; ANN is a tracked goal, not shipped `[V]`
- Strengths: no extra service, vectors next to evidence rows, metadata and partition
  columns support pre-filtering `[V]`
- Weaknesses: linear scan at large row counts `[V]`; pre-1.0 API churn `[V]`
- DYNAMISM use: R-008 (retrieval over evidence), ST-03 (single database file)
- Decision: **ADOPT** with a pinned version and a BM25-only fallback
- Score: 84

### SH-04 PaddleOCR

- Repository: https://github.com/PaddlePaddle/PaddleOCR `[V]`
- Licence: Apache-2.0 (code) `[V]`; per-model weight terms to check `[U]`
- Latest release seen: 3.8.0, 2026-12-03 `[V]`
- What it does: OCR plus layout, table and formula parsing pipelines; VLM pipeline `[M]`
- Local: yes, CPU and accelerator paths `[M]`
- Strengths: strongest open OCR family, multilingual, CPU viable
- Weaknesses: Paddle runtime is heavy `[A]`; some serving paths are not native Windows `[M]`
- DYNAMISM use: scanned PDFs and images in ingestion
- Decision: **ADOPT** for the OCR path, behind a capability interface
- Score: 82

### SH-05 Pydantic v2 (already a Phase 01 choice)

- Repository: https://github.com/pydantic/pydantic `[V]`
- Licence: MIT `[V]`
- Use: CES schemas, API contracts, skill manifests, router request/response `[V]`
- Decision: **ADOPT** (already in SYSTEM_ARCHITECTURE.md)

## 3. Tier B — adapt or experiment (50–79)

### SH-06 MinerU

- Repo: https://github.com/opendatalab/MinerU `[V]`
- Licence: "MinerU Open Source License", Apache-2.0 based with additional conditions `[V]`
- Strengths: strong layout and table output, citation locators `[M]`
- Weakness: the additional conditions need legal reading before commercial shipping `[V]`
- Decision: **ADAPT** — keep as a comparison candidate in PoC-01, do not ship yet
- Score: 68

### SH-07 PydanticAI

- Repo: https://github.com/pydantic/pydantic-ai `[V]`, MIT `[V]`
- Strengths: typed tools, approval flows, local Ollama support, no telemetry from the
  library `[M]`
- Weakness: it is a framework; adopting it would put agent control flow outside our
  auditable engine `[A]`
- Decision: **ADAPT** — borrow the typed-tool and approval patterns; do not embed
- Score: 72

### SH-08 Haystack

- Repo: https://github.com/deepset-ai/haystack `[V]`, Apache-2.0 `[V]`
- Latest release seen: 3.6.0, 2026-12-10 `[V]`
- Strengths: explicit pipeline components, Ollama generator, tracing `[M]`
- Weakness: no built-in durable approval checkpoint comparable to our engine `[U]`
- Decision: **LEARN FROM** for retrieval pipeline structure
- Score: 70

### SH-09 LightRAG

- Repo: https://github.com/HKUDS/LightRAG `[V]`, MIT `[V]`, EMNLP 2025 `[V]`
- Strengths: incremental graph updates, no JSON-only model requirement, names
  Qwen3-30B-A3B as a reasonable local minimum `[M]`
- Weakness: entity extraction cost per document `[A]`; adds a second index to maintain
- Decision: **EXPERIMENT** (PoC-09) — graph retrieval only if flat retrieval fails
- Score: 66

### SH-10 OSV-Scanner and OSV.dev

- Repo: https://github.com/google/osv-scanner `[V]`, Apache-2.0 `[V]`
- Strengths: version-accurate advisories, offline database mode, reads SBOMs `[M]`
- Decision: **ADOPT** in CI and in the skill intake process
- Score: 86

### SH-11 OpenSSF Scorecard

- Repo: https://github.com/ossf/scorecard `[V]`, Apache-2.0 `[V]`
- Strengths: objective, comparable maintenance signals for any candidate repository `[M]`
- Weakness: scores practices, not code; some checks need network `[M]`
- Decision: **ADOPT** as a screening input in the research pipeline
- Score: 83

### SH-12 NVIDIA SkillSpector

- Repo: https://github.com/NVIDIA/SkillSpector `[V]`, Apache-2.0 `[V]`
- What it does: static scan of agent skills for injection, exfiltration, privilege
  escalation, tool poisoning; optional LLM stage `[M]`
- Weakness: vendor-reported statistics `[M]`; optional LLM stage adds an injection
  surface `[A]`
- Decision: **EXPERIMENT** in the skill quarantine process
- Score: 64

### SH-13 WeasyPrint

- Repo: https://github.com/Kozea/WeasyPrint `[V]`, BSD-3-Clause `[V]`
- Strengths: HTML/CSS paged media, PDF tagging and PDF/UA variant, Windows builds `[V]`
- Weakness: not a full browser engine; conformance not guaranteed by the project `[V]`
- Decision: **ADOPT** for PDF export
- Score: 81

### SH-14 python-docx / python-pptx / openpyxl

- Repos: https://github.com/python-openxml/python-docx `[V]`,
  https://github.com/scanny/python-pptx `[V]`,
  https://foss.heptapod.net/openpyxl/openpyxl `[V]`
- Licences: MIT for all three `[V]`
- Strengths: mature, template-driven, no Office install needed
- Weakness: they write files; they do not render or validate layout `[V]`
- Decision: **ADOPT** for DOCX, PPTX, XLSX generation
- Score: 84

### SH-15 Trove (discovery engine)

- Repo: https://github.com/sumedh-aerram/Trove `[V]`
- Licence: MIT `[V]`; created 2026-06-03; 23 commits `[V]`
- What it does: "discovery engine" that maps repos, papers, templates, MCP servers and
  tools for a project description, with hybrid full-text plus vector search and an MCP
  server for coding agents `[M]`
- Maintenance: low activity, small commit count, single maintainer `[V]`
- Assessment: interesting ranking and graph UI ideas; not production infrastructure `[A]`
- Decision: **LEARN FROM**, at most EXPERIMENT as a metadata source
- Score: 42 (capped: maintenance and maturity)

## 4. Tier C — reference only

| Repository | Licence | Why listed | Decision |
|---|---|---|---|
| https://github.com/microsoft/graphrag `[V]` | MIT `[V]` | Community-summary retrieval design | LEARN FROM |
| https://github.com/openai/openai-agents-python `[V]` | MIT `[V]` | Guardrail and approval patterns | LEARN FROM |
| https://github.com/langchain-ai/langgraph `[V]` | MIT `[V]` | Durable checkpoints, interrupts | LEARN FROM |
| https://github.com/agentskills/agentskills `[V]` | Apache-2.0 (code), CC-BY-4.0 (docs) `[V]` | The `SKILL.md` standard | ADOPT (format) |
| https://github.com/anthropics/skills `[V]` | see repo notices `[U]` | Example skills to inspect, not to run | LEARN FROM |
| https://github.com/DataDog/guarddog `[V]` | Apache-2.0 `[V]` | Malicious package detection | EXPERIMENT |
| https://github.com/ProtectAI/modelscan `[V]` | Apache-2.0 `[V]` | Model file safety scan | ADOPT |
| https://github.com/pypa/pip-audit `[V]` | Apache-2.0 `[V]` | Python dependency audit | ADOPT |
| https://github.com/PyCQA/bandit `[V]` | Apache-2.0 `[V]` | Python static analysis | ADOPT |

## 5. Shortlist statistics

- Repositories shortlisted: 24 in total (5 Tier A, 10 Tier B, 9 Tier C).
- Permissive licences (MIT/Apache/BSD): 20 of 24.
- Copyleft or unclear: Marker, PyMuPDF, Semgrep rules, MinerU conditions, OCRmyPDF (unverified).
- Archived or superseded: AutoGen, wkhtmltopdf, Semantic Kernel (successor named), TGI
  (maintenance mode).
- Single-maintainer or low-activity risk: Trove, SkillShield variants, sqlite-vec
  (sponsored, but pre-1.0).

## 6. Rules for adding a repository to this list

1. The repository must map to a requirement ID.
2. The licence file must be read, not the badge.
3. An archived repository may appear only as LEARN FROM.
4. A repository with no release in 18 months is marked stale.
5. A repository that requires a cloud account for a core function is rejected.

## 7. Open questions

| ID | Question |
|---|---|
| Q-067 | Must every ingestion model be GGUF, or may Docling use its own safetensors models? |
| Q-069 | Do we vendor pinned wheels for Docling and PaddleOCR, or resolve at install time? |
| Q-070 | Who signs off on the MinerU licence conditions? |
