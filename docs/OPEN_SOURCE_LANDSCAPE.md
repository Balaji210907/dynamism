# Open-Source Landscape

Status: **research**. Phase 01, checked 2026-12-13.
Method: [RESEARCH_METHODOLOGY.md](RESEARCH_METHODOLOGY.md). Scores:
[TECHNOLOGY_EVALUATION_SCORECARD.md](TECHNOLOGY_EVALUATION_SCORECARD.md).

## 1. Scope

This document is the map. It answers one question: **which parts of DYNAMISM could be
built on existing open-source work, and which parts have no good external answer?**

Coverage statement: about 60 projects were checked on their primary repository or
official documentation on 2026-12-13. This is a targeted sample, not a census. It
does not cover private repositories, non-English ecosystems, or every package in every
registry. See §8 for the gaps.

Legend for evidence: `[V]` verified on the primary source, `[M]` maintainer claim,
`[C]` community report, `[R]` research result, `[A]` our analysis, `[U]` unknown.

## 2. The landscape in one picture

```mermaid
flowchart TB
    subgraph Build["Build on it"]
        A1["Docling<br/>extraction"]
        A2["sqlite-vec<br/>vectors"]
        A3["Ollama + llama.cpp<br/>inference"]
        A4["python-docx / python-pptx<br/>openpyxl / WeasyPrint"]
        A5["Pydantic v2<br/>schemas"]
    end
    subgraph Adapt["Adapt or borrow technique"]
        B1["PaddleOCR<br/>OCR fallback"]
        B2["BGE-M3 / Qwen3-Embedding<br/>embeddings"]
        B3["BM25 + RRF<br/>hybrid routing"]
        B4["LightRAG<br/>graph retrieval idea"]
        B5["Spotlighting / CaMeL<br/>injection defences"]
    end
    subgraph Avoid["Do not adopt"]
        C1["Marker<br/>GPL + weight limits"]
        C2["PyMuPDF<br/>AGPL"]
        C3["vLLM / TGI<br/>GPU, Linux only"]
        C4["LangGraph / CrewAI<br/>as the core engine"]
        C5["Snyk Agent Scan<br/>requires cloud API"]
    end
    Build --> Engine["DYNAMISM engine"]
    Adapt --> Engine
    Engine --> Local["Local-only, evidence-first product"]
```

## 3. Category map

### 3.1 Inference runtimes

| Candidate | Licence | Local/Windows | Decision | Why |
|---|---|---|---|---|
| Ollama | MIT `[V]` | Native Windows app `[V]` | ADOPT | Simplest local server, OpenAI-compatible API, good model library |
| llama.cpp | MIT `[V]` | Official Windows builds `[V]` | ADOPT (second runtime) | Direct GGUF control, no daemon, good fallback |
| vLLM | Apache-2.0 `[V]` | No native Windows `[V]` | REJECT (for now) | GPU server, Linux/Docker; wrong shape for one desktop |
| HF TGI | Apache-2.0 `[V]` | No; repository archived 2026-03-21 `[V]` | REJECT | Archived; recommends alternatives |
| Transformers | Apache-2.0 `[V]` | Yes `[V]` | LEARN FROM | Useful for evaluation scripts, not for serving |
| LM Studio | Proprietary app `[V]` | Yes `[V]` | REJECT | Cannot ship or automate a proprietary UI dependency |
| TEI | Apache-2.0 `[V]` | Docker only `[V]` | REJECT | We need in-process embeddings, not a Linux service |

### 3.2 Models

| Family | Example checkpoint | Licence | Role |
|---|---|---|---|
| Qwen3 | `Qwen/Qwen3-8B` | Apache-2.0 `[V]` | General reasoning, structured output |
| Qwen3 MoE | `Qwen/Qwen3-30B-A3B` | Apache-2.0 `[V]` | Higher quality when RAM allows |
| Gemma 3 | `google/gemma-3-4b-it` | Gemma Terms `[V]` | Vision + text, but not OSI open |
| Phi-4 | `microsoft/phi-4` | MIT `[V]` | Small reasoning alternative |
| Mistral Small 3.1 | `mistralai/Mistral-Small-3.1-24B-Instruct-2503` | Apache-2.0 `[V]` | 24B quality tier |
| Embeddings | `BAAI/bge-m3`, `Qwen/Qwen3-Embedding-0.6B` | Apache-2.0 `[V]` | Retrieval, skill routing |
| Reranker | `BAAI/bge-reranker-v2-m3` | Apache-2.0 `[V]` | Optional second-stage ranking |
| OCR/VLM | `PaddlePaddle/PaddleOCR-VL`, `Qwen/Qwen3-VL-8B-Instruct` | Apache-2.0 `[V]` | Scanned pages, charts |
| ASR | Whisper / faster-whisper / whisper.cpp | Apache-2.0 (Whisper) `[V]` | Audio input |

