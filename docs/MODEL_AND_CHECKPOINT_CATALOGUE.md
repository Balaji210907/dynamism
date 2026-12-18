# Model and Checkpoint Catalogue

Status: **research**, checked 2026-12-13. **No model was downloaded.** Weights are
listed by exact checkpoint, because a family name is not a licence and not a size.
Hardware figures marked `[est]` are estimates and must not be quoted as facts.

## 1. Rules for this catalogue

1. The checkpoint identifier is the unit of record, not the family.
2. Code licence and weight licence are recorded separately.
3. Context window and quantisation options are recorded, because both change memory.
4. "Fits on the target machine" is **unknown** until the hardware checklist runs.
5. A model enters the registry only after ModelScan plus a licence check.

## 2. Text and reasoning models

| Checkpoint | Params | Context | Licence | Notes |
|---|---|---|---|---|
| `Qwen/Qwen3-4B-Instruct-2507` | 4.0B | 262,144 native `[V]` | Apache-2.0 `[V]` | Best small default candidate; huge GGUF ecosystem `[V]` |
| `Qwen/Qwen3-8B` | 8.2B | 32,768 native, 131,072 with YaRN `[V]` | Apache-2.0 `[V]` | General workhorse |
| `Qwen/Qwen3-14B` | 14.8B | 32,768 / 131,072 YaRN `[V]` | Apache-2.0 `[V]` | Quality tier for 32 GB machines |
| `Qwen/Qwen3-30B-A3B` | 30.5B total, 3.3B active `[V]` | 32,768 / 131,072 YaRN `[V]` | Apache-2.0 `[V]` | MoE; fast per token, needs RAM for all experts `[A]` |
| `google/gemma-3-4b-it` | 4B `[V]` | 128K input, 8K output `[V]` | Gemma Terms of Use `[V]` | Multimodal; **not OSI open**, gated `[V]` |
| `google/gemma-3-12b-it`, `-27b-it` | 12B, 27B | 128K `[V]` | Gemma Terms `[V]` | Same licence constraint |
| `meta-llama/Llama-3.3-70B-Instruct` | 70B `[V]` | 128K `[V]` | Llama 3.3 Community Licence `[V]` | 700M MAU clause; gated `[V]` |
| `meta-llama/Llama-4-Scout-17B-16E-Instruct` | 17B active, 109B total `[V]` | 10M `[V]` | Llama 4 Community Licence `[V]` | Large download; not a desktop default |
| `mistralai/Mistral-Small-3.1-24B-Instruct-2503` | 24B `[V]` | 128K `[V]` | Apache-2.0 `[V]` | Card says bf16 needs over 60 GB GPU RAM `[V]` |
| `microsoft/phi-4` | 14B `[V]` | 16K `[V]` | MIT `[V]` | Permissive fallback for reasoning |
| `deepseek-ai/DeepSeek-R1-Distill-Qwen-7B` (and 1.5B, 14B, 32B) | 7B | Qwen2.5 lineage `[V]` | MIT for the distill, base licence also applies `[V]` | Reasoning traces are verbose `[A]` |
| `deepseek-ai/DeepSeek-R1-Distill-Llama-8B` | 8B | Llama 3.1 lineage | MIT distill + Llama 3.1 `[V]` | Licence stacking risk |

### Licence warning

`[A]` Qwen3 and Mistral Small are Apache-2.0 and are the lowest-friction choices. Gemma
and Llama use custom community licences with acceptable-use terms: fine for an internal
product, but the terms must be read before redistribution and are not OSI open source.
Recommendation: **default to Apache-2.0 checkpoints**; treat Gemma and Llama as optional
user-supplied models.

## 3. Embedding models

| Checkpoint | Params | Max tokens | Dim | Licence |
|---|---|---|---|---|
| `BAAI/bge-m3` | ~568M `[U]` | 8,192 `[V]` | 1,024 `[V]` | Apache-2.0 `[V]` |
| `nomic-ai/nomic-embed-text-v1.5` | unknown `[U]` | 2,048 native, 8,192 with RoPE `[V]` | 768 `[V]` | Apache-2.0 `[V]` |
| `Qwen/Qwen3-Embedding-0.6B` | 0.6B `[V]` | 32,768 `[V]` | 1,024 `[V]` | Apache-2.0 `[V]` |
| `google/embeddinggemma-300m` | 300M `[V]` | 2,048 `[V]` | 768 `[V]` | Gemma Terms `[V]` |

Default: `bge-m3` for multilingual and long chunks, `Qwen3-Embedding-0.6B` as the small
resident alternative. Both Apache-2.0 `[V]`.

