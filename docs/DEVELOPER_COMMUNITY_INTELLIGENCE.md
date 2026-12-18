# Developer Community Intelligence

Status: **research**, checked 2026-12-13.
Scope: Hacker News, DEV Community, GitHub Issues and Discussions, Stack Overflow, project
forums. Reddit has its own document: [REDDIT_COMMUNITY_FINDINGS.md](REDDIT_COMMUNITY_FINDINGS.md).

## 1. Why this is separate from Reddit

`[A]` Hacker News and GitHub issues tend to contain different evidence: HN has
architecture arguments and failure post-mortems; GitHub issues contain reproducible bugs
and maintainer answers. Both are `[C]` class, but they answer different questions.

## 2. Framework evidence

### HN: framework versus plain code

- "Should I Use a Framework to Build an Agent? Code vs. LangGraph vs. Workflows",
  Hacker News item 41722243 `[C]` https://news.ycombinator.com/item?id=41722243
- Content: an Arize team reimplemented one agent in plain code, LangGraph and LlamaIndex
  Workflows, and concluded that framework abstractions add complexity for experienced
  developers, and that built-in parallelism complicates debugging. Code published in the
  Arize Phoenix repository `[C]`.
- Relevance: the comparison is small and vendor-adjacent, but it is a real implementation
  with traces, not an opinion. It supports keeping our own engine.

### GitHub: maintainer signals

- Microsoft's AutoGen repository shows an archive notice `[V]`.
- LlamaIndex documents at-least-once durable workflow resume `[V]`.
- LangGraph documents checkpointers and interrupts `[V]`.
- These primary sources outweigh any thread, which is why the framework comparison scores
  behaviour from documentation, not from comments.

## 3. Document tooling evidence

- DEV Community, "I benchmarked 8 PDF extractors on 27 documents from 1 to 487 pages",
  2026-10-16 `[C]`
  https://dev.to/harshith_raju/i-benchmarked-8-pdf-extractors-on-27-documents-from-1-to-487-pages-heres-what-broke-and-what-won-ca8
  Reported: Docling best on real-table structure (TEDS 0.83), MinerU second (0.80),
  Marker without OCR 0.74, pdfplumber 0.11. Tesseract 5 best OCR on clean scans; layout
  models discarded chart text (Docling recovered 3% of chart facts, EasyOCR 84%).
- GitHub, "parsing-benchmark-notes" `[C]` https://github.com/tmnestor/parsing-benchmark-notes
  Reported: on synthetic documents, a plain text layer had the lowest text edit distance
  and best reading-order score, while MinerU VLM had the best table TEDS. Lesson: a text
  layer plus a table model can beat an end-to-end model.
- These two are the closest thing to independent benchmarks found. Both are single-author
  and small-sample `[A]`.

### Consequence for ingestion design

`[A]` Three changes:

1. Do not discard the PDF text layer. Use it when present, and use layout models for
   structure, not for text recovery.
2. Keep a separate OCR pass for chart and figure text, because layout models drop it.
3. Evaluate table structure separately from text, because tools trade them off.

## 4. Local inference evidence

- Community benchmarks broadly agree that Ollama wraps llama.cpp and adds overhead that
  grows on memory-constrained hardware `[C]`.
- Ollama's own FAQ documents default context 4096, parallel request behaviour and KV cache
  multiplication `[V]`, which explains the reports rather than contradicting them.
- Consistency check `[A]`: when a community report and vendor documentation disagree on
  facts (not performance), we follow the documentation. On performance, only our own PoC
  counts.

## 5. Skill ecosystem evidence

- NVIDIA SkillSpector's repository reports that a large share of scanned skills contain
  vulnerabilities; SkillShield's documentation lists 13 of 31 malicious samples not
  covered `[C]`. Both are vendor claims about their own datasets.
- Several "skill marketplaces" list thousands of entries with no security review `[C]`.
- Relevance: unvetted skills are the largest new attack surface in agent products. Our
  quarantine process is a direct response.

## 6. Vector storage evidence

- Practitioner comparisons in 2026 converge on: sqlite-vec for tens of thousands of
  vectors in one file, LanceDB or Qdrant when the collection grows `[C]`.
- sqlite-vec is described as brute force with no ANN index in the released version `[C]`,
  consistent with its README `[V]`.
- Relevance: our corpus is documents per task, not millions of rows. Brute force is
  acceptable, and the storage layer must expose a swap point.

## 7. Recurring themes across communities

| Theme | Evidence | Design response |
|---|---|---|
| Frameworks hide the model boundary | CrewAI and LangGraph threads, HN Arize test `[C]` | Our own engine logs every prompt and response hash |
| Duplicate execution after crash | LangGraph thread, LlamaIndex docs `[C]`/`[V]` | Idempotent steps, content-hash keys |
| CPU-only is assumed and then painful | Docling and MinerU threads `[C]` | Hardware checklist before model choice |
| Licences are ignored in demos | Absence of discussion `[A]` | Licence audit and CI gate |
| "Local" often means "local API call" | vendor pages `[C]` | Gate G3 in the scorecard |
| Scanners give false confidence | ModelScan evaluation `[C]` | Combine scanners with allow-lists |

## 8. What we could not confirm

- No reproducible bug report was found for our exact OS and version combination, because
  we have not run anything `[U]`.
- Stack Overflow coverage of these 2026 tools is thin `[U]`.
- Discord communities were not read; they are not indexed and not citable `[U]`.

## 9. Rules for using community evidence

1. Never use a thread to override a licence or a security advisory.
2. Require two independent reports before a community claim changes a default.
3. Record the date, because threads age badly.
4. Prefer threads with numbers, logs or code over opinion.
5. Mark promotional threads: a benchmark that links to the author's product is marketing.

## 10. Open questions

| ID | Question |
|---|---|
| Q-102 | Do we run the DEV.to benchmark method ourselves as PoC-01 baseline? |
| Q-103 | Which GitHub repositories should the research pipeline watch for issue trends? |