Details and exact identifiers: [MODEL_AND_CHECKPOINT_CATALOGUE.md](MODEL_AND_CHECKPOINT_CATALOGUE.md).

### 3.3 Document intelligence

| Candidate | Licence | Decision | Note |
|---|---|---|---|
| Docling | MIT `[V]` | ADOPT | Structure, reading order, tables, offline, Windows |
| PaddleOCR | Apache-2.0 `[V]` | ADOPT (OCR path) | OCR and layout models, CPU capable |
| MinerU | Custom, Apache-2.0 based `[V]` | ADAPT | Strong output, licence needs review |
| Marker | conflicting: repo metadata Apache-2.0, docs report GPL `[V]`; weights modified OpenRAIL-M `[V]` | EXPERIMENT | Fidelity good, licence conflict unresolved |
| PyMuPDF | AGPL-3.0 or commercial `[V]` | REJECT | Network copyleft in a desktop product |
| sqlite-vec | Apache-2.0 per repo metadata `[V]` | ADOPT | In-file vectors, pre-1.0 |
| Unstructured | Apache-2.0 `[V]` | LEARN FROM | Partition model is a useful reference |
| Apache Tika | Apache-2.0 `[V]` | LEARN FROM | Metadata extraction reference, heavy JVM |
| OCRmyPDF | unverified `[U]` | LEARN FROM | Only adds a text layer, no structure |
| FFmpeg | LGPL/GPL by build `[V]` | ADOPT (media only) | Extract audio and frames; licence per build |
| pdfplumber / Camelot | MIT `[V]` | EXPERIMENT | Table extraction cross-check |

### 3.4 Retrieval and evidence

| Candidate | Licence | Decision | Note |
|---|---|---|---|
| sqlite-vec | MIT/Apache-2.0 `[V]` | ADOPT | In-file vectors, no server; brute force is fine at our scale |
| BM25 (in SQLite FTS5) | public domain (SQLite) `[V]` | ADOPT | Deterministic keyword stage, no model needed |
| FAISS | MIT `[V]` | EXPERIMENT | Only if vectors exceed sqlite-vec comfort |
| Qdrant | Apache-2.0 `[V]` | EXPERIMENT | Correct if we ever split into a service |
| Chroma | Apache-2.0 `[V]` | REJECT | Extra runtime for no gain over sqlite-vec |
| Weaviate / Milvus | BSD-3 / Apache-2.0 `[V]` | REJECT | Cluster-scale, wrong for a desktop app |
| Elasticsearch | Elastic/SSPL `[V]` | REJECT | Not open source |
| OpenSearch | Apache-2.0 `[V]` | REJECT | JVM service, unnecessary |
| GraphRAG | MIT `[V]` | LEARN FROM | Community summaries interesting, indexing cost high |
| LightRAG | MIT `[V]` | LEARN FROM | Incremental graph updates; states Qwen3-30B-A3B as local minimum |

### 3.5 Agent frameworks

| Candidate | Licence | Decision | Note |
|---|---|---|---|
| LangGraph | MIT `[V]` | LEARN FROM | Checkpointing and interrupts are the reference design |
| CrewAI | MIT `[V]` | REJECT | Role-play crews do not give auditable gates |
| Haystack | Apache-2.0 `[V]` | LEARN FROM | Explicit pipelines; good retrieval ideas |
| LlamaIndex | MIT `[V]` | LEARN FROM | At-least-once workflow resume is a warning, not a feature |
| Semantic Kernel | MIT `[V]` | REJECT | Microsoft names a successor framework |
| AutoGen | archived `[V]` | REJECT | No maintenance |
| AG2 | unverified `[U]` | REJECT | Successor with breaking v1 changes, licence unclear |
| PydanticAI | MIT `[V]` | ADAPT (patterns only) | Typed agents, approval flows; we keep our own engine |
| OpenAI Agents SDK | MIT `[V]` | LEARN FROM | Guardrail and approval patterns |

