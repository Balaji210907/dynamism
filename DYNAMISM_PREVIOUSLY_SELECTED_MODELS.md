# DYNAMISM — Previously Selected Models

| Field | Value |
|---|---|
| Date | 2026-12-17 |
| Sources inspected | `models/registry.yaml`, `DYNAMISM_MODEL_INVENTORY.md`, `DYNAMISM_MODEL_SELECTION_AND_LICENSE_REPORT.md`, `DYNAMISM_HARDWARE_AND_RESOURCE_REPORT.md`, `models/` tree, Ollama store |
| Rule | Only names found in repository documentation/configuration are listed as previously selected. No historical chat shortlist file was found in the repository. |

## 1. Historical shortlist recovered from project files

| Model | Intended capability | Source | Expected application usage | Licence | Installation status | Integration status before this mission | Current problem |
|---|---|---|---|---|---|---|---|
| qwen3:4b-instruct-2507-q4_K_M | Reasoning, generation, summarisation, translation, extraction | Ollama library (Alibaba Qwen3) | Agents, deliverables, assistant | Apache-2.0 | Installed in Ollama (2.5 GB) | Gateway `mdl_qwen3_4b_instruct`; routed | Slow when VRAM is overcommitted; strict JSON can fail on some agents |
| nomic-embed-text:latest | 768-dim text embeddings | Ollama library (Nomic) | RAG indexing and query embeddings | Apache-2.0 | Installed in Ollama (274 MB) | Gateway `mdl_nomic_embed`; routed | None observed |
| Moondream 2 (2025-06-21) | Image description, VQA, scene/object hints | Hugging Face `vikhyatk/moondream2` (local copy) | Vision understanding for images and frames | Apache-2.0 | Installed `models/vision/moondream2` (3.6 GB) | Gateway registered; worker-side adapter used by understanding | Stayed resident on GPU and slowed reasoning until unload fix |
| Whisper tiny.en | English speech-to-text | OpenAI Whisper / CTranslate2 local copy | Audio/video transcription | MIT | Installed `models/whisper/tiny.en` (75 MB) | Phase 04 understanding adapter; not gateway-routed | English only; not in Model Router |
| pyannote segmentation 3.0 ONNX | Speaker turn segmentation | sherpa-onnx / pyannote release | Diarization of audio/video | MIT | Installed `models/diarization/…segmentation-3-0` | Phase 04 understanding adapter; not gateway-routed | Not in Model Router |
| 3D-Speaker CAM++ English ONNX | Speaker embeddings/labels | 3D-Speaker project | Diarization | Apache-2.0 | Installed `models/diarization/…campplus…onnx` (29 MB) | Phase 04 understanding adapter; not gateway-routed | Not in Model Router |
| RapidOCR PP-OCR ONNX | OCR fallback | `rapidocr-onnxruntime` package | Image/PDF OCR fallback | Apache-2.0 (package) | Installed package | Deterministic fallback | Kept as fallback after PaddleOCR is unavailable |
| Deterministic hybrid scoring | Reranking baseline | Project code (BM25 + cosine + phrase bonus) | RAG candidate ordering | Project code | Present | Replaced by neural reranker with deterministic fallback | No semantic cross-encoder |
| PaddleOCR (requested capability) | OCR detection/recognition, layout, parsing | PaddlePaddle / PaddleOCR | Scanned documents and image PDFs | Apache-2.0 | NOT INSTALLED before this mission | Missing | User explicitly requested it |
| Neural reranker (planned option) | Cross-encoder relevance ranking | Documented as "only if measured gain" | RAG evidence selection | — | NOT INSTALLED before this mission | Missing | No reranker model |

## 2. Capabilities deliberately not installed before this mission

The previous selection report listed TTS (Piper or similar), FFmpeg video encoder, image generation and multilingual ASR as not installed. They are still not installed:

- TTS: no local TTS model; audio deliverables stay BLOCKED.
- FFmpeg: not on the machine; MP4 deliverable stays BLOCKED.
- Image generation/editing: outside the approved DYNAMISM deliverable scope.
- Multilingual ASR: only needed for non-English audio; documented limitation.

## 3. Missing historical entries

No separate historical model shortlist document was found beyond the reports above. The gap was completed with current official model documentation and the capability catalogue in the mission:

- Installed `BAAI/bge-reranker-v2-m3` (Apache-2.0, official Hugging Face model card) for reranking.
- Installed PaddleOCR 3.8.0 + PP-OCRv6 and PP-StructureV3 models (Apache-2.0, official PaddleOCR sources) in an isolated environment.
- No other models were installed because existing models already cover reasoning, embeddings, vision and speech, and TTS/FFmpeg remain dependency-blocked.
