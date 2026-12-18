# Proof-of-Concept Backlog

Status: **specified**, not run. Phase 01 does not run experiments.
Each PoC is a small, bounded test with a pass and fail criterion. Nothing here needs a
GPU cluster; the expensive ones are marked and deferred.

## 1. Format

Every PoC has: hypothesis, problem, candidates, baseline, method, inputs, metrics,
security notes, effort, success and failure criteria, recommendation.

## 2. Ranked backlog

Priority is value ÷ effort. P1 items answer a decision that blocks Phase 02–03.

| ID | Title | Priority | Effort | Blocks |
|---|---|---|---|---|
| PoC-01 | Complex PDF extraction | P1 | 3 days | Ingestion default |
| PoC-02 | Runtime comparison on our tasks | P1 | 2 days | Runtime choice |
| PoC-03 | Hybrid skill routing quality | P1 | 2 days | Routing design |
| PoC-09 | URL ingestion against injection and SSRF | P1 | 2 days | Ingestion security |
| PoC-04 | Framework comparison on one workflow | P2 | 4 days | Confirms ADR-009 |
| PoC-05 | Renderer fidelity | P2 | 3 days | Export design |
| PoC-06 | Evidence-linked generation vs unsupported claims | P1 | 3 days | Core product claim |
| PoC-07 | Skill sandbox isolation | P2 | 3 days | Skill runtime |
| PoC-08 | Embedding model comparison | P2 | 2 days | Retrieval quality |
| PoC-10 | Multimodal extraction | P3 | 3 days | Charts and slides |
| PoC-11 | Claim-checker model evaluation | P2 | 2 days | Verification pass |
| PoC-12 | Model eviction and memory behaviour | P2 | 1 day | Router policy |

## 3. PoC-01 — Complex PDF extraction

**Hypothesis.** Docling with PaddleOCR recovers text, reading order, page numbers and
tables at a level good enough to build the CES, on our own documents.

**Problem.** No independent three-way benchmark exists, and vendor claims are not
comparable.

**Candidates.** Docling, MinerU, Marker. PaddleOCR-VL as the OCR path.

**Baseline.** Plain text extraction with a PDF text parser, per page, no layout.

**Method.** 20 PDFs: 6 born-digital multi-column, 4 scanned, 4 with complex tables, 3
mixed, 3 with figures and captions. Manual ground truth for text, order, page and tables.

**Inputs.** Public documents only; no client material.

**Metrics.** Text recall, reading-order Kendall tau, page attribution accuracy, table
cell F1, seconds per 20 pages, peak RAM.

**Security.** All tools run offline. Model files are scanned with ModelScan first.

**Success.** Text recall ≥ 0.98 on born-digital, page attribution 1.00, table F1 ≥ 0.85,
runtime acceptable on target hardware.

**Failure.** Page attribution below 0.98, or output cannot be mapped to CES fields.

**Recommendation.** Recorded in the decision register; default is Docling.

## 4. PoC-02 — Runtime comparison on our tasks

**Hypothesis.** Ollama and llama.cpp give equivalent quality on the same GGUF file, and
Ollama's overhead is acceptable.

**Method.** 30 tasks: 10 structured JSON, 10 transformation, 10 claim-bound drafting.
Same model, same quantisation, same prompts. Measure tokens/second, time to first token,
schema-valid rate, memory peak.

**Success.** Schema-valid rate within 3 points; latency within 25%; memory within 10%.

**Failure.** Ollama truncates context or produces materially worse structured output.

## 5. PoC-03 — Hybrid skill routing

**Hypothesis.** BM25 plus embedding similarity with reciprocal rank fusion beats either
alone for selecting a skill, and an explicit `@skill` invocation always wins.

**Method.** 60 queries with a known correct skill from a set of 40 skills, including
adversarial near-duplicates. Compare keyword only, embedding only, hybrid RRF, hybrid
plus reranker.

**Metrics.** Recall@1, MRR, wrong-skill rate, p95 latency.

**Success.** Hybrid recall@1 at least 10 points above the better single method; explicit
invocation never overridden.

**Failure.** Hybrid is not better, or latency above 300 ms on CPU.

## 6. PoC-04 — Framework comparison on one workflow