### 3.6 Security and supply chain

| Candidate | Type | Licence | Decision |
|---|---|---|---|
| OpenSSF Scorecard | Posture scorer | Apache-2.0 `[V]` | ADOPT (CI) |
| OSV / osv-scanner | Vulnerability DB + matcher | Apache-2.0 `[V]` | ADOPT |
| deps.dev | Dependency API | Apache-2.0 `[V]` | ADOPT (metadata only) |
| ClearlyDefined | Licence metadata | `[U]` | EXPERIMENT |
| Trivy | Scanner | Apache-2.0 `[U]` | ADAPT (needs DB mirror) |
| Syft + Grype | SBOM + match | Apache-2.0 `[V]` | ADAPT |
| Semgrep CE | SAST | LGPL-2.1, rules restricted `[V]` | EXPERIMENT |
| Bandit | Python SAST | Apache-2.0 `[V]` | ADOPT |
| pip-audit | Python deps | Apache-2.0 `[V]` | ADOPT |
| Gitleaks | Secrets | MIT `[V]` | ADOPT (feature complete, watch successor) |
| Presidio | PII | MIT `[V]` | EXPERIMENT |
| GuardDog | Malicious packages | Apache-2.0 `[V]` | EXPERIMENT |
| ModelScan | Model files | Apache-2.0 `[V]` | ADOPT (gate for weights) |
| Snyk Agent Scan | Agent/skill scan | Apache-2.0 `[V]` | REJECT (cloud API) |
| NVIDIA SkillSpector | Skill scan | Apache-2.0 `[V]` | EXPERIMENT |
| Pipelock | Runtime egress control | Apache-2.0 + ELv2 `[V]` | LEARN FROM |

### 3.7 Generation and rendering

| Candidate | Format | Licence | Decision |
|---|---|---|---|
| python-docx | DOCX | MIT `[V]` | ADOPT |
| python-pptx | PPTX | MIT `[V]` | ADOPT |
| PptxGenJS | PPTX | MIT `[V]` | EXPERIMENT (better charts) |
| openpyxl | XLSX | MIT `[V]` | ADOPT |
| WeasyPrint | PDF from HTML/CSS | BSD-3 `[V]` | ADOPT |
| ReportLab | PDF programmatic | BSD `[V]` | EXPERIMENT |
| Typst | PDF, PDF/UA-1 | `[U]` | EXPERIMENT |
| Playwright print | PDF | Apache-2.0 `[V]` | ADAPT (heavy) |
| Pandoc | Conversion | GPL-2.0+ `[U]` | EXPERIMENT (CLI only) |
| LibreOffice headless | Conversion | MPL-2.0 `[V]` | ADAPT (optional, large) |
| wkhtmltopdf | PDF | LGPL-3.0 `[V]` | REJECT (archived) |

### 3.8 Research discovery sources

GitHub, GitLab, Sourcegraph, Hugging Face Hub, arXiv, OpenReview, Semantic Scholar,
Libraries.io, ecosyste.ms, Hacker News (Algolia), Reddit, Lobsters, DEV, Stack Exchange,
OSV, deps.dev, ClearlyDefined, OpenSSF Scorecard. All have documented APIs except
Lobsters (undocumented JSON) and OpenHub (status unknown). Details:
[RESEARCH_SOURCE_DIRECTORY.md](RESEARCH_SOURCE_DIRECTORY.md).

## 4. The five real advantages we found

`[A]` These are the findings that change the Phase 01 architecture, not just links.

1. **Docling plus PaddleOCR covers ingestion without a cloud call.** Docling is MIT,
   runs offline, handles PDF/Office/HTML and exports lossless JSON with page and layout
   data `[V]`. This removes the need to write our own PDF structure parser.
2. **sqlite-vec removes a whole service.** Vectors live in the same SQLite file as the
   Canonical Evidence State. Brute-force search is acceptable at our corpus size, and
   the deterministic BM25 stage still works when embeddings are unavailable `[A]`.
