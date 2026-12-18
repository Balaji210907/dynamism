# DYNAMISM — Model Selection and Licence Report

| Field | Value |
|---|---|
| Date | 2026-12-16 |
| Decision | No new model weights downloaded in this session |

## 1. Existing approved models

| Model | Version / quant | Source | Licence | Intended use | Why kept |
|---|---|---|---|---|---|
| Qwen3 4B Instruct 2507 | `qwen3:4b-instruct-2507-q4_K_M` | Ollama library (Alibaba Qwen release) | Apache-2.0 | General text, structured output, summarisation, translation, long-document prompts | Fits 8 GB-class laptop GPU; non-thinking variant avoids empty answers; model card covers 119 languages; 40k context |
| nomic-embed-text | `nomic-embed-text:latest` | Ollama library (Nomic) | Apache-2.0 | Text embeddings (768 dims) | Small, local, standard dimension; now used by the RAG vector index |
| Moondream 2 | 2025-06-21 checkpoint | Hugging Face `vikhyatk/moondream2` (local copy) | Apache-2.0 | Image understanding / VQA | Already present and working offline |
| Whisper tiny.en | CTranslate2 conversion | OpenAI Whisper weights, local copy | MIT | Speech-to-text (English) | Already present; English-only limitation recorded |
| pyannote segmentation 3.0 ONNX | sherpa-onnx model | pyannote/K2-FSA sherpa-onnx releases | MIT | Speaker turn segmentation | Already present |
| 3D-Speaker CAM++ English ONNX | 16 kHz speaker verification | 3D-Speaker project | Apache-2.0 | Speaker embeddings for diarization | Already present |

## 2. Capabilities evaluated and deliberately not installed

| Capability | Option considered | Reason not installed |
|---|---|---|
| Neural reranker | Cross-encoder (e.g., ~1 GB) | No measured retrieval-quality gain yet; the new RAG service fuses BM25 + local embedding cosine deterministically. Add only if evaluation shows a recall/precision gain worth the latency |
| Text-to-speech | Piper or similar local TTS | Audio deliverables need TTS plus audio encoding and review validation; not delivered in this session. The `wav`/`mp3` renderer remains blocked rather than faked |
| Video encoding | FFmpeg binary + renderer | FFmpeg is not installed; the `mp4` renderer remains blocked |
| Image generation | Diffusion model | Out of the approved deliverable scope for this machine; no catalogue definition advertised a working image generator |
| Multilingual ASR | Whisper base/small multilingual | Only needed for non-English audio; current machine uses English transcription. Documented limitation |
| Additional LLM | Larger 8B+ text model | Qwen3 4B already covers text/reasoning/translation within VRAM; no capability gap was blocked by model size |

## 3. Licensing and safety rules applied

- All installed weights come from official publisher or verified project sources already
  present locally. No weights were downloaded from arbitrary sites or executed from
  untrusted repositories.
- Registered models carry `licence_review: done` and Apache-2.0/MIT licences.
- The new conversion engine and RAG service use only existing dependencies and local
  inference through the gateway; no external AI inference was introduced.

## 4. Registry change made

`models/registry.yaml` now registers `translation` and `long_context` capabilities on
`mdl_qwen3_4b_instruct`. `services/model_gateway/registry.py` accepts those capability
names. Existing capabilities stay unchanged.
