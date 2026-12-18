# DYNAMISM — Chatbot Knowledge and RAG Specification

| Field | Value |
|---|---|
| Document | CHATBOT_KNOWLEDGE_AND_RAG_SPECIFICATION.md |
| Version | 1.0.0 (Phase 01) |
| Status | Specified — no index exists |
| Owner | Architecture + Product |

---

## 1. Why retrieval, not training

A fixed prompt or a fine-tuned model goes stale on the first feature change, and it
cannot cite. The assistant therefore answers from a **versioned local index** of the
product's own documents and registries.

R-018: a product claim in an assistant answer must come from a retrieved passage or from
the feature registry. Model memory is not a source.

---

## 2. Corpus

| Source | Path | Chunk unit | Authority |
|---|---|---|---|
| Product documents | `docs/*.md` | Section (H2/H3) | Normative |
| Feature registry | `catalog/features.yaml` | One feature | Normative for state |
| Navigation registry | `catalog/ui/routes.yaml` | One route | Normative for routes |
| Action registry | `catalog/ui/actions.yaml` | One action | Normative for actions |
| Agent registry | `agents/*/manifest.yaml` | One agent | Normative |
| Skill registry | `skills/*/manifest.yaml` | One skill | Normative |
| Model registry | `models/registry.yaml` | One model | Normative |
| Error catalogue | `catalog/errors.yaml` | One error code | Normative |
| Release notes | `docs/releases/*.md` | Version | Descriptive |

Excluded: source documents, deliverables, review comments, audit rows, conversation
history. Those are **user context**, not product knowledge. Mixing them would leak
content across projects.

---

## 3. Chunking

| Rule | Value |
|---|---|
| Unit | One heading section, split at 1,200 tokens with 120-token overlap |
| Minimum | 40 tokens; smaller sections merge with the next sibling |
| Prefix | `doc_id > H2 > H3` prepended to the chunk text |
| Tables | Kept whole; a table longer than 600 tokens splits by row groups with the header repeated |
| Code blocks | Kept whole, never split mid-block |
| Stable ID | `knc_` ULID plus `content_hash`; re-chunking yields new IDs, old ones tombstoned |

Each chunk stores: `doc_id`, `doc_version`, `section_path`, `text`, `content_hash`,
`phase_availability`, `feature_state_ref`, `embedding`, `updated_at`.

`phase_availability` lets the retriever filter to "what works in the installed build".

---

## 4. Retrieval pipeline

```mermaid
flowchart LR
    Q["User question"] --> N["Normalise and expand<br/>synonyms from the alias table"]
    N --> F["FTS5 BM25<br/>top 40"]
    N --> V["sqlite-vec cosine<br/>top 40"]
    F --> RRF["Reciprocal rank fusion<br/>k = 60"]
    V --> RRF
    RRF --> FIL["Filters<br/>phase, feature state,<br/>user permission"]
    FIL --> RR["Optional rerank<br/>cross-encoder, top 20"]
    RR --> B["Budget packing<br/>8 passages, 3,500 tokens"]
    B --> A["Answer with citations"]
```

| Stage | Rule | Rationale |
|---|---|---|
| Query expansion | Alias table only, no model-generated expansion by default | Deterministic and cheap |
| BM25 | Always on | Works with no embedding model, and is the fallback |
| Vector | `sqlite-vec`, brute force, pinned version | ADR-023, one file, no service |
| Fusion | RRF with `k = 60` | No score calibration needed between retrievers |
| Rerank | Off by default; enable only if measured gain on the product set | Small rerankers can reduce quality |
| Diversification | At most 2 chunks per document, then fill | Prevent one long document from dominating |
| Budget | 8 passages, 3,500 tokens | Leaves room for the state table and the question |

Measured context from the research: hybrid retrieval with BM25 plus dense and a fused
rank is a documented strong baseline; a good cross-encoder buys roughly 3–5 nDCG points
at modest cost, and a weak one can lose. Sources:
[ACADEMIC_RESEARCH_AND_TECHNIQUES.md](ACADEMIC_RESEARCH_AND_TECHNIQUES.md).

---

## 5. Embeddings

| Option | Dim | Licence | Role |
|---|---|---|---|
| `bge-m3` | 1024 | MIT | Default candidate: dense plus sparse, multilingual |
| `nomic-embed-text-v1.5` | 768, MRL to 256 | Apache-2.0 | English-only, CPU-cheap baseline |
| `Qwen3-Embedding-0.6B` | 1024, MRL | Apache-2.0 | Multilingual, longer context |
| `EmbeddingGemma-300m` | 768 | Gemma terms | Rejected for default: restrictive licence, 2k window |

