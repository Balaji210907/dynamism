# DYNAMISM — Hardware Discovery Checklist

| Field | Value |
|---|---|
| Document | HARDWARE_DISCOVERY_CHECKLIST.md |
| Version | 1.0.0 (Phase 01) |
| Status | Not yet run |

**Purpose:** collect real measurements before choosing runtimes, models, context sizes and
concurrency. Phase 01 has **no measurements** and **invents none**. This checklist is the
input to Phase 06.

---

## 1. Rules

1. Do not download large models to "see if it works" before this checklist is complete.
2. Record the method with every number. A number without a method is not evidence.
3. Record the date and the machine identity (it can change with drivers).
4. Separate **estimated** from **measured**. Do not present an estimate as a measurement.

---

## 2. Machine identity

| Field | Value | Method |
|---|---|---|
| OS and build | | `winver`, `uname -a` |
| CPU model, cores, threads | | Task Manager / `lscpu` / `wmic cpu` |
| Base and boost clock | | vendor spec, `cpuid` |
| RAM total and speed | | Task Manager / `free -h` |
| GPU model(s) | | Device Manager / `nvidia-smi` / `rocm-smi` |
| VRAM per GPU | | `nvidia-smi --query-gpu=memory.total` |
| Driver and CUDA/ROCm version | | `nvidia-smi` |
| Disk type and free space on the data root | | `df` / `Get-Volume` |
| Disk read speed (rough) | | 1 GB sequential read timing |
| Power profile (laptop on battery?) | | OS setting |

---

## 3. Runtime availability

| Runtime | Installed? | Version | Endpoint | Notes |
|---|---|---|---|---|
| Ollama | | | `127.0.0.1:11434` | |
| llama.cpp server | | | configurable | |
| vLLM | | | configurable | GPU only |
| FFmpeg | | | binary | Required for media |
| Python | | | 3.12+ | |
| Node | | | 20+ | |
| CUDA / ROCm | | | | |
| OCR dependency (Tesseract/Paddle) | | | | |
| ClamAV (optional) | | | | |

---

## 4. Model feasibility worksheet

Run only after §2 and §3 are complete. Fill one row per candidate model. Choose candidates
only after checking licence.

| Model | Params | Quant | Licence | Context | Disk GB | VRAM est. GB | Fits? | Notes |
|---|---|---|---|---|---|---|---|---|
| | | | | | | | | |
| | | | | | | | | |
| | | | | | | | | |

Feasibility formula (estimate only):

```text
kv_cache_gb ≈ 2 * layers * heads_dim * context_tokens * bytes_per_elem / 1e9
required ≈ weights_gb + kv_cache_gb + runtime_overhead(0.5..1.5)
fits = required <= usable_vram * 0.85
```

`usable_vram` excludes display usage. On a shared desktop, measure idle VRAM first.

---

## 5. Benchmarks to record (after a model is installed)

| Metric | How | Target class |
|---|---|---|
| Model load time (cold) | Time first request after eviction | Record only |
| First-token latency | Router timing field | Interactive ≤ 2 s preferred |
| Generation speed | Tokens/sec over 200 output tokens | Record only |
| Throughput at context 4k / 16k / 32k | Same prompt, varying length | Record only |
| Peak VRAM | `nvidia-smi` during run | Must stay under 85% |
| Peak RAM | Task Manager | Must leave headroom |
| CPU-only speed (if no GPU) | Same prompt, CPU runtime | Decide if CPU-only is viable |
| Concurrency 2 requests | Two parallel calls | Record: queue or parallel |
| Stability over 30 min | Repeated calls | No crash or leak |

Record results in `models/evaluations/<hardware-fingerprint>/<date>.json`.

---

## 6. Capability checks on this machine

| Capability | Candidate | Works? | Quality note |
|---|---|---|---|
| Text generation | | | |
| Reasoning (multi-step) | | | |
| JSON-schema output | | | Does the runtime enforce schema? |
| Long context (16k) | | | Does quality degrade? |
| Embeddings | | | |
| OCR | | | Accuracy on a scanned fixture |
| Image understanding | | | |
| ASR | | | Word error rate on a 2-minute clip |
| TTS | | | Intelligibility |
| Image generation | | | Optional |

---

## 7. Environment constraints specific to this machine

| Question | Answer |
|---|---|
| Is the machine a laptop with thermal throttling? | |
| Is the GPU shared with a display? | |
| Is there a battery-mode performance drop? | |
| Is there antivirus or EDR that scans the data root? | Affects IO and parse speed |
| Is the data drive encrypted (BitLocker/FileVault/LUKS)? | Affects performance and at-rest posture |
| Is there a proxy or firewall that affects URL fetch? | Affects ingestion |
| Is the OS in a language other than English? | Affects OCR and UI text |

---

## 8. Decisions this checklist unlocks

| Decision | Needs |
|---|---|
| Primary runtime (ADR-011) | §3, §5 |
| Default model and tier sizes | §4, §5 |
| Maximum context per request | §5 (quality at length) |
| Max concurrent GPU requests | §5 (concurrency) |
| Whether OCR is viable locally | §6 |
| Whether media deliverables are feasible | §5, §6 |
| Whether CPU-only mode is supported | §5 |
| Data root location and disk budget | §2 |

---

## 9. Output format

Write `docs/hardware-profile-<date>.md` with:

1. Machine identity table filled.
2. Runtime table filled.
3. Feasibility worksheet with licence column complete.
4. Benchmark table with methods.
5. A short "recommended configuration" section with the reasoning.

Then update `models/registry.yaml` with probe statuses.

---

## 10. What this checklist will not do

- It will not prove long-term stability beyond the recorded run duration.
- It will not predict performance on a different machine.
- It will not replace the Phase 06 benchmark suite; it seeds it.
