# Research Decision Register

Status: **research record**, 2026-12-13. This is the single source of truth for research
decisions. Comparison documents must agree with this table.

Decision classes: **ADOPT** (integrate after normal checks), **ADAPT** (valuable, needs
changes), **LEARN FROM** (architecture or technique only), **EXPERIMENT** (needs a PoC),
**REJECT** (unsuitable, unsafe, incompatible, unmaintained or unnecessary).

## 1. ADOPT

| ID | Item | Requirement | Reason | Confidence |
|---|---|---|---|---|
| RD-01 | Docling | R-002, C05 | MIT, offline, structured output with page data `[V]` | high |
| RD-02 | Ollama | R-006 | MIT, native Windows, OpenAI-compatible, simplest | high |
| RD-03 | llama.cpp | R-006 | MIT, second runtime, direct GGUF control | high |
| RD-04 | sqlite-vec | R-008, ST-03 | In-file vectors, no service; pin version | medium |
| RD-05 | SQLite FTS5 BM25 | R-008 | Deterministic fallback, built in | high |
| RD-06 | PaddleOCR | R-002 | Apache-2.0 code, strong OCR, CPU path | medium |
| RD-07 | python-docx, python-pptx, openpyxl | R-012 | MIT, template-driven, no Office needed | high |
| RD-08 | WeasyPrint | R-012 | BSD-3, HTML/CSS paged media, PDF tagging | high |
| RD-09 | Agent Skills format (import) | R-013 | Neutral standard under AAIF `[V]` | high |
| RD-10 | OSV-Scanner, OSV.dev | R-014 | Version-accurate advisories, offline DB | high |
| RD-11 | OpenSSF Scorecard | R-014 | Comparable maintenance signal | high |
| RD-12 | Bandit, pip-audit, Gitleaks | R-014 | Cheap, offline, CI native | high |
| RD-13 | ModelScan | R-014 | Reads model files without executing | medium |
| RD-14 | Spotlighting technique | R-010 | Prompt-level, cheap, reported large ASR drop `[R]` | medium |
| RD-15 | Claim checker (MiniCheck/HHEM class) | R-009 | Small local model, reported GPT-4-level checks `[R]` | medium |

## 2. ADAPT

| ID | Item | Change needed | Reason |
|---|---|---|---|
| RD-20 | MinerU | Licence review; comparison backend only | Strong output, custom licence `[V]` |
| RD-21 | PydanticAI | Borrow typed tools and approval patterns | Do not surrender engine control |
| RD-22 | Trivy | Mirrored DB, telemetry off | Needs network by default `[M]` |
| RD-23 | Syft + Grype | Release artefacts only | CPE false positives `[M]` |
| RD-24 | FFmpeg | Ship an LGPL build | Licence depends on build flags `[V]` |
| RD-25 | Typst | Evaluate for PDF/UA only | Licence Apache-2.0 `[V]`; accessibility claims unproven |
| RD-26 | CaMeL (dual-context idea) | Simplified: reading context has no tools | Full system costs utility `[C]` |
| RD-27 | Pipelock (egress mediation idea) | Worker design only | Product is larger than needed |

## 3. LEARN FROM

| ID | Item | What we take |
|---|---|---|
| RD-30 | LangGraph | Checkpoint and interrupt patterns |
| RD-31 | LlamaIndex | At-least-once resume warning; idempotent steps |
| RD-32 | Haystack | Explicit pipeline composition |
| RD-33 | OpenAI Agents SDK | Guardrail and approval patterns |
| RD-34 | GraphRAG | Community-summary retrieval idea |
| RD-35 | Unstructured | Element-typed partitioning vocabulary |
| RD-36 | Apache Tika | Metadata extraction coverage |
| RD-37 | OCRmyPDF | Text-layer idea, not the tool |
| RD-38 | Trove | Ranking, graph UI and eval-harness ideas only; low activity `[V]` |
| RD-39 | Semgrep CE | Rule engine concept; write our own rules |

