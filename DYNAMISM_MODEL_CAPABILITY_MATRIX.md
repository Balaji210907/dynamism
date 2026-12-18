# DYNAMISM — Model Capability Matrix

| Field | Value |
|---|---|
| Date | 2026-12-17 |
| Rule | A capability is Working only when a local engine/model implements it and a real local call or test passed |

## 1. Capability matrix

| Capability | Priority | Local model / engine | Model ID | Runtime | Router capability | Status | Evidence |
|---|---|---|---|---|---|---|---|
| General reasoning LLM | Essential | qwen3:4b-instruct-2507-q4_K_M | `mdl_qwen3_4b_instruct` | Ollama | `reasoning`, `chat`, `text_generation` | WORKING | Live transformation technical report generated via workflow; gateway probe `ready` in 727 ms |
| Text generation | Essential | qwen3 4B Instruct | `mdl_qwen3_4b_instruct` | Ollama | `text_generation`, `summarisation` | WORKING | Live technical report content; validation passed |
| Text embeddings | Essential | nomic-embed-text:latest (768 dims) | `mdl_nomic_embed` | Ollama | `embeddings` | WORKING | Live `/rag/index` embedding_used=true model=mdl_nomic_embed; `/rag/search` embedding_used=true |
| Reranking | High | BAAI bge-reranker-v2-m3 (cross-encoder) | `mdl_bge_reranker_v2_m3` | Transformers (gateway) | `reranking` | WORKING | Live `/v1/rerank` and RAG search rerank_applied=true score 0.977671; evaluation ran with rerank |
| OCR detection | Essential | PaddleOCR 3.8.0 PP-OCRv6 (CPU) | `mdl_paddleocr_ppocrv5` | PaddleOCR subprocess | `ocr` | WORKING | Live PNG and scanned PDF OCR via gateway; fallback RapidOCR still available |
| OCR recognition | Essential | PaddleOCR PP-OCRv6 | `mdl_paddleocr_ppocrv5` | PaddleOCR subprocess | `ocr` | WORKING | Extracted "DYNAMISM OCR test 2026\nRevenue: 120 units" and scanned report lines |
| Document layout | Essential | PP-StructureV3 + PP-DocLayout (PaddleX) | `mdl_paddleocr_ppocrv5` (mode=structure) | PaddleOCR subprocess | `ocr` (structure mode) | PARTIALLY WORKING | Structure mode returned PP-StructureV3 + PP-DocLayout with 1 block and 3 layout regions, no warnings; complex multi-page layout not benchmarked |
| Document parsing | Essential | PaddleOCR structure mode + deterministic PDF extraction | same | PaddleOCR / pypdf | `ocr` + deterministic | PARTIALLY WORKING | Simple scanned PDF parsed; complex tables/formulas not fully validated |
| Table recognition | Essential | PP-StructureV3 table module (PaddleX) | same | PaddleOCR subprocess | `ocr` structure | PARTIALLY WORKING | Module present; real table fixture extraction not yet benchmarked; seal/formula/chart recognition flags disabled to avoid unsupported models |
| Formula recognition | Capability-dependent | PP-StructureV3 formula module | same | PaddleOCR subprocess | `ocr` structure | NOT ENABLED | Formula recognition flag disabled in the worker |
| Image understanding | Essential | Moondream 2 (2025-06-21) | `mdl_moondream2_2025_06_21` | Transformers (worker adapter; gateway registered) | `vision` | WORKING | Live image_description, image_scene, image_objects observations from Moondream 2 |
| Document vision understanding | High | Moondream 2 / OCR pipeline | — | worker adapter | `vision` | PARTIAL | Moondream describes images; complex page layouts use OCR/layout only |
| Audio transcription | Required if audio supported | Whisper tiny.en | not in gateway | CTranslate2 (worker) | not routed | WORKING IN WORKER, NOT ROUTED | Existing Phase 04 adapter; no live audio fixture run in this session |
| Video understanding | Required if video supported | OpenCV frames + OCR + Whisper | — | worker | not routed | PARTIAL | Frame extraction code exists; FFmpeg absent; no live video run |
| Speaker diarization | Supporting | pyannote + CAM++ ONNX | not in gateway | ONNX Runtime (worker) | not routed | WORKING IN WORKER, NOT ROUTED | Existing adapter tests; no live run in this session |
| Translation | Capability-dependent | qwen3 4B Instruct | `mdl_qwen3_4b_instruct` | Ollama | `translation` | REGISTERED | Capability declared; quality not benchmarked |
| Deterministic file conversion | Supporting | Local Python engine | none | CPU | not a model | WORKING | Existing tests; 14 formats × 11 targets |

## 2. Hardware compatibility outcome

| Capability | Outcome |
|---|---|
| Reasoning / text generation | FULLY SUPPORTED (Ollama GPU; ~4.9 GB VRAM; evict other models first) |
| Embeddings | FULLY SUPPORTED |
| Reranking | FULLY SUPPORTED (GPU load on demand; unloaded before other runtimes) |
| OCR / layout | SUPPORTED WITH CPU EXECUTION (isolated `.venv-paddle`, `enable_mkldnn=False`) |
| Vision (Moondream) | SUPPORTED WITH RESOURCE LIMITATIONS (worker unloads after each job) |
| Speech-to-text / diarization | SUPPORTED THROUGH WORKER ADAPTER; NOT ROUTED THROUGH MODEL GATEWAY |
| TTS | BLOCKED BY INSTALLATION OR DEPENDENCY |
| Video encoding | BLOCKED BY DEPENDENCY (FFmpeg absent) |
| Image generation / editing | NOT IMPLEMENTED (out of scope) |

## 3. Explicit limits

- PaddleOCR table extraction and rotated/skewed scans are not yet measured against ground truth. No 100% OCR accuracy claim is made.
- No model is marked ready in the registry until the gateway runtime probe passes; model `state` is computed at runtime and is AVAILABLE only when the runtime reports it.
