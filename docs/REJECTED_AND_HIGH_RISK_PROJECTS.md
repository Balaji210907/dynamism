# Rejected and High-Risk Projects

Status: **research**, checked 2026-12-13.
Purpose: record what was rejected and why, so the decision is not silently reopened.
Related: [OPEN_SOURCE_LICENCE_AUDIT.md](OPEN_SOURCE_LICENCE_AUDIT.md),
[RESEARCH_DECISION_REGISTER.md](RESEARCH_DECISION_REGISTER.md).

## 1. Why a rejection list matters

`[A]` A rejected tool is not a bad tool. It is a tool that fails one of our constraints:
local-only operation, licence, maintenance or auditability. Without a written reason, the
same tool is proposed again in six months and the analysis is repeated.

## 2. Rejected for licensing

| Project | Licence | Reason | Alternative |
|---|---|---|---|
| PyMuPDF | AGPL-3.0 or commercial `[V]` | Network copyleft in a distributed desktop product; a commercial licence is a cost and a dependency | Docling, pdfplumber for geometry |
| Marker | GPL code, modified OpenRail-M weights `[V]` | Code copyleft plus weight terms that restrict commercial use | Docling, MinerU (after review) |
| Elasticsearch | Elastic License / SSPL `[V]` | Not open source | OpenSearch, but we use SQLite FTS5 |
| wkhtmltopdf | LGPL-3.0 `[V]`, archived `[V]` | Archived, old WebKit, unsafe with untrusted HTML | WeasyPrint, Playwright |
| Semgrep rule packs | Proprietary rules licence `[V]` | Rules are limited to internal business use; redistribution unclear | Own rules, Bandit |

## 3. Rejected for maintenance

| Project | Signal | Reason |
|---|---|---|
| AutoGen | Repository states it is archived `[V]` | No fixes, no advisories response |
| Semantic Kernel | Microsoft names Agent Framework as successor `[V]` | Starting on a superseded stack |
| HF TGI | Maintenance mode, recommends vLLM/SGLang `[V]` | No future |
| AG2 | v1 moved classic APIs to a separate package, breaking changes `[V]`; licence unverified `[U]` | Migration risk plus licence uncertainty |
| Gitleaks | Maintainer states feature complete, successor in progress `[V]` | Still usable, but flagged for replacement review |

## 4. Rejected for local-only rule

| Project | Problem |
|---|---|
| Snyk Agent Scan | Analysis requires a Snyk API token and sends tool metadata to Snyk `[C]` |
| deps.dev as a runtime dependency | Hosted by Google, not self-hostable `[V]`; acceptable for metadata, not for product function |
| ClearlyDefined as a runtime dependency | Hosted API with rate limits `[V]`; unacceptable as a hard requirement |
| Any hosted vector database | Sends evidence content off the machine |
| LM Studio | Proprietary application licence `[V]`; cannot be bundled or automated as a dependency |

## 5. Rejected for architecture mismatch

| Project | Why it does not fit |
|---|---|
| vLLM | No native Windows support `[V]`; GPU server model |
| TEI | Docker/Linux service for embeddings `[V]`; we need in-process |
| Qdrant, Weaviate, Milvus | Server processes for a single-user desktop app; sqlite-vec covers our scale |
| Chroma | Extra runtime, no advantage over sqlite-vec at our size `[A]` |
| Temporal, Airflow, Prefect, Camunda | Operational weight far above a single-user job table `[A]` |
| LangGraph as the core engine | Agent-owned control flow conflicts with auditable approval gates `[A]` |
| CrewAI | Role-play abstraction, weak gate semantics `[A]` |

## 6. High-risk but not rejected

These are allowed only under the controls stated.

| Project | Risk | Control |
|---|---|---|
| MinerU | Additional licence conditions `[V]` | Legal review before shipping; comparison only |
| sqlite-vec | Pre-1.0 API `[V]` | Pin version, wrap behind our repository layer, BM25 fallback |
| PaddleOCR | Heavy runtime, per-model weight terms `[U]` | Isolate behind capability interface; verify model cards |
| ModelScan | Known false negatives `[C]` | Combine with hash allow-list and licence check |
| SkillSpector | Coverage unproven `[U]` | Never the only gate; human review required |
| Trivy | Network for DB updates, telemetry `[M]` | Mirrored DB, telemetry disabled, offline flag |
| Presidio | Incomplete PII coverage `[V]` | Advisory only; human review remains mandatory |
| LightRAG | Indexing cost, second index `[A]` | Experiment only; measure before adoption |
| GraphRAG | Requires valid JSON from local models; docs warn of malformed output through Ollama `[C]` | Not in Phase 02; experiment if needed |
| Pandoc | GPL-2.0+ `[U]` if linked; we would use CLI only | Separate process, no linking, legal check |
| FFmpeg | GPL if built with GPL components `[V]` | Ship an LGPL build, document the build flags |

## 7. Rejected research sources

| Source | Problem |
|---|---|
| OpenHub (Ohloh) | API status unknown `[U]`; do not build on it |
| Lobsters JSON | Undocumented, no support promise `[C]`; read only, low rate |
| Reddit bulk access | Approval and pricing required; terms restrict retention `[V]` |
| Sites with no API and crawling restrictions | Not collected; robots and terms respected |

## 8. The "popular but wrong" list

`[A]` Tools that are widely recommended and still a poor fit here:

1. **LangChain/LangGraph for everything.** Excellent library, wrong ownership model for
   approval-gated output.
2. **Qdrant in a desktop app.** A server where a file would do.
3. **PyMuPDF because it is fast.** AGPL is a product-level constraint, not a detail.
4. **Marker because the output looks best.** Licence blocks it.
5. **A "skills marketplace" as a feature.** Unvetted third-party code with model access
   is the largest security risk in the product.

## 9. Reopening rule

A rejected project can return if: the licence changed, the project was revived, our
constraint changed, or a new version removes the blocker. The register records the
reopening and the new date. Hype is not a reason.

## 10. Open questions

| ID | Question |
|---|---|
| Q-070 | Who signs off on the MinerU licence conditions? |
| Q-091 | Do we accept a GPL CLI (Pandoc) invoked as a separate process? |