Decision is deferred to PoC-08. Constraints now:

1. The embedding model is **resident** and is never evicted for a text model (MR-17).
2. Dimension and model ID are stored per chunk; a model change forces a full reindex.
3. Prefixes required by the model (for example `search_query:`) are applied by the
   index layer, never by the caller.
4. Indexing a full document set must not block the API: it runs as `EMBED` jobs.

---

## 6. Answer construction

The prompt is assembled in a fixed order, stable text first:

```text
[1] System rules (fixed, cached)
[2] Feature-state table for the features named in the retrieved passages
[3] Retrieved passages, each with doc_id, section, phase
[4] Conversation summary (if any)
[5] Last 6 turns, verbatim
[6] Current route and permission-filtered project context
[7] The user question
```

Rules:

- Passage text is marked as **quoted documentation**, never as instruction. This is the
  same provenance-marking rule as ADR-025.
- The answer must cite `doc_id §section` for each product claim. A sentence with no
  citation may only be tone, structure or a question.
- The model must choose one of the six feature states for any capability it mentions.
- If retrieval is empty, the model receives a `NO_CONTEXT` flag and must say it does not
  have the information.
- The context size is explicit (MR-13). Silent truncation is forbidden; an over-budget
  prompt drops the oldest turns first, then the lowest-ranked passages, and records what
  was dropped.

---

## 7. Knowledge synchronisation

```mermaid
flowchart TB
    CH["Doc or registry change"] --> HASH["Hash each file"]
    HASH -->|"unchanged"| DONE["No action"]
    HASH -->|"changed"| RECHUNK["Re-chunk that file only"]
    RECHUNK --> EMB["Embed changed chunks"]
    EMB --> TOMB["Tombstone removed chunks"]
    TOMB --> INV["Invalidate cached answers<br/>that cite changed chunks"]
    INV --> VER["Bump knowledge_version"]
    VER --> TEST["Run the product question set"]
```

| Rule | Detail |
|---|---|
| Granularity | Per file. A change to one document never reindexes all |
| Trigger | Build step and `dynamism index build`; never on a user request |
| Versioning | `knowledge_version` stored on each message that used the index |
| Staleness | An answer citing a tombstoned chunk is marked "based on an older version" |
| Atomicity | New chunks are written, then swapped in one transaction |
| Failure | Old index stays valid; the build reports failure and exits non-zero |

Cached answers: only deterministic answers (route lookups, feature-state facts) may be
cached. Generative answers are not cached across users, and never across projects.

---

## 8. Evaluation

| Metric | Method | Gate |
|---|---|---|
| Retrieval recall@8 | Labelled question-to-section pairs, 120 questions | ≥ 0.90 |
| Answer state-correctness | Human or rule check against the registry | ≥ 0.90 |
| Unsupported product claim | Manual review of every answer in the gate set | 0 |
| Abstention when absent | 20 questions with no answer in the docs | ≥ 0.90 say "not documented" |
| Citation correctness | Does the cited section contain the claim? | ≥ 0.95 |
| p95 retrieval latency | Local measurement | < 150 ms |

The design must expect abstention to be hard. Published evaluation reports that RAG
systems over-summarise instead of refusing when grounding is absent; the abstention set
exists because of that. Source: [ACADEMIC_RESEARCH_AND_TECHNIQUES.md](ACADEMIC_RESEARCH_AND_TECHNIQUES.md).

No number in this section is measured. All are targets.

---

## 9. Index storage

```text
knowledge_doc     id, path, doc_version, content_hash, indexed_at, indexed_by
knowledge_chunk   id, doc_id, section_path, text, content_hash, phase,
                  embedding (vec0), tombstoned_at
knowledge_fts     FTS5 virtual table over chunk text, porter tokenizer
knowledge_build   id, started_at, finished_at, files_changed, chunks_added,
                  chunks_removed, status, error_code, knowledge_version
```

Rebuild is always possible from files on disk. A corrupt index is deleted and rebuilt;
the assistant then runs in retrieval-only mode until the build completes.

---

## 10. Open questions

| ID | Question |
|---|---|
| Q-130 | Is a reranker worth the latency on laptop hardware, or does BM25 plus dense suffice? |
| Q-131 | Do we index design tokens and component names, or only prose? |
| Q-132 | Should the feature registry be the only source of state, with docs demoted to context? |
| Q-133 | What is the maximum index size we accept before switching to an ANN index? |