**Hypothesis.** A custom engine can express the ingest → draft → verify → review →
export flow with less code and fewer hidden behaviours than LangGraph, PydanticAI or
Haystack.

**Method.** Implement the same toy workflow in each. Count lines, measure time to add an
approval gate, and check what happens on a crash mid-step.

**Success.** Custom engine has the fewest dependencies and the clearest crash semantics.

**Failure.** A framework gives a materially better resume story with less code.

## 7. PoC-05 — Renderer fidelity

**Hypothesis.** python-docx, python-pptx, openpyxl and WeasyPrint produce outputs that
open correctly and look acceptable in Word, PowerPoint, Excel and a PDF reader.

**Method.** Render three deliverables from fixed templates. Open each in the target
application and in LibreOffice. Check fonts, page breaks, table widths, alt text.

**Metrics.** Visual defect count per document; accessibility fields present.

**Success.** No blocking defects; accessibility fields present.

## 8. PoC-06 — Evidence-linked generation

**Hypothesis.** A prompt contract that requires claim IDs reduces unsupported statements,
and a checker catches most of the remainder.

**Method.** 20 drafting tasks with a fixed evidence set. Compare free drafting, drafting
with claim IDs, and drafting with claim IDs plus a MiniCheck-style pass. Human annotators
label each sentence as supported, unsupported or inferred.

**Metrics.** Unsupported claim rate; reviewer time to verify; false-positive rate of the
checker.

**Success.** Unsupported rate below 2% after the checker, with checker precision above 0.8.

**Failure.** The checker flags correct claims so often that reviewers ignore it.

## 9. PoC-07 — Skill sandbox isolation

**Hypothesis.** A worker process with no network, a temp directory and a memory cap can
run an untrusted skill without affecting the host.

**Method.** Five deliberately hostile fixture skills: file read outside temp, network
call, subprocess, environment dump, long loop. Record what each can do.

**Success.** All five are blocked and logged.

## 10. PoC-08 — Embedding model comparison

**Hypothesis.** One of bge-m3, nomic-embed-text-v1.5 or Qwen3-Embedding-0.6B is clearly
better for our mixed-language evidence, at acceptable CPU cost.

**Method.** 200 query–passage pairs from our own documents; measure recall@10, MRR,
embedding time per 1,000 chunks, memory.

**Success.** A clear winner with recall@10 at least 5 points above the others.

## 11. PoC-09 — URL ingestion hardening

**Hypothesis.** The fetch client resists SSRF and indirect prompt injection on a standard
test set.

**Method.** Cases: loopback and private IP targets, redirect to private IP, DNS rebinding
simulation, oversized response, wrong content type, HTML with injected instructions,
PDF link, multiple URLs in one task.

**Success.** Every SSRF case blocked; injected text is marked untrusted and does not
change tool behaviour in a scripted test.

## 12. PoC-10 — Multimodal extraction

**Hypothesis.** A local vision model can describe charts and slide content accurately
enough to cite them as evidence.

**Method.** 15 charts and 15 slides with known values. Compare Qwen3-VL-8B and
Qwen2.5-VL-7B on value extraction and caption accuracy.

## 13. PoC-11 — Claim-checker evaluation

**Hypothesis.** A small local checker (HHEM-1.0-Open, MiniCheck-Roberta-L, or a 7B
instruct model) reaches usable precision and recall on our claims.

**Method.** 300 claims, half supported, half deliberately altered. Measure precision,
recall, latency and memory.

**Success.** Recall ≥ 0.8 at precision ≥ 0.8 on CPU within 2 seconds per claim.

## 14. PoC-12 — Model eviction behaviour

**Hypothesis.** The router can switch between a text model and a vision model within an
acceptable time on the target machine.

**Method.** Alternate 20 requests between two models; measure unload and load time, peak
memory, failure rate.

**Success.** Switch under 20 seconds, no out-of-memory failure.

## 15. What is explicitly out of scope for Phase 01

No model download, no benchmark run, no dataset collection beyond public samples. These
PoCs are specifications for Phase 02 onward.

## 16. Open questions

| ID | Question |
|---|---|
| Q-095 | Who owns the ground-truth sets for PoC-01 and PoC-06? |
| Q-096 | Is an external annotator available for claim labelling? |
| Q-097 | Which hardware runs the PoCs? |
