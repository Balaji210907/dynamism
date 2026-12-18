# Local AI Infrastructure Comparison

Status: **research**, checked 2026-12-13. Nothing installed, no model downloaded.
Related: [MODEL_ROUTER_SPECIFICATION.md](MODEL_ROUTER_SPECIFICATION.md), ADR-011.

## 1. Question

Which local inference stack lets one Windows 11 machine serve chat, structured output,
embeddings, OCR and speech, with no cloud call, and with a supervisor that can start,
stop and account for every model?

## 2. Runtimes

| Runtime | Licence | Windows 11 | CPU only | OpenAI API | Strength | Weakness | Decision |
|---|---|---|---|---|---|---|---|
| Ollama | MIT `[V]` | native, Win10 22H2+ `[V]` | yes `[V]` | `/v1` subset `[V]` | easiest, model library | default ctx 4096 `[V]`, own model store | ADOPT |
| llama.cpp | MIT `[V]` | official zips `[V]` | yes `[V]` | `/v1` incl. embeddings, rerank `[V]` | full control, no daemon | manual model and flag management | ADOPT (fallback) |
| vLLM | Apache-2.0 `[V]` | no `[V]` | limited `[V]` | yes `[V]` | throughput, batching | Linux/Docker, GPU first | REJECT |
| HF TGI | Apache-2.0 `[V]` | no `[V]` | no `[V]` | yes `[V]` | production serving | maintenance mode `[V]` | REJECT |
| Transformers | Apache-2.0 `[V]` | yes `[V]` | yes `[V]` | `transformers serve` `[V]` | every model, evaluation | slow, heavy per-process | LEARN FROM |
| LM Studio | proprietary app `[V]` | yes `[V]` | yes `[V]` | yes `[V]` | friendly GUI | cannot ship, licence limits use `[V]` | REJECT |
| TEI | Apache-2.0 `[V]` | Docker only `[V]` | yes `[V]` | embeddings `[V]` | fast embeddings | Linux service | REJECT |

## 3. Why Ollama first and llama.cpp second

- Ollama gives the Model Gateway one HTTP surface on loopback, model pull by name,
  and an OpenAI-compatible endpoint `[V]`. That is the smallest amount of code.
- llama.cpp gives a second runtime with the same GGUF files, useful when a model tag is
  missing or when we must control context and batching precisely `[V]`.
- Both are MIT `[V]`, so distribution is simple.
- The Model Gateway owns lifecycle either way: it starts the runtime, sets the context
  length explicitly, and health-checks it. It never lets an agent choose a model name
  (ADR-017).

```mermaid
flowchart LR
    A["Agent requests capability<br/>text.structured"] --> B["Model Gateway :8100"]
    B --> C["Router policy"]
    C --> D["Ollama :11434"]
    C --> E["llama.cpp server :8101"]
    C --> F["Embedding runner<br/>in-process"]
    D --> G["GGUF model store"]
    E --> G
    F --> H["bge-m3 / Qwen3-Embedding"]
```

## 4. The context-length trap

Ollama's default context is 4096 tokens and parallel requests multiply the KV cache
`[V]`. A 30-page evidence bundle silently truncates. Therefore:

- [MR-13] The Gateway always sends an explicit context size per request.
- [MR-14] A request whose prompt exceeds the window is rejected with a typed error, not
  truncated silently.
- [MR-15] The router records the chosen context size in the request log.

This is a concrete change to [MODEL_ROUTER_SPECIFICATION.md](MODEL_ROUTER_SPECIFICATION.md).

## 5. Quantisation

| Format | Runtime | Notes |
|---|---|---|
| GGUF (Q4_K_M, Q5_K_M, Q8_0) | Ollama, llama.cpp | default choice; quality loss at Q4 is real but acceptable for drafting `[A]` |
| AWQ, GPTQ, FP8 | vLLM, Transformers | not needed on a desktop |
| bitsandbytes 4/8-bit | Transformers | useful for evaluation only |

Rule: the same model must be pinned by digest, and the quantisation level is part of the
model identity in the registry `[R-006]`. Q4 and Q8 are different models for audit
purposes.

## 6. Hardware envelope (documented figures only)

| Model | Params | Documented requirement |
|---|---|---|
| Mistral Small 3.1 24B | 24B | "over 60 GB of GPU RAM" at bf16 `[V]` |
| whisper.cpp large | ~1.55B | about 3.9 GB RAM `[M]` |
| faster-whisper large-v2 | 1.55B | 4525 MB GPU fp16, 2926 MB int8 `[M]` |
| Qwen3-30B-A3B | 30.5B total, 3.3B active | no official RAM figure `[U]` |

`[A]` Everything else in this space is a community estimate. The
[HARDWARE_DISCOVERY_CHECKLIST.md](HARDWARE_DISCOVERY_CHECKLIST.md) must run before any
model is chosen, because a 24B model at Q4 needs roughly 14–16 GB of RAM plus context,
and that number decides the whole product tier.

## 7. Embeddings and reranking

- Embeddings must run in-process, not as a Linux service. Options: `fastembed` or
  `sentence-transformers` with `BAAI/bge-m3` or `Qwen/Qwen3-Embedding-0.6B` `[V]`.
- bge-m3 offers dense, sparse and ColBERT outputs with an 8192-token window `[V]`, which
  suits long evidence chunks.
- The reranker (`BAAI/bge-reranker-v2-m3`) is optional and only used when the first
  stage returns more than N candidates `[A]`.
- Deterministic fallback: SQLite FTS5 BM25. If the embedding model is missing or fails
  to load, routing and retrieval still work `[R-008]`.

## 8. Speech and vision

- ASR: Whisper checkpoints are Apache-2.0 `[V]`; faster-whisper is the practical CPU/GPU
  path `[M]`; whisper.cpp is the no-Python fallback `[M]`.
- Vision: `Qwen3-VL-8B-Instruct` (Apache-2.0, 256K context) `[V]` and
  `PaddleOCR-VL` (0.9B, Apache-2.0) `[V]` cover chart and page understanding.
- Constraint: a vision model and a 14B text model do not fit in memory together on a
  16 GB machine. The router must evict, and the UI must show the reload cost `[A]`.

## 9. Scheduling rules proposed

| Rule | Statement |
|---|---|
| MR-16 | One model loaded at a time by default; a second load requires an explicit queue slot |
| MR-17 | Embedding model is resident, small, and never evicted for a chat model |
| MR-18 | A job that needs a model not resident is queued, not failed |
| MR-19 | Every model load records: model id, digest, quantisation, context, RAM peak if measurable |

## 10. Cost of the rejected options

`[A]` vLLM and TGI would give better throughput and real continuous batching. They are
rejected because they do not run natively on the target OS and assume a GPU server. If
DYNAMISM later ships a team server edition, the router contract already isolates the
runtime, so the swap is contained.

## 11. Limits

- No runtime was benchmarked `[U]`.
- Windows behaviour for vLLM/TGI/TEI is documented as absent, not merely untested `[V]`.
- Model RAM figures are mostly unknown; do not quote estimates as facts.

## 12. Open questions

| ID | Question |
|---|---|
| Q-073 | Is a 16 GB machine a supported floor, or is 32 GB required? |
| Q-074 | Do we bundle a runtime installer, or require the user to install Ollama? |
| Q-075 | Is GPU acceleration a Phase 02 goal or a later optimisation? |