3. **The Agent Skills format is now a neutral standard.** It moved to the Agentic AI
   Foundation under the Linux Foundation on 2026-10-22 `[V]`. DYNAMISM can accept
   `SKILL.md` packages without inventing a package format, while keeping its own
   permission model.
4. **Injection defence is a research field with usable results.** Spotlighting reports
   attack success below 2% on its tested models `[R]`; CaMeL reports 77% of AgentDojo
   tasks solved with provable data-flow security, at a large utility and token cost
   `[R]`. DYNAMISM can adopt the cheap part (provenance marking and dual-context
   separation) and record the expensive part as an experiment.
5. **Claim-level checkers are small and local.** MiniCheck-class models (110M–7B) reach
   GPT-4-level grounding checks at far lower cost `[R]`, and HHEM-1.0-Open is 184M `[R]`.
   This makes an automatic "unsupported claim" pass feasible on a laptop.

## 5. What has no good external answer

`[A]` These parts must be built, not bought:

| Capability | Why nothing fits |
|---|---|
| Deterministic release policy | No surveyed tool separates "audience suitability" from "authorisation"; this is our compliance logic |
| Evidence state with claim binding | RAG frameworks store chunks, not a claim-to-evidence graph with verification states |
| Approval-bound export | Document tools render; none bind an approval to a content hash and version |
| Skill permission envelope | Skill scanners check packages before install; none enforce per-call capability limits at runtime |
| Local-only audit trail | Workflow platforms assume a server and an operator |

## 6. Comparative reading

- Framework detail: [AGENT_FRAMEWORK_COMPARISON.md](AGENT_FRAMEWORK_COMPARISON.md)
- Runtime and model detail: [LOCAL_AI_INFRASTRUCTURE_COMPARISON.md](LOCAL_AI_INFRASTRUCTURE_COMPARISON.md)
- Extraction detail: [DOCUMENT_INTELLIGENCE_TOOL_COMPARISON.md](DOCUMENT_INTELLIGENCE_TOOL_COMPARISON.md)
- Licence traps: [OPEN_SOURCE_LICENCE_AUDIT.md](OPEN_SOURCE_LICENCE_AUDIT.md)
- Rejections with reasons: [REJECTED_AND_HIGH_RISK_PROJECTS.md](REJECTED_AND_HIGH_RISK_PROJECTS.md)
- What we would integrate first: [INTEGRATION_OPPORTUNITIES.md](INTEGRATION_OPPORTUNITIES.md)

## 7. Landscape changes since the original Phase 01 documents

| Change | Effect on Phase 01 docs |
|---|---|
| AutoGen archived, Semantic Kernel superseded | ADR-009's rejection list gains evidence |
| TGI in maintenance mode | Removes it as a fallback runtime |
| Agent Skills standard donated to AAIF | `SKILL.md` becomes an acceptable interchange format |
| sqlite-vec still pre-1.0 with no ANN index | Pin the version; keep BM25 as the fallback |
| MCP revision 2026-07-28 | Local MCP servers must bind loopback and validate Origin |

## 8. Gaps and limits

- G-01 Non-English repositories and communities were not searched.
- G-02 Star and download counts were recorded but never scored; popularity is not quality.
- G-03 We did not run any candidate code. Every behaviour claim is documentary.
- G-04 Several licence strings are unverified: OCRmyPDF, Typst, Trivy, ClearlyDefined.
- G-05 No independent head-to-head benchmark of Docling, MinerU and Marker was found;
  vendor results are not comparable.
- G-06 Windows behaviour for many Python tools is "untested", not "works".

## 9. Assistant and performance tooling (second pass, 2026-12-13)

The chatbot and performance workstream added one more category sweep. Same evidence
legend. This pass covers four groups: chat front ends, local retrieval, rerankers and
embeddings, and performance tooling.

### 9.1 Chat front ends and assistant platforms

