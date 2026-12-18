# DYNAMISM — Model Inventory

| Field | Value |
|---|---|
| Date | 2026-12-16 |
| Sources inspected | `models/` directory, Ollama store (`ollama list`), `models/registry.yaml`, `services/understanding/capabilities.py` |

## 1. Installed assets found

| Asset | Publisher / family | Path / runtime ref | Size | Format | Modality | Tasks | Context / dims | Licence | Gateway registry | Runtime state |
|---|---|---|---|---:|---|---|---|---|---|---|---|
| qwen3:4b-instruct-2507-q4_K_M | Alibaba Qwen3 | Ollama ref `qwen3:4b-instruct-2507-q4_K_M` | 2.5 GB | GGUF Q4_K_M | text | chat, generation, reasoning, summarisation, classification, extraction, translation, long context | 40,960 tokens | Apache-2.0 | Yes (`mdl_qwen3_4b_instruct`) | Available (Ollama) |
| nomic-embed-text:latest | Nomic | Ollama ref `nomic-embed-text:latest` | 274 MB | GGUF | text → vector | embeddings | 8,192 tokens, 768 dims | Apache-2.0 | Yes (`mdl_nomic_embed`) | Available (Ollama) |
| Moondream 2 (2025-06-21) | vikhyatk | `models/vision/moondream2` | 3.6 GB | PyTorch / Transformers | text + image → text | visual description, VQA, chart/diagram hints | 2,048 tokens | Apache-2.0 | Yes (`mdl_moondream2_2025_06_21`) | In-process Transformers adapter |
| Whisper tiny.en | OpenAI Whisper (via faster-whisper/CTranslate2) | `models/whisper/tiny.en` | 75 MB | CTranslate2 | audio/video → text | transcription, timestamps, language id | 30 s windows | MIT | No — understanding adapter | Available to Phase 04 pipeline |
| pyannote segmentation 3.0 ONNX | pyannoteAI | `models/diarization/sherpa-onnx-pyannote-segmentation-3-0` | 7.3 MB | ONNX | audio/video | speaker turns | — | MIT | No — understanding adapter | Available to Phase 04 pipeline |
| 3D-Speaker CAM++ EN | 3D-Speaker | `models/diarization/3dspeaker_speech_campplus_sv_en_voxceleb_16k.onnx` | 29 MB | ONNX | audio/video | speaker embeddings/labels | 16 kHz | Apache-2.0 | No — understanding adapter | Available to Phase 04 pipeline |
| RapidOCR PP-OCR ONNX | RapidOCR / PaddleOCR models | `rapidocr-onnxruntime` 1.4.4 package | bundled | ONNX Runtime | image/PDF → text + boxes | OCR (image and scanned PDF pages) | — | Apache-2.0 (package) | No — deterministic engine | Available |

Total local model storage: **3.8 GB** (`models/`), plus 2.8 GB in the Ollama store.

## 2. Duplicates, incomplete downloads, unused assets

- No duplicate weight copies between `models/` and the Ollama store were found.
- No partial/corrupt download files were observed in `models/`.
- Whisper, diarization models and RapidOCR are used by the Phase 04 understanding service, not by the gateway registry.

## 3. Capability coverage after this work

| Capability | Local implementation | Through Model Router | Status |
|---|---|---|---|
| Text generation / reasoning / summarisation / extraction / translation / long context | qwen3 4B Instruct | Yes | Working |
| Embeddings | nomic-embed-text (Ollama) | Yes | Working; used by new RAG service |
| Vision understanding | Moondream 2 | Registered in gateway; Phase 04 also has a direct worker-side adapter | Working |
| OCR | RapidOCR PP-OCR ONNX | No — deterministic library adapter | Working |
| Speech-to-text | Whisper tiny.en | No — Phase 04 in-process adapter | Working, not routed |
| Speaker diarization | pyannote + CAM++ ONNX | No — Phase 04 in-process adapter | Working, not routed |
| Reranking | Deterministic hybrid score fusion (BM25 + embedding cosine + phrase bonus) | Uses router embeddings when available | Working; a neural cross-encoder was not installed (no measured quality gain demonstrated, extra ~1 GB+ VRAM/RAM) |
| Text-to-speech | None | — | Missing |
| Image generation/editing | None | — | Missing |
| Video encoding | None (FFmpeg not installed) | — | Missing |
| OCR-language/multilingual ASR | Whisper tiny.en is English-only | — | Limited |

## 4. New installations in this session

None. The missing capabilities that block the catalogue are TTS and video encoding; no
additional text/embedding/vision weights were required to deliver the work done here.
See `DYNAMISM_MODEL_SELECTION_AND_LICENSE_REPORT.md` for the justification.
