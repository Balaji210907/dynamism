# DYNAMISM — Hardware and Model Inventory (Phase 06)

| Field | Value |
|---|---|
| Date | 2026-12-14 |
| Machine | Development laptop, Windows 11 Home Single Language |
| Purpose | Choose a runtime and one model that fit the hardware before anything downloads |

---

## 1. Hardware

| Item | Measured value | Source |
|---|---|---|
| CPU | Intel Core i7-14650HX, 16 cores / 24 threads | `Win32_Processor` |
| System RAM | 25,459,679,232 bytes (23.7 GiB) | `Win32_ComputerSystem` |
| GPU | NVIDIA GeForce RTX 5060 Laptop GPU | `nvidia-smi` |
| VRAM | 8,151 MiB total, about 408 MiB used at idle | `nvidia-smi` |
| GPU driver | 617.42 | `nvidia-smi` |
| Integrated GPU | Intel UHD Graphics (not used for inference) | `Win32_VideoController` |
| Disk C: free | 734 GB at audit; 677 GB during the benchmark | `Get-PSDrive` |
| OS | Microsoft Windows 11 Home Single Language | `Win32_OperatingSystem` |
| Python | 3.12.10 in `.venv` | `python -V` |

The 8 GB VRAM ceiling is the binding constraint. A 4B model at Q4_K_M with a 16k context
fits with headroom for the desktop. A 14B model would not fit; it is not considered.

## 2. Runtimes present before Phase 06

| Runtime | State | Used by |
|---|---|---|
| PyTorch 2.11.0+cu128 | installed | Phase 04 vision adapter (Moondream 2) |
| Transformers 4.57.6 | installed | Phase 04 vision adapter |
| ONNX Runtime 1.32.0 | installed | RapidOCR, sherpa-onnx diarization |
| faster-whisper 1.2.1 (CTranslate2) | installed | Phase 04 speech-to-text |
| Ollama | **not installed** | — |
| llama.cpp, vLLM | not installed | — |

Ollama was installed in this phase through `winget install Ollama.Ollama` (version
0.40.22). It is the approved primary runtime (ADR-011): native Windows support, HTTP API,
loopback binding, model management. llama.cpp remains the approved second adapter in the
registry but is not installed, because one runtime covers every requirement here.

## 3. Model assets before Phase 06

| Asset | Location | Size | Runtime | Used by |
|---|---|---|---|---|
| Moondream 2 (2025-06-21) | `models/vision/moondream2` | 3.7 GB | Transformers | Phase 04 image/video semantics |
| Whisper tiny.en | `models/whisper/tiny.en` | 75 MB | faster-whisper | Phase 04 speech-to-text |
| pyannote segmentation 3.0 ONNX | `models/diarization/...` | 6 MB | sherpa-onnx | Phase 04 diarization |
| 3D-Speaker CAM++ English ONNX | `models/diarization/...` | 28 MB | sherpa-onnx | Phase 04 diarization |

Total before Phase 06: **3.8 GB** under `models/`. No chat or embedding model existed, so
no text inference was possible.

## 4. Model assets added in Phase 06 (approved by the user)

| Model | Tag | Size on disk | Licence | Capability | Why |
|---|---|---|---|---|---|
| Qwen3 4B Instruct 2507 | `qwen3:4b-instruct-2507-q4_K_M` | 2.5 GB | Apache-2.0 | chat, text generation, JSON extraction | Smallest model that follows instructions and returns reliable JSON at 8k–16k context on 8 GB VRAM |
| Nomic Embed Text | `nomic-embed-text:latest` | 274 MB | Apache-2.0 | embeddings (768-dim) | Approved embedding model for the retrieval work that later phases use; no vector index is created here |

The first pull, `qwen3:4b`, is the hybrid reasoning tag. Its answer was empty at a 64-token
budget because the reasoning trace consumed every token, even with `think: false`. It was
removed after the instruct tag was installed, so the two tags do not both occupy disk.

## 5. Storage after Phase 06

| Item | Size |
|---|---|
| `models/` (worker-owned media models) | 3.8 GB |
| `%USERPROFILE%\.ollama\models` (router models) | 2.8 GB |
| Ollama program files | about 1.4 GB |
| Total added by Phase 06 | **about 4.2 GB** |

Disk headroom was 677 GB at the end. No dataset, checkpoint or evaluation file was
downloaded, and no model was downloaded twice.

## 6. Download rules that were followed

1. Hardware was measured before a model was proposed (§1).
2. The model class was checked against 8 GB VRAM (§4).
3. The licence was read before the download (Apache-2.0 for both models).
4. The download was approved by the user before it started.
5. One chat model and one embedding model were pulled. The rejected tag was deleted.
6. Nothing downloads automatically: `ollama pull` is the only path, and the gateway
   reports a missing model instead of fetching it.