| Project | Licence | What it is | Fit |
|---|---|---|---|
| assistant-ui | MIT `[M]` | React chat UI primitives: thread, composer, attachments, tool-call rendering | ADAPT: UI only, backend ours |
| Vercel AI SDK | Apache-2.0 `[V]` | TypeScript streaming and tool-call layer | ADAPT: useful if Next.js hosts the model call; ours does not |
| CopilotKit + AG-UI | MIT `[M]` | In-app copilot SDK and an SSE agent-UI protocol | LEARN FROM: event shape, not the stack |
| LangGraph (OSS) | MIT `[V]` | Stateful agent graph, checkpoints, interrupts | REJECT for the assistant: ADR-009 and ADR-028 |
| Dify | Modified Apache-2.0 `[V]` | Workflow, RAG and agent platform | REJECT as a base: no multi-tenant use without permission |
| Open WebUI | Custom permissive; branding clause since v0.6.6 `[V]` | Self-hosted AI platform | REJECT as a component: it is an application |
| LibreChat | MIT `[C]` | Self-hosted chat application | REJECT: large Node app, no component API |
| AnythingLLM | MIT `[V]` | Desktop and Docker RAG assistant | REJECT as a component: app-first |
| RAGFlow | Apache-2.0 `[V]` | Document-heavy RAG engine | LEARN FROM: chunking and citation UX |

Conclusion: no chat platform can be embedded without either a licence problem or a
second data model. DYNAMISM builds the surface and borrows interaction patterns.

### 9.2 Local retrieval

| Option | Licence | Native hybrid | Fit |
|---|---|---|---|
| SQLite FTS5 + sqlite-vec + RRF | public domain / Apache-2.0 `[V]` | No, fused in app code | ADOPT: one file, no service |
| LanceDB embedded | Apache-2.0 `[V]` | Yes, with rerankers | EXPERIMENT if SQLite latency fails |
| Chroma | Apache-2.0 `[C]` | Hybrid reported as cloud-only `[C]` | REJECT for now |
| Qdrant | Apache-2.0 `[V]` | Yes, dense plus sparse plus ColBERT | REJECT: extra service for one user |
| FAISS | MIT `[V]` | No, index only | REJECT: no transactional metadata |

### 9.3 Rerankers and embeddings

| Model | Dim | Licence | Note |
|---|---|---|---|
| bge-m3 | 1024 | MIT `[V]` | Dense, sparse and ColBERT in one pass; default candidate |
| nomic-embed-text-v1.5 | 768 (MRL) | Apache-2.0 `[V]` | Cheap English baseline |
| Qwen3-Embedding-0.6B | 1024 (MRL) | Apache-2.0 `[V]` | Multilingual, 32k context |
| EmbeddingGemma-300m | 768 | Gemma terms `[V]` | Rejected for default: restrictive licence, 2k window |
| bge-reranker-v2-m3 | — | Apache-2.0 `[V]` | Optional rerank; must be measured before enabling |
| ms-marco-MiniLM rerankers | — | Apache-2.0 `[V]` | EXPERIMENT only: a published test shows they can reduce ranking quality |

### 9.4 Performance tooling

| Tool | Licence | Use |
|---|---|---|
| Ollama metrics endpoint | MIT `[V]` | Load, keep-alive, token counts |
| llama.cpp `llama-server` slot metrics | MIT `[V]` | Queue, cache and slot data |
| PptxGenJS | MIT `[V]` | Fast PPTX build, no Office needed |
| Typst | Apache-2.0 `[V]` | Optional fast PDF path, EXPERIMENT |
| LibreOffice headless | MPL-2.0 `[V]` | Fidelity conversion, high per-file cost |
| pyinstrument / cProfile | BSD / PSF `[V]` | Local profiling, development only |

Rejected for observability: hosted APM and any SaaS dashboard. R-013 and R-029 forbid
sending content off the machine, and a metrics pipeline is still a pipeline.

### 9.5 What changed

1. The assistant is a module, not a platform (ADR-028).
2. Retrieval stays on SQLite and reuses ADR-023 (ADR-030).
3. Rendering keeps native libraries first and treats LibreOffice as a batch, optional path.
4. Performance metrics are first-party, local and content-free (ADR-033).

---

## 10. Open questions

| ID | Question |
|---|---|
| Q-066 | Do we accept a pre-1.0 dependency (sqlite-vec) in the storage layer? |
| Q-067 | Is Azure-free Docling model hosting acceptable, or must every model be GGUF? |
| Q-068 | Which single runtime ships first: Ollama, or llama.cpp with a bundled server? |
