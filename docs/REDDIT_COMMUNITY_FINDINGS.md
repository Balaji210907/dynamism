# Reddit Community Findings

Status: **research**, checked 2026-12-13.
Evidence class: `[C]` community report. These are practitioner experiences, not
measurements we reproduced. Every entry keeps its URL and date so a reader can judge it.

## 1. How these findings are used

`[A]` Reddit is useful for three things: failure modes that vendors do not document,
workarounds that actually shipped, and comparisons made by people with the same hardware
class we target. It is not useful for licence facts or security guarantees. No Reddit
claim in this document overrides a primary source.

## 2. Ollama's default context window is a trap

- Thread: r/LocalLLaMA, "Lesson learned: Ollama's per-request context window was a trap.
  Switching to llama.cpp made my local D&D-style AI RPG up to 13× faster", 2026-11-25 `[C]`
  https://www.reddit.com/r/LocalLLaMA/comments/1y5d3lb/
- Reported: per-request context changes caused reloads costing about 2.7 s each, and
  time-to-first-word improved 1.3×–13× after switching to llama-server on the same models.
  Answer quality was unchanged (566/567 vs 567/567 on the author's suite).
- Corroboration: r/ollama benchmark on a 3090, 2026-11-21, reports Ollama used the least
  GPU memory and never failed, but was slowest with concurrent users and had a ~1.5 minute
  first answer because it loads the model on first request `[C]`
  https://www.reddit.com/r/ollama/comments/1y1vt03/
- Effect on DYNAMISM: reinforces MR-13 (explicit context per request) and MR-18 (queue,
  do not fail). It also argues for a warm-up call after model load, so the first user
  request does not pay the load cost `[A]`.

## 3. Ollama versus llama.cpp throughput

- r/LocalLLM, "Ollama vs llama.cpp vs vLLM on a 16GB RTX 5070 Ti", 2026-08-13 `[C]`
  https://www.reddit.com/r/LocalLLM/comments/1vn2kbv/
  Reported: Ollama 36% slower decode than llama.cpp on a snug-fit model (166 vs 226 t/s);
  vLLM best with 8 concurrent clients.
- r/LocalLLaMA, "Ollama vs Llama.cpp on 2x3090 and M3Max using qwen3-30b", `[C]`
  https://www.reddit.com/r/LocalLLaMA/comments/1kgxhdt/
  Reported: differences of a few percent on large GPUs, much smaller than the wrapper
  penalty seen on smaller cards.
- r/LocalLLaMA, "llama.cpp vs Ollama: ~70% higher code generation", `[C]`
  https://www.reddit.com/r/LocalLLaMA/comments/1q64f26/
- Assessment `[A]`: the gap depends on hardware and model fit. On a memory-constrained
  desktop the wrapper cost matters; on a large GPU it does not. Both runtimes must be
  supported, and PoC-02 measures this on the target machine rather than trusting a thread.

## 4. Where Ollama wins

- Same r/ollama thread, 2026-11-21 `[C]`: least GPU memory, no failures under concurrent
  load (it queues), and it holds a long context well.
- r/LocalLLaMA, 2026 thread on single-user workloads `[C]`
  https://www.reddit.com/r/LocalLLaMA/comments/1qwwint/
  Reported: for one user who swaps models, Ollama gave up little, and vLLM held 94% of
  the card, leaving no room for speech or embedding models.
- Effect on DYNAMISM: this is exactly our profile, one user with several small models.
  It supports Ollama as the default and vLLM as rejected.

## 5. Agent framework complaints

| Thread | Date | Reported problem |
|---|---|---|
| r/LangChain, "How do you actually debug complex LangGraph agents in production?" https://www.reddit.com/r/LangChain/comments/1p6rna2/ | 2025-11-25 `[C]` | Debugging conditional edges and mutating state; no way to pause and inspect |
| r/LangChain, "We tested LangGraph against 8 other frameworks in 2026" https://www.reddit.com/r/LangChain/comments/1v4di42/ | 2026-07-23 `[C]` | LangGraph strongest on state and checkpointing, but a "complexity tax" for simple flows |
| r/LangChain, "Agent built with LangGraph ran unattended overnight... redid two completed nodes" https://www.reddit.com/r/LangChain/comments/1wzk7ou/ | 2026 `[C]` | Duplicate execution with no logged retry; correct output overwritten |
| r/AI_Agents, "CrewAI vs LangGraph" https://www.reddit.com/r/AI_Agents/comments/1q567hp/ | 2026 `[C]` | CrewAI opaque at the agent-to-model boundary; hard to see prompts in production |
| r/AI_Agents, "AI agent frameworks are great. Production is where they all fall apart" https://www.reddit.com/r/AI_Agents/comments/1suv2he/ | 2026-04-24 `[C]` | Restart mid-run leaves side effects with no agent to finish |
| r/AgentsOfAI, "Is there any framework that's deterministic..." https://www.reddit.com/r/AgentsOfAI/comments/1p8xp59/ | 2026 `[C]` | Lost state, silent breaks, memory growth |

`[A]` Three recurring lessons, all already in the Phase 01 design:

1. **Duplicate execution is a real failure mode**, not a theoretical one. Steps must be
   idempotent or keyed by content hash. This matches LlamaIndex's documented
   at-least-once resume.
2. **Observability must be ours.** A framework's tracing service is not an audit trail.
3. **A simpler explicit flow is easier to debug** than an agent graph, which supports
   ADR-009.

## 6. Document parsing experiences

| Thread | Date | Reported |
|---|---|---|
| r/Rag, "Docling, Marker, MinerU, PyMuPDF4LLM and MarkItDown on the same 5 PDFs" https://www.reddit.com/r/Rag/comments/1xtpl7t/ | 2026-11-11 `[C]` | Docling best tables but slowest on a 60-page report (~4 min); Marker ~80 s; MinerU ~60 s; PyMuPDF4LLM fast but no OCR by default |
| r/Rag, "Best PDF Parser for Multi-Column Research Papers" https://www.reddit.com/r/Rag/comments/1rxzdtq/ | 2026-03-19 `[C]` | Column merge errors are the common failure; replies favour Docling and Marker for two-column layouts |
| r/LocalLLaMA, "MinerU, Granite-Docling, and PaddleOCR-VL on 12 PDF capabilities" https://www.reddit.com/r/LocalLLaMA/comments/1vecxhw/ | 2026-08-03 `[C]` | Granite-Docling gives clean Markdown-native tables; MinerU reads charts into tables and describes images (marked generated) |
| r/LocalLLaMA, "Docling vs Liteparse vs MinerU vs Unstructured for on-prem" https://www.reddit.com/r/LocalLLaMA/comments/1udha01/ | 2026-06-23 `[C]` | Docling best on complex layout but slow; MinerU handled French documents well; CPU-only is a real constraint |
| r/LocalLLaMA, "PaddleOCR-VL 1.5 vs Marker vs PP-StructureV3" https://www.reddit.com/r/LocalLLaMA/comments/1ralqm0/ | 2026-02-21 `[C]` | PP-StructureV3 lightweight fastest (~1.7 s/page on A10G); PaddleOCR-VL slowest |

`[A]` Pattern: Docling is chosen for structure, then people complain about CPU speed. That
is our trade-off too, and it argues for a page-level cache and background processing, not
for a different default.

## 7. What Reddit got wrong or could not settle

- No thread agreed on a single winner; results depend on document type.
- Most speed claims are GPU-only; CPU-only experiences are sparse and negative.
- Nobody published a licence analysis. Community enthusiasm ignores licence traps,
  which is exactly why [OPEN_SOURCE_LICENCE_AUDIT.md](OPEN_SOURCE_LICENCE_AUDIT.md) exists.
- Benchmark threads are self-selected and often promotional; several link to a vendor blog.

## 8. Method limits

- Threads were read on 2026-12-13; votes and comments change.
- We did not verify the hardware or the test sets of any thread.
- Reddit's terms restrict bulk collection, so no automated monitoring is designed here;
  see [RESEARCH_AUTOMATION_AND_API_FEASIBILITY.md](RESEARCH_AUTOMATION_AND_API_FEASIBILITY.md).

## 9. Actionable outcomes

| Finding | Change made |
|---|---|
| Ollama context reload cost | MR-13, MR-17, warm-up rule |
| Duplicate node execution | Idempotence requirement in the workflow engine |
| CrewAI opacity | Confirms ADR-009 rejection |
| Docling slow on long reports | Page-level cache, progress UI, PoC-01 runtime metric |
| PP-StructureV3 speed | OCR path option recorded in PoC-01 |

## 10. Open questions

| ID | Question |
|---|---|
| Q-100 | Do we add PP-StructureV3 as a third OCR candidate? |
| Q-101 | Is a warm-up request acceptable at start-up, or does it slow the first launch? |
