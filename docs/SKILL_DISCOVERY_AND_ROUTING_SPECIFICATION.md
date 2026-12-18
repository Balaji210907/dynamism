# Skill Discovery and Routing Specification

Status: **specified**, no code. Extends [SKILLS_ARCHITECTURE.md](SKILLS_ARCHITECTURE.md).
Related: [READY_MADE_SKILLS_CATALOGUE.md](READY_MADE_SKILLS_CATALOGUE.md), PoC-03.

## 1. Problem

A user types "turn these three PDFs into a board deck". Fourteen skills could apply. The
system must pick one, explain why, and never override an explicit choice. It must also
work when the embedding model is missing.

## 2. Design rules

| ID | Rule |
|---|---|
| SR-01 | An explicit `@skill` invocation is never overridden |
| SR-02 | A suggestion and an activation are different states in the UI |
| SR-03 | Every selection returns a machine-readable reason |
| SR-04 | A skill whose inputs are incompatible is not activated |
| SR-05 | A skill without permission for the requested operation is not activated |
| SR-06 | Conflicting skills are surfaced, not silently resolved |
| SR-07 | Routing runs locally with no network |
| SR-08 | A deterministic fallback exists when embeddings are unavailable |
| SR-09 | The router never calls a model to choose a skill unless explicitly allowed |

## 3. Pipeline

```mermaid
flowchart TD
    Q["User request"] --> E{"Explicit @skill?"}
    E -->|yes| V["Validate ID, inputs, permission"]
    E -->|no| ID["Exact ID and alias match"]
    ID --> K["Keyword and metadata filter"]
    K --> B["BM25 over name, description, tags"]
    B --> EM["Embedding similarity<br/>query vs skill description"]
    EM --> F["Reciprocal rank fusion"]
    F --> RR{"Candidate count > 20?"}
    RR -->|yes| R["Optional reranker"]
    RR -->|no| C["Capability and input compatibility"]
    R --> C
    C --> P["Permission and policy check"]
    P --> S["Select + reason record"]
    V --> S
    S --> U{"Ambiguous or conflicting?"}
    U -->|yes| ASK["Ask the user, show top 3 with reasons"]
    U -->|no| RUN["Activate"]
```

## 4. Stage detail

| Stage | Method | Cost | Determinism |
|---|---|---|---|
| 1. Explicit | Parse `@skill-id` and aliases | none | exact |
| 2. Exact match | Skill ID equality | none | exact |
| 3. Alias | Curated alias table | none | exact |
| 4. Metadata filter | Category, input types, output format | none | exact |
| 5. BM25 | SQLite FTS5 over name, description, tags, examples | low | deterministic |
| 6. Embedding | Cosine similarity against skill descriptions | medium | stable per model version |
| 7. Fusion | Reciprocal rank fusion, k = 60 | none | deterministic |
| 8. Rerank | Cross-encoder on top 20 | high | stable per model |
| 9. Compatibility | Input schema, required capabilities | none | exact |
| 10. Permission | Requested operations vs manifest | none | exact |
| 11. Select | Threshold plus margin rule | none | deterministic |

### Fusion

`score(d) = Σ_i w_i / (k + rank_i(d))`, with k = 60, `w_exact` = 3, `w_bm25` = 1,
`w_embed` = 1. Explicit invocation bypasses the formula. The weights are configuration,
not code, and every change is versioned with the routing config `[SR-10]`.

### Selection rule

- Accept the top skill if `score_top ≥ 0.030` and `score_top / score_second ≥ 1.15`.
- If the margin is smaller, show the top three with reasons and ask.
- If the top score is below the threshold, offer categories rather than a wrong skill.

These numbers are a starting hypothesis, not a measured optimum; PoC-03 replaces them.

## 5. Reason record

```json
{
  "selected": "skl_01J9...",
  "method": "hybrid_rrf",
  "signals": {"exact_id": false, "bm25_rank": 1, "embed_rank": 2,
              "bm25_score": 0.71, "cosine": 0.64, "fused": 0.041},
  "rejected": [{"id": "skl_01J8...", "reason": "input_incompatible"}],
  "conflicts": [],
  "fallback_used": false,
  "router_version": "routing-2026.12.1"
}
```

The reason record is stored with the task and shown in the UI as one sentence:
"Selected **Board deck builder** because it accepts PDF input and matches 'board deck'
closely; **Report writer** was rejected because it does not produce slides."

## 6. Conflict handling

| Conflict | Detection | Behaviour |
|---|---|---|
| Two skills write the same deliverable | Declared output type | Ask which one |
| A skill needs a model not installed | Required model field | Queue or offer the base skill |
| A skill needs network but the task is offline | Permission field | Refuse, explain |
| Explicit choice blocked by permission | Manifest check | Refuse with the exact missing permission |
| Two skills claim the same alias | Registry validation | Registry load fails loudly |

`[SR-11]` A registry with a duplicate alias or ID must fail to load. Silent precedence is
forbidden.

## 7. Deterministic fallback

When the embedding model cannot load:

1. BM25 plus metadata filter only.
2. Recency and exact-match boosts still apply.
3. The reason record sets `fallback_used: true`.
4. The UI shows that semantic matching is off.

No query fails because a model is missing `[SR-08]`.

## 8. Why not a model-based router

`[A]` Asking a small model "which skill fits?" is flexible but non-deterministic,
explainable only in prose, and adds latency. Research on structured routing does not show
a reliable advantage at our catalogue size (tens of skills, not thousands) `[U]`. We keep
the option behind a flag and measure it in PoC-03.

## 9. Evaluation plan

See PoC-03. Metrics: recall@1, MRR, wrong-skill rate, latency, and the share of explicit
invocations honoured (must be 100%).

## 10. Changes to the existing skills document

- Manifest gains `aliases`, `input_types`, `output_types`, `embedding_text`.
- Registry gains a `routing_config_version`.
- `SKILLS_ARCHITECTURE.md` activation modes (AUTO, MANUAL, EXPLICIT) map to: AUTO uses
  this pipeline, MANUAL shows candidates, EXPLICIT bypasses ranking but not permission.

## 11. Open questions

| ID | Question |
|---|---|
| Q-107 | Do we index skill examples in BM25, or descriptions only? |
| Q-108 | Is a reranker worth the memory for a catalogue under 100 skills? |
| Q-109 | Should the router be allowed to combine two skills in one task? |