## 4. Rerankers

| Checkpoint | Params | Context | Licence |
|---|---|---|---|
| `BAAI/bge-reranker-v2-m3` | bge-m3 backbone `[U]` | examples use 512, exact max unknown `[U]` | Apache-2.0 `[V]` |
| `Qwen/Qwen3-Reranker-0.6B` | 0.6B `[V]` | 32K `[V]` | Apache-2.0 `[V]` |

Reranking is optional. Rule: only rerank when the candidate set is over 20 and the job
is interactive.

## 5. Vision and OCR

| Checkpoint | Params | Context | Licence | Use |
|---|---|---|---|---|
| `PaddlePaddle/PaddleOCR-VL` | 0.9B `[V]` | unknown `[U]` | Apache-2.0 `[V]` | Page OCR, CPU friendly |
| `rednote-hilab/dots.ocr` | 1.7B `[V]` | examples 24k output `[V]` | MIT (repo) `[V]` | Alternative OCR; not high throughput `[M]` |
| `allenai/olmOCR-2-7B-1025` | 8B `[V]` | inherits Qwen2.5-VL `[U]` | Apache-2.0 `[V]` | Hard scans, tables, equations |
| `Qwen/Qwen2.5-VL-7B-Instruct` | 7B `[V]` | 32,768 `[V]` | Apache-2.0 `[V]` | Charts and figures |
| `Qwen/Qwen3-VL-8B-Instruct` | ~9B `[V]` | 256K native, 1M expandable `[V]` | Apache-2.0 `[V]` | Best general vision option |
| `ibm-granite/granite-docling-258M` | 258M `[V]` | output cap ~8k `[V]` | Apache-2.0 `[V]` | Tiny Docling companion model |

## 6. Speech

| Item | Params | Licence | Note |
|---|---|---|---|
| `openai/whisper-large-v3` | 1.55B `[V]` | Apache-2.0 `[V]` | 30-second windows, chunked for long audio `[M]` |
| `SYSTRAN/faster-whisper` | same checkpoints | repo licence unverified `[U]` | int8 on CPU; 2926 MB GPU int8 `[M]` |
| `ggml-org/whisper.cpp` | ggml variants | repo licence unverified `[U]` | Windows builds, Vulkan/CUDA `[M]` |
| `nvidia/parakeet-tdt-0.6b-v3` | 600M `[V]` | CC BY 4.0 `[V]` | NeMo, GPU first, no CPU story `[M]` |

## 7. Model roles in the product

| Capability | First choice | Fallback | Why |
|---|---|---|---|
| `text.fast` | Qwen3-4B-Instruct-2507 Q4 | Phi-4-mini class | latency |
| `text.quality` | Qwen3-14B Q4/Q5 | Mistral Small 3.1 Q4 | quality per GB |
| `text.structured` | Qwen3-8B with JSON schema | Qwen3-4B, then grammar-constrained decoding | schema compliance `[A]` |
| `text.reasoning` | Qwen3-14B thinking mode | DeepSeek-R1-Distill-Qwen-14B | long reasoning |
| `embed` | bge-m3 | Qwen3-Embedding-0.6B | multilingual |
| `rerank` | bge-reranker-v2-m3 | none (BM25 score) | optional |
| `ocr` | PaddleOCR-VL | olmOCR 7B | CPU path first |
| `vision` | Qwen3-VL-8B | Qwen2.5-VL-7B | context |
| `asr` | faster-whisper large-v3 int8 | whisper.cpp | CPU speed |

Concrete model choice stays **blocked** until the hardware profile exists (Q-003, Q-004).

## 8. Benchmark caution

`[A]` Published benchmark tables, including the ones in papers cited here, are measured
on different prompts, different quantisation and different hardware. The only defensible
selection method is a task-specific evaluation on our own test set, run on the target
machine. That is PoC-02 and PoC-08 in [PROOF_OF_CONCEPT_BACKLOG.md](PROOF_OF_CONCEPT_BACKLOG.md).

## 9. Registry fields required per model

`mdl_id`, checkpoint, digest, quantisation, context, licence, licence source URL, size on
disk, measured load time, measured tokens/second, scanned-at date, approved-by, status.
This extends `mdl_` in [EVIDENCE_AND_DATA_MODEL.md](EVIDENCE_AND_DATA_MODEL.md).

## 10. Open questions

| ID | Question |
|---|---|
| Q-079 | Do we ship any weights at all, or require the user to pull them? |
| Q-080 | Is a Gemma or Llama model allowed at all under the product's licence policy? |
| Q-081 | Which quantisation is the quality floor for structured output? |
