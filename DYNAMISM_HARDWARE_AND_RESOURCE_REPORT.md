# DYNAMISM — Hardware and Resource Report

| Field | Value |
|---|---|
| Date | 2026-12-16 |
| Method | `dynamism.services.system.hardware.collect()` executed locally; `df -h`; directory measurements |

## 1. Discovered machine

| Resource | Discovered value |
|---|---|
| OS | Windows 11, AMD64 |
| CPU | Intel Core i7-14650HX, 16 physical / 24 logical cores |
| RAM | 23.7 GB |
| GPU | NVIDIA GeForce RTX 5060 Laptop GPU; Intel UHD Graphics |
| VRAM reported by WMI | 4.0 GB (NVIDIA), 2.0 GB (Intel) — WMI `AdapterRAM` is known to under-report; the project registry was sized for 8 GB VRAM |
| Disk | 952.3 GB total, 607.9 GB free at audit time |
| Python | 3.12.10 (`.venv`) |
| Node | v24.20.0, npm 11.19.0 |
| Ollama | 0.40.22 on loopback 127.0.0.1:11434 |
| FFmpeg | Not installed |
| Tesseract | Not installed; RapidOCR ONNX is used instead |

## 2. Storage consumption

| Item | Size |
|---|---:|
| `models/` (Moondream 2 3.6 GB, Whisper 75 MB, diarization 37 MB) | 3.8 GB |
| Ollama models (qwen3 4B Q4_K_M 2.5 GB + nomic-embed 274 MB) | ~2.8 GB |
| `apps/web/node_modules` | 430 MB |
| `apps/api` source | 4.0 MB |
| Free disk | 607.9 GB |

## 3. Feasibility for the required work

- qwen3 4B fits the GPU and RAM with room for a 16k+ context; embedding model is small.
- Moondream 2 uses roughly 3–4 GB and is loaded on demand, not at the same time as every
  other model; gateway limits stay at `max_concurrent: 1`.
- New conversion engine and RAG service use only CPU and existing libraries; no new model
  memory was added.
- A neural reranker or a TTS model would fit the disk easily but TTS is not installed
  because audio deliverables also need an encoder/serving path and were not delivered here.
- FFmpeg is absent, so `mp4` rendering remains blocked.

## 4. Measured test durations in this session

- New conversion + RAG + renderer + registry + transformation + migration tests: 43 passed in 58.75 s.
- Broader targeted regression run: 48 passed, 1 workflow test failed once in the combined
  run (timing-sensitive parallel workflow test) and passed when run alone; not re-run again.
- Next.js production build passed (exit 0).
- No formal before/after performance benchmark was re-run in this session.