## 4. EXPERIMENT

| ID | Item | PoC | Why not adopt yet |
|---|---|---|---|
| RD-40 | Marker | PoC-01 | Licence conflict unresolved `[V]` |
| RD-41 | LightRAG | PoC-09 | Index cost and second index |
| RD-42 | pdfplumber, Camelot | PoC-01 | Table cross-check only |
| RD-43 | olmOCR | PoC-01, PoC-10 | GPU heavy `[M]` |
| RD-44 | NVIDIA SkillSpector | PoC-07 | Coverage unproven `[U]` |
| RD-45 | GuardDog | PoC-07 | Needs package downloads `[M]` |
| RD-46 | Presidio | PoC-06 | Incomplete PII coverage `[V]` |
| RD-47 | ClearlyDefined | PoC-05 | External API, licence unverified `[U]` |
| RD-48 | reranker models | PoC-03, PoC-08 | Benefit unmeasured |
| RD-49 | Qdrant / FAISS | later | Only if sqlite-vec hits limits |
| RD-50 | Typst / ReportLab | PoC-05 | PDF/UA and fidelity unproven |

## 5. REJECT

| ID | Item | Reason |
|---|---|---|
| RD-60 | PyMuPDF | AGPL-3.0 or commercial `[V]` |
| RD-61 | AutoGen | Archived `[V]` |
| RD-62 | AG2 | Breaking v1, licence unclear `[V]`/`[U]` |
| RD-63 | Semantic Kernel | Successor named by Microsoft `[V]` |
| RD-64 | CrewAI as core | Opaque control flow, weak gate semantics `[A]` |
| RD-65 | vLLM | No native Windows, GPU server `[V]` |
| RD-66 | HF TGI | Archived 2026-03-21 `[V]` |
| RD-67 | LM Studio | Proprietary app licence `[V]` |
| RD-68 | TEI | Linux service `[V]` |
| RD-69 | Elasticsearch | Not open source `[V]` |
| RD-70 | wkhtmltopdf | Archived `[V]` |
| RD-71 | Snyk Agent Scan | Requires cloud API `[C]` |
| RD-72 | Chroma | Redundant with sqlite-vec `[A]` |
| RD-73 | Temporal, Airflow, Prefect, Camunda | Operational weight `[A]` |
| RD-74 | Reddit bulk collection without approval | Terms and approval required `[V]` |
| RD-75 | Google Scholar scraping | Terms restrict automated access |
| RD-76 | Gemma/Llama as default models | Custom weight terms `[V]` |

## 6. Conflicts recorded (not resolved)

| ID | Conflict | Handling |
|---|---|---|
| RC-01 | Marker code licence: metadata Apache-2.0 vs documented GPL `[V]` | No shipping use; ask maintainers |
| RC-02 | sqlite-vec licence: metadata Apache-2.0 vs "MIT or Apache-2.0" elsewhere | Read LICENSE at pinned commit |
| RC-03 | MinerU: "Apache-2.0 based with conditions" | Legal review (Q-070) |
| RC-04 | PaddleOCR-VL speed reports vary by GPU and page type `[C]` | PoC-01 on our hardware |
| RC-05 | CaMeL: strong security vs large utility loss `[R]`/`[C]` | Defer; simplify the idea |
| RC-06 | Skill scanner coverage: vendor claims vs self-reported gaps `[C]` | Two scanners plus human review |

## 7. Decisions that changed a Phase 01 document

| Decision | Document changed |
|---|---|
| RD-01 Docling | SYSTEM_ARCHITECTURE, INPUT_INGESTION |
| RD-04 sqlite-vec | STORAGE, EVIDENCE_AND_DATA_MODEL (via storage) |
| RD-14 Spotlighting | SECURITY, AGENT_ARCHITECTURE |
| RD-30..33 patterns | ARCHITECTURE_DECISION_RECORDS (ADR-021) |
| RD-09 skill format | SKILLS_ARCHITECTURE |
| RD-10..13 tooling | TESTING_AND_ACCEPTANCE, PHASE_ROADMAP |
| MR-13..19 context and scheduling | MODEL_ROUTER_SPECIFICATION |
| RD-62..RD-74 assistant and performance | AI_CHATBOT, CHATBOT_*, PERFORMANCE_* |

