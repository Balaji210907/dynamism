# DYNAMISM — Hardware and Resource Audit

| Field | Value |
|---|---|
| Date | 2026-12-17 |
| Method | Live `Get-CimInstance` query, `nvidia-smi`, gateway `/health` resource probe, directory measurements |
| Machine | User laptop, local-first deployment |

## 1. Operating system and CPU

| Resource | Observed value |
|---|---|
| OS | Microsoft Windows 11 Home Single Language, version 10.0.26300, build 26300 |
| Architecture | AMD64 (x64) |
| CPU | Intel(R) Core(TM) i7-14650HX |
| Physical cores | 16 |
| Logical processors | 24 |
| WSL2 | Not used; PaddleOCR runs natively on Windows CPU |

## 2. Memory and GPU

| Resource | Observed value |
|---|---|
| Physical RAM | 23.7 GB |
| RAM available at audit time | 1105 MB reported by gateway probe during a live run (RAM pressure exists when Ollama is loaded) |
| GPU | NVIDIA GeForce RTX 5060 Laptop GPU; Intel UHD Graphics |
| VRAM total | 8151 MiB reported by `nvidia-smi` (8 GB class) |
| GPU driver | 617.42 |
| VRAM example during a live run | 7655–7680 MiB used, 220–471 MiB free before the eviction fix; 6412 MiB used / 1488 MiB free during the fixed live workflow |
| Inference runtimes | Ollama 0.40.22 (qwen3, nomic-embed), in-process Transformers (Moondream 2, BGE reranker), isolated PaddleOCR worker (CPU) |

## 3. Storage

| Item | Size / value |
|---|---|
| Disk free at gateway probe | 575.1 GB (ready check reported 644 GB earlier in the session) |
| `models/` total | 7.7 GB |
| `models/vision/` (Moondream 2) | 3.6 GB |
| `models/rerank/bge-reranker-v2-m3/` | 2.2 GB (new) |
| `models/paddleocr/` | 1.9 GB (new) |
| `models/whisper/` | 75 MB |
| `models/diarization/` | ~37 MB |
| `.venv` | 5.1 GB |
| `.venv-paddle` | 1.2 GB (new) |
| Ollama model store | ~2.8 GB (qwen3 4B Q4_K_M 2.5 GB + nomic-embed-text 274 MB) |
| New data downloaded in this mission | ~5.3 GB (reranker weights 2.2 GB + PaddleOCR models 1.9 GB + `.venv-paddle` 1.2 GB) |

No duplicate copies of the same weights were created. Each model has one central path referenced by `models/registry.yaml`.

## 4. Model memory plan (8 GB VRAM limit)

| Model | Runtime | Estimated memory | Practical rule |
|---|---|---|---|
| qwen3:4b-instruct-2507-q4_K_M | Ollama | ~4.9 GB VRAM observed in `ollama ps` | Primary reasoning model; keep warm in Ollama |
| nomic-embed-text | Ollama | ~0.3–0.5 GB | Small; loaded on demand |
| Moondream 2 | Worker Transformers (fp16) | ~2–3.8 GB if kept resident | Worker now unloads it after every job |
| bge-reranker-v2-m3 | Gateway Transformers (fp16) | ~2.3 GB | Unloaded when another runtime is called |
| PaddleOCR PP-OCRv6 | `.venv-paddle` subprocess, CPU | ~1–2 GB RAM per call | Runs in a short-lived subprocess; worker cold start ~10 s per request |

Because all models share one 8 GB GPU, concurrent residency is unsafe. The gateway serializes requests (`max_concurrent: 1`) and evicts models of other runtimes before a heavy call. The worker releases the vision model after each job. This fixes a real observed slowdown: with Moondream and the reranker still resident, Qwen generation exceeded the 120 s workflow task timeout; after the fix a technical report workflow completed in 58.4 s and the direct warm inference probe took 727 ms (total 1.33 s with HTTP).

## 5. Performance limitations

- GPU VRAM is the hard limit. Do not keep the reranker, vision model and Qwen resident at the same time.
- PaddleOCR runs on CPU because the oneDNN/PIR path failed on this PaddlePaddle 3.3.1 Windows build with `enable_mkldnn=True`. CPU is reliable but slower (~10 s per OCR call including worker start).
- TTS and FFmpeg are absent; audio/video renderers stay blocked.
- Model generation quality on small Qwen3 4B can fail strict JSON schemas; the governance review agent now has a higher output-token budget.
