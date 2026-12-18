# DYNAMISM — Competitive Performance Analysis

| Field | Value |
|---|---|
| Document | COMPETITIVE_PERFORMANCE_ANALYSIS.md |
| Version | 1.0.0 (Phase 01) |
| Status | Research only — no comparative test has been run |
| Owner | Product + Performance |

---

## 1. What this document is

A map of who DYNAMISM is actually compared with, on which axis, and what public evidence
exists. It does **not** claim that DYNAMISM beats anyone. Phase 01 runs no benchmark and
installs no model.

Every external number below is attributed and dated. Vendor-published numbers are marked
`[V]` and are not treated as neutral. Unverified items are marked `[?]`.

---

## 2. Competitor categories

| Category | Examples | Overlap with DYNAMISM | Real competitor? |
|---|---|---|---|
| AI presentation generation | Gamma, Beautiful.ai, Plus AI, SlidesAI, Presentations.AI | Deck output only | Partial: speed and quality of decks |
| AI research and report assistants | NotebookLM, Elicit, Consensus, SciSpace, Perplexity | Source-grounded reports | Partial: research output, but cloud |
| Document intelligence | Adobe Acrobat AI Assistant, Unstructured, Docling-based tools, ChatDOC, Humata | PDF understanding and conversion | Partial: extraction and summarisation |
| Local-first AI assistants | Open WebUI, AnythingLLM, LM Studio, Jan, Msty, GPT4All | Local inference and chat | Partial: local chat, not transformation |
| Workflow and agent platforms | Dify, n8n, Flowise | Orchestration and output | Low: builder tools, not a workspace |
| Office suites with AI | Microsoft 365 Copilot, Google Workspace | Document output | Low: different model, cloud |

**Verdict:** there is no single product that does mixed-input, evidence-grounded,
audience-filtered, local transformation with human review. The comparison is therefore
always **per axis**, never "DYNAMISM versus X overall".

A side note that matters: Tome, often cited in presentation-tool comparisons, sunset its
slides product on 2025-04-30 and moved to a CRM product `[V]`. Any 2025+ list that ranks
Tome as a live deck tool is stale. This is exactly the kind of fact a benchmark report
must check before it starts.

---

## 3. What public evidence exists

| Claim | Number | Source type | Date | Use |
|---|---|---|---|---|
| Docling extraction speed | 0.79 s/page median on x86 CPU, 0.32 s/page on Apple M3 Max, 0.114 s/page on an NVIDIA L4 | Author benchmark in the technical report | 2024–2025 | Extraction baseline expectation `[V]` |
| Docling option effect | OCR off saves 50–60 %, table structure off 16–24 % | Same report | — | Extraction tuning `[V]` |
| PyMuPDF text extraction | ~1–8 ms/page single core in several independent tests | Third-party benchmarks | 2026 | Text-layer fast path |
| LibreOffice PPTX to PDF | ~1.04 s per slide in one published test | Vendor-adjacent blog | 2026-11 | Render cost expectation `[V]` |
| LibreOffice DOCX batch | 0.77 s/file one call per file; 3.5 s for 50 files in one batched call | Self-measured blog | 2026-11 | Batch rendering rule |
| PptxGenJS build | 50 slides in 111 ms | Competitor's benchmark | 2026-11 | Build is not the bottleneck `[V]` |
| Typst PDF | 0.3 ms/page at 500 pages on a laptop | Typesetting vendor benchmark | 2026-02 | Alternative PDF path `[V]` |
| n8n throughput | "up to 220 workflow executions per second on a single instance" | Vendor docs | 2026 | Workflow scale reference `[V]` |
| Consensus latency | 8.7 s median versus 74.8 s and 102.8 s for two LLM research modes on 100 queries | Vendor-run, method disclosed | 2026-08 | Research-assistant latency reference `[V]` |
| LM Studio speculative decoding | 29.65 to 50.91 tok/s on Llama-3.1-8B, M3 Pro | Vendor blog | 2025 | Speedup is real but hardware-specific `[V]` |
| Engine comparison | llama.cpp, llamafile, LM Studio and Ollama cluster within about 3 % on the same Apple hardware | Independent benchmark | 2026-09 | Engine choice matters less than model and quant |
| Presentation quality | Gamma 89.7, Claude 89.6, ChatGPT 88.5 on a 400-request blind panel; Gamma fastest to a presentable deck at 6.8 min average | Single publisher, detailed method | 2026-11 | Quality axis reference `[?]` |
| Slide benchmarks are weak | LLM-as-judge correlates only about 0.57 with humans on slide quality | Peer-reviewed | 2026 | Do not trust judge-only comparisons |

