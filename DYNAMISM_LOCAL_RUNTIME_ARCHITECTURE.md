# DYNAMISM — Local Runtime Architecture

| Field | Value |
|---|---|
| Date | 2026-12-17 |
| Platform | Windows 11, local-first, loopback only |
| Principle | No external AI inference; all model weights stay local |

## 1. Processes and ports

| Process | Port | Command (project root) | Notes |
|---|---|---|---|
| Model Gateway | 127.0.0.1:8100 | `env PYTHONPATH="apps/api:." DYNAMISM_REPO_ROOT=<repo> .venv/Scripts/python.exe -m services.model_gateway.app` | Registry, routing, queue, adapters |
| API | 127.0.0.1:8000 | `... .venv/Scripts/python.exe -m uvicorn dynamism.main:app --host 127.0.0.1 --port 8000 --app-dir apps/api` | FastAPI application |
| Worker | n/a | `... .venv/Scripts/python.exe -m dynamism.worker --poll-interval 1` | Ingestion, understanding, workflows, jobs |
| Web | 127.0.0.1:3000 | `node node_modules/next/dist/bin/next start --hostname 127.0.0.1 --port 3000` in `apps/web` | Production build |
| Ollama | 127.0.0.1:11434 | Existing Ollama service | qwen3, nomic-embed-text |
| PaddleOCR worker | subprocess | `.venv-paddle/Scripts/python.exe scripts/paddle_ocr_worker.py` | Short-lived per request |

PIDs are stored in `.run/{gateway,api,worker,web}.pid`. Logs are in `%LOCALAPPDATA%/Dynamism/logs/`. On this machine, shell background commands must use a `PYTHONPATH` relative to the working directory (`apps/api:.`) because an absolute Windows path with `:` separators was not parsed correctly by the env launcher in this shell.

## 2. Environments

| Environment | Purpose | Contents |
|---|---|---|
| `.venv` (5.1 GB) | API, worker, gateway, tests | Existing dependencies + torch/transformers for Moondream and BGE reranker |
| `.venv-paddle` (1.2 GB) | PaddleOCR only | paddleocr 3.8.0, paddlepaddle 3.3.1, paddlex 3.8.0, tokenizers 0.21.4, paddlex[ocr] extras |
| Ollama store | GGUF models | qwen3:4b-instruct-2507-q4_K_M, nomic-embed-text:latest |
| Node `apps/web` | Frontend | Next.js production build |

## 3. Central model storage

| Capability | Path |
|---|---|
| Reasoning | Ollama store (Ollama reference `qwen3:4b-instruct-2507-q4_K_M`) |
| Embeddings | Ollama store (`nomic-embed-text:latest`) |
| Vision | `models/vision/moondream2` |
| Reranking | `models/rerank/bge-reranker-v2-m3` |
| OCR / layout | `models/paddleocr` (cache via `PADDLE_PDX_CACHE_HOME`) |
| Speech | `models/whisper/tiny.en` |
| Diarization | `models/diarization/` |

One copy of each weight set exists; the registry references these paths.

## 4. Resource-aware execution

- `max_concurrent: 1` in gateway limits; serial inference for one 8 GB GPU.
- Gateway `_evict_other_runtimes(active_runtime)` runs before infer/stream/embed/rerank/ocr. It unloads models held by other runtimes (for example BGE before Ollama Qwen, or Ollama models before Transformers) to free VRAM. This is best-effort and never blocks the request.
- Worker runs `vision.unload()` after every job, clearing Moondream and calling `torch.cuda.empty_cache()`/`ipc_collect()`. It reloads lazily on the next image job.
- Gateway has lazy adapter loading and `POST /v1/models/{model_id}/unload`.
- SQLite uses WAL with `busy_timeout=15000`. The RAG index releases its read transaction before the embedding HTTP call and only takes the write lock after embeddings return. The worker heartbeat catches a busy write instead of exiting.
- PaddleOCR runs in a subprocess so its memory is released after each call.

Measured effect: before eviction/unload, Qwen generation for a deliverable exceeded the 120 s task timeout (125.8 s failure). After the fix, the same scanned PDF → technical report workflow completed in 58.4 s, and a warm gateway probe returned in 727 ms.

## 5. Diagnostics

- Gateway `/health` reports runtimes, models, resources (CPU/RAM/GPU/disk), queue and uptime.
- Gateway `/v1/requests` and `/v1/metrics` keep per-request records (request ID, capability, model, runtime, status, error category, queue/load/total times).
- API `/health` and `/health/ready` report database, storage, worker heartbeat and model gateway status.
- Worker logs job IDs and failures; task workflows keep per-task error codes and details visible in the API and UI.

## 6. Backup and rollback

`scripts/backup_restore.py backup --data-dir %LOCALAPPDATA%/Dynamism --output <file.zip>` creates a consistent SQLite + blob snapshot. Verify and restore subcommands exist in the same script. New model directories from this mission can be removed independently without touching existing weights.
