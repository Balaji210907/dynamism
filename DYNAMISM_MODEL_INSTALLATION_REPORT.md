# DYNAMISM — Model Installation Report

| Field | Value |
|---|---|
| Date | 2026-12-17 |
| Scope | Models installed or verified in this mission |
| Rule | Only verified installations are listed; nothing was downloaded without a capability reason |

## 1. Installed and verified models

| Model | Version / quantisation | Capability | Source | Licence | Weight location | Disk size | Runtime | Verification |
|---|---|---|---|---|---|---|---|---|
| qwen3:4b-instruct-2507-q4_K_M | Q4_K_M, 40,960 ctx | reasoning, generation | https://ollama.com/library/qwen3 (existing) | Apache-2.0 | Ollama store | 2.5 GB | Ollama 0.40.22 | Gateway AVAILABLE; live technical report generation; direct probe 727 ms |
| nomic-embed-text:latest | f16, 768 dims, 8192 ctx | embeddings | https://ollama.com/library/nomic-embed-text (existing) | Apache-2.0 | Ollama store | 274 MB | Ollama | Gateway AVAILABLE; live `/v1/embed` 200; RAG index/search embedding_used=true |
| Moondream 2 | 2025-06-21, fp16 | vision | https://huggingface.co/vikhyatk/moondream2 (existing) | Apache-2.0 | `models/vision/moondream2` | 3.6 GB | Transformers (worker adapter + gateway registry) | Live image description, scene and objects observations |
| BAAI bge-reranker-v2-m3 (NEW) | 568M params, fp16 | reranking | https://huggingface.co/BAAI/bge-reranker-v2-m3 | Apache-2.0 | `models/rerank/bge-reranker-v2-m3` | 2.2 GB | Transformers (gateway in-process, local files only) | Live `/v1/rerank` 200; RAG rerank_applied=true score 0.977671 |
| PaddleOCR PP-OCRv6 + PP-StructureV3 (NEW) | PaddleOCR 3.8.0, PaddlePaddle 3.3.1, PaddleX 3.8.0, PP-OCRv6 medium, fp32 | OCR, layout, parsing | https://github.com/PaddlePaddle/PaddleOCR | Apache-2.0 | cache `models/paddleocr`; packages `.venv-paddle` | models 1.9 GB + venv 1.2 GB | Isolated subprocess `.venv-paddle` (CPU) | Live OCR of PNG and image-only PDF through gateway; structure mode health + structure result |
| Whisper tiny.en (existing) | CTranslate2 | speech-to-text | OpenAI Whisper | MIT | `models/whisper/tiny.en` | 75 MB | CTranslate2 (worker) | Not re-run live this session |
| pyannote seg 3.0 ONNX (existing) | ONNX | diarization | sherpa-onnx / pyannote | MIT | `models/diarization/…segmentation-3-0` | 7.3 MB | ONNX Runtime (worker) | Not re-run live this session |
| 3D-Speaker CAM++ EN (existing) | ONNX | diarization | 3D-Speaker | Apache-2.0 | `models/diarization/…campplus…onnx` | 29 MB | ONNX Runtime (worker) | Not re-run live this session |
| RapidOCR PP-OCR ONNX (fallback) | rapidocr-onnxruntime 1.4.4 | OCR fallback | installed package | Apache-2.0 (package) | package cache | bundled | ONNX Runtime | Used only when PaddleOCR route fails |

## 2. New downloads in this mission

| Item | Why required | Official source | Version | Licence | Download | Installed size | Target path |
|---|---|---|---|---:|---:|---:|---|
| bge-reranker-v2-m3 | Neural relevance reranking for RAG | Hugging Face BAAI/bge-reranker-v2-m3 | main snapshot (2026-12-17) | Apache-2.0 | ~2.2 GB | 2.2 GB | `models/rerank/bge-reranker-v2-m3` |
| PaddleOCR models | User-mandated OCR / document understanding | PaddleOCR / PaddleX official model host | PP-OCRv6 medium + PP-StructureV3 (PaddleOCR 3.8.0) | Apache-2.0 | ~1.9 GB | 1.9 GB | `models/paddleocr` |
| PaddleOCR Python environment | Dependency isolation (numpy/opencv/paddle conflicts avoided) | PyPI + PaddlePaddle official | paddleocr 3.8.0, paddlepaddle 3.3.1, paddlex 3.8.0, tokenizers 0.21.4 | Apache-2.0 (tools) | ~1.2 GB | 1.2 GB | `.venv-paddle` |

Total new data: ~5.3 GB. Free disk after installation: ~575 GB. No existing weights were deleted or overwritten.

## 3. Installation notes and constraints

- The main `.venv` was not modified with Paddle packages; PaddleOCR runs in `.venv-paddle`.
- PaddleOCR worker uses CPU with `enable_mkldnn=False` and `enable_hpi=False`. With oneDNN/PIR enabled, PaddlePaddle 3.3.1 failed on this Windows build.
- PP-StructureV3 requires PaddleX OCR extras (`paddlex[ocr]`), `tokenizers==0.21.4`, and disables seal/formula/chart recognition because those optional models were not downloaded/validated.
- `PADDLE_PDX_CACHE_HOME=<repo>/models/paddleocr` keeps Paddle weights in one central directory.
- `bge-reranker-v2-m3` is loaded only from local files (`local_files_only=True`); no Hub download happens at inference time.

## 4. Registry state after installation

Gateway `/health` at final verification: `status: ok`, 5 registered models, runtimes `ollama: ok`, `transformers: ok`, `paddleocr: ok`; every registered model state `AVAILABLE` when idle.