## 8. Counts

- ADOPT 15, ADAPT 8, LEARN FROM 10, EXPERIMENT 11, REJECT 17.
- Total 61 decisions; 6 conflicts open; 5 items awaiting a legal opinion.

## 9. Review schedule

| Trigger | Action |
|---|---|
| 180 days | re-check every ADOPT and ADAPT item |
| Major release | re-score the item |
| Advisory | re-check security and decide revoke or upgrade |
| Licence change | immediate review |
| Phase gate | read the whole register before the gate review |

## 10. Open questions

| ID | Question |
|---|---|
| Q-121 | Who owns this register after Phase 01? (see Q-062) |
| Q-122 | Should ADAPT items with a pending legal opinion block Phase 02? |

---

## 11. Chatbot and performance decisions (RD-62..RD-74)

Added by the chatbot and performance workstream, 2026-12-13. Evidence legend as in
[OPEN_SOURCE_LANDSCAPE.md](OPEN_SOURCE_LANDSCAPE.md) §9.

| ID | Decision | Class | Evidence | ADR |
|---|---|---|---|---|
| RD-62 | Assistant is a module inside `apps/api`, not a platform | ADOPT | `[A]` licence and data-model analysis | 028 |
| RD-63 | Chat UI built on our design system, borrowing assistant-ui patterns | ADAPT | `[M]` component scope | 028 |
| RD-64 | Dify, Open WebUI, LibreChat, AnythingLLM rejected as the base | REJECT | `[V]` licences, `[A]` integration cost | 028 |
| RD-65 | Closed route and action registry, no generated code | ADOPT | `[R]` least-privilege tool evidence | 029 |
| RD-66 | Confirmation token bound to an argument hash | ADOPT | `[A]` design, `[R]` tool-call failure modes | 029 |
| RD-67 | Three to eight retrieved tools per turn | ADOPT | `[R]` tool-retrieval gains, `[M]` framework limits | 029 |
| RD-68 | No MCP server in the assistant | REJECT | `[V]` protocol does not enforce authorisation; `[R]` tool-poisoning rates | 029 |
| RD-69 | Hybrid FTS5 plus sqlite-vec plus RRF for product knowledge | ADOPT | `[R]` BEIR and rerank studies, `[V]` sqlite-vec limits | 030 |
| RD-70 | Rerank off by default, enabled only after measurement | EXPERIMENT | `[R]` weak rerankers can lose quality | 030 |
| RD-71 | bge-m3 default candidate; EmbeddingGemma rejected for licence and window | EXPERIMENT | `[V]` model cards | 030 |
| RD-72 | No approval or export capability in the assistant | ADOPT | `[A]` governance requirement R-009 | 031 |
| RD-73 | SSE with replay for chat and progress | ADOPT | `[V]` spec, `[V]` FastAPI support | 032 |
| RD-74 | Local, content-free stage metrics with bounded retention | ADOPT | `[A]` privacy rules R-013, R-029 | 033 |

New conflicts:

| ID | Conflict | Handling |
|---|---|---|
| RC-07 | Open WebUI licence changed after v0.6.6 `[V]` | Not used; noted for any future reference deployment |
| RC-08 | Rerank gain is positive in one study and negative for small cross-encoders in another `[R]` | Off by default; PoC decides |
| RC-09 | Speculative decoding speedups reverse on some model and hardware pairs `[C]` | PoC only; never a planning assumption |

Counts after this section: 74 decisions in total; 9 conflicts open. The earlier counts in
§8 apply to the research pass only.