Two negative findings are as important as the numbers:

1. **No cross-category benchmark exists.** Nothing compares Docling, Unstructured and
   Adobe on the same corpus with wall-clock timing.
2. **Nearly every head-to-head in this space is published by a participant.** Treat all
   of them as claims until reproduced.

---

## 4. Comparison axes

| Axis | DYNAMISM position | Fair comparator |
|---|---|---|
| Deployment | Local, offline, one machine | Local tools; cloud tools compared separately with network stated |
| Input mix | URL, file, prompt in one task | Nothing comparable found |
| Evidence | Claim-to-source binding with verification report | Research assistants partially |
| Audience filtering | Deterministic projection before generation | Nothing comparable found |
| Human review | Mandatory gate before export | Office suites partially |
| Output breadth | 170 definitions, one pipeline | Deck tools narrow, suites broad |
| Speed | Not yet measured | Measure per workload, per hardware |
| Cost | No per-token billing, hardware only | Cloud subscription comparison only |
| Privacy | No content leaves the machine | Local tools only |

Axes where DYNAMISM is deliberately **slower**: breadth of output polish, template
variety, image generation quality, and cloud-scale model quality. These are real
trade-offs of a local, review-gated product and must be stated, not hidden.

---

## 5. What a fair comparison looks like

| Requirement | Rule |
|---|---|
| Same workload | W01–W10 from [PERFORMANCE_BENCHMARKING_METHODOLOGY.md](PERFORMANCE_BENCHMARKING_METHODOLOGY.md) |
| Same hardware where possible | For local tools, the same machine |
| Cloud stated | Plan, region, date, network conditions |
| Model stated | For local tools, the exact checkpoint and quantisation |
| Output parity | Same deliverable definition and constraints |
| Quality parity | Same rubric, same raters |
| Time measured to an editable file | Not to first paint, not to a screenshot |
| Credits recorded | Cloud consumption per deliverable is part of the result |

A comparison that meets fewer than six of these is anecdotal and is labelled as such.

---

## 6. Claims we may make, and when

| Claim | Allowed when |
|---|---|
| "Faster than our previous version on workload W05" | Two runs, same machine, same inputs, same quality bar |
| "Faster than X on this machine for W05" | Both ran locally with a stated model, 5 runs each |
| "Lower peak memory than X on W09" | Measured, same document set |
| "Better evidence coverage than X on W10" | Human-labelled answer key, two raters |
| "The fastest local document workspace" | Never, without a published cross-tool study we did not run |

R-028: a competitive claim in product copy requires a released benchmark report with raw
data, or it does not ship.

---

## 7. Competitive risks

| Risk | Effect | Response |
|---|---|---|
| A cloud tool is much faster because it uses a larger model | Users compare wall-clock and see DYNAMISM lose | State the trade-off in the UI; compare on quality and privacy |
| A deck tool produces prettier slides | Perceived quality gap | Invest in templates and layout; do not claim parity |
| Local hardware is weak | Slow first run | Hardware profile, honest estimates, small-model tiers |
| A competitor adds local mode | Differentiation erodes | Compete on evidence and review, not only privacy |
| Benchmarks are gamed by vendors | Market confusion | Publish method and raw data |

---

## 8. Research limits

1. Pricing pages change; several were rate-limited during research and are marked `[?]`.
2. Cloud latency depends on region and time of day. One measurement is not a property.
3. Several comparisons come from vendors selling an alternative. They are cited as
   claims, never as evidence about DYNAMISM.
4. No independent study of in-product assistant navigation quality was found.
5. This is a targeted survey, not a census.

---

## 9. Open questions

| ID | Question |
|---|---|
| Q-156 | Which three competitors do we benchmark against first, and on which workloads? |
| Q-157 | Do we publish a public benchmark page, or keep results internal? |
| Q-158 | Is a "local mode" comparison with LM Studio or AnythingLLM meaningful, given different scope? |
