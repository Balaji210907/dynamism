# DYNAMISM — Environment Discovery Report

| Field | Value |
|---|---|
| Document | ENVIRONMENT_DISCOVERY_REPORT.md |
| Phase | 02 |
| Date | 2026-12-13 |
| Method | Direct queries on the target machine (PowerShell CIM, `nvidia-smi`, tool `--version`). Nothing is inferred. |

---

## 1. Machine

| Item | Detected value | How |
|---|---|---|
| Operating system | Windows 11, build 10.0.26300 | `uname`, `platform.platform()` |
| Architecture | x86-64 | `uname -m` |
| CPU | Intel Core i7-14650HX | `Win32_Processor.Name` |
| CPU cores | 16 physical / 24 logical | `Win32_Processor` |
| RAM | 25,459,679,232 bytes (23.7 GiB) | `Win32_ComputerSystem.TotalPhysicalMemory` |
| GPU 0 | NVIDIA GeForce RTX 5060 Laptop GPU | `Win32_VideoController`, `nvidia-smi` |
| GPU 0 VRAM | 8,151 MiB (≈ 8 GB), driver 617.42 | `nvidia-smi --query-gpu=memory.total` |
| GPU 1 | Intel UHD Graphics (integrated) | `Win32_VideoController` |
| Disk C: free | 761,588,359,168 bytes (≈ 709 GiB) | `Get-PSDrive` |
| Disk C: used | 257,523,875,840 bytes (≈ 240 GiB) | `Get-PSDrive` |

**VRAM discrepancy.** Windows reported `AdapterRAM = 4,293,918,720` (4 GiB) for the
RTX 5060. That field is a 32-bit value and under-reports cards with more than 4 GB.
`nvidia-smi` reports 8,151 MiB. The report uses the `nvidia-smi` value (8 GB).

## 2. Software

| Tool | Version | Notes |
|---|---|---|
| Python | 3.12.10 | `python` and `py` both resolve to it |
| pip | bundled with 3.12.10 | Virtual environment created at `.venv/` |
| Node.js | v24.20.0 | Next.js 15 requires ≥ 18.18 |
| npm | 11.19.0 | Lockfile committed (`apps/web/package-lock.json`) |
| Git | 2.56.0.windows.2 | |
| Git Bash | MINGW64 (MSYS 3.6.10) | Default shell for the scripts |
| Rust | 1.100.1 | Not used by this phase |
| Docker | **not installed** | Not required: SQLite and local files only |
| Ollama | **not installed** | No runtime, so no model can serve |
| uv / pnpm / yarn | **not installed** | Deviation recorded in ADR-034 |
| VS Code CLI (`code`) | not on PATH | Not required |

## 3. What this means for Phase 02

1. **SQLite is sufficient.** One local user, one writer, no server to administer.
2. **No inference is possible today.** Ollama is absent and no model is registered.
   The gateway must therefore report `unavailable`. It does.
3. **8 GB VRAM is the ceiling for Phase 06 planning.** A 7–8 B parameter model at 4-bit
   quantization is the realistic class; nothing is downloaded now and no model is chosen.
4. **Disk is ample** for a 200 MB per-file limit and a 50 GB workspace cap.
5. **Windows path handling matters.** Storage rejects traversal, reserved device names and
   long names. Tests cover `..\\`, `CON.txt` and over-long names.
6. **Docker is not a dependency.** Every service runs as a native process on loopback.
7. **`uv` and `pnpm` are unavailable.** Phase 02 uses `venv` + pinned `requirements.txt`
   and npm with a lockfile. This is a documented deviation, not a silent change.

## 4. Unknown or unmeasured

| Item | Status | Why it matters |
|---|---|---|
| Token throughput on this GPU | unknown | Needs a runtime and a registered model (Phase 06) |
| Thermal behaviour under sustained load | unknown | Laptop chassis; measure before performance targets |
| RSS growth under long runs | unknown | Only Python allocation peaks measured (5.09 MB in the baseline) |
| Windows Service packaging | unknown | Not attempted; scripts start processes directly |
| Antivirus interference with file watching | unknown | Next.js dev server ran normally in this session |

## 5. Reproduction

```powershell
# Hardware
Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors
Get-CimInstance Win32_ComputerSystem | Select-Object TotalPhysicalMemory
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv
Get-PSDrive -PSProvider FileSystem | Select-Object Name,Used,Free

# Software
python --version; node --version; npm --version; git --version
```

The API exposes the same profile at `GET /api/v1/system/hardware`, collected once at
startup. Values it cannot detect are returned as `null`, never guessed.
