"""Hardware and resource snapshot for the Model Router.

The router needs two numbers before it loads anything: how much RAM is free now, and how
much GPU memory is free now. Everything here is read-only. Nothing is installed, and no
model is touched. GPU readout uses ``nvidia-smi`` when it exists; if it does not, the
snapshot reports no GPU rather than guessing.
"""

from __future__ import annotations

import shutil
import subprocess
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import psutil

_CACHE: dict[str, Any] = {"at": 0.0, "value": None}
_GPU_CACHE_MS = 3000.0


@dataclass(frozen=True)
class GpuInfo:
    name: str
    total_mb: int
    used_mb: int
    free_mb: int
    driver: str | None = None


def _nvidia_smi() -> GpuInfo | None:
    exe = shutil.which("nvidia-smi")
    if not exe:
        return None
    try:
        output = subprocess.run(
            [
                exe,
                "--query-gpu=name,memory.total,memory.used,driver_version",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=4,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if output.returncode != 0 or not output.stdout.strip():
        return None
    first = output.stdout.strip().splitlines()[0]
    parts = [part.strip() for part in first.split(",")]
    if len(parts) < 4:
        return None
    try:
        total, used = int(float(parts[1])), int(float(parts[2]))
    except ValueError:
        return None
    return GpuInfo(
        name=parts[0],
        total_mb=total,
        used_mb=used,
        free_mb=max(0, total - used),
        driver=parts[3] or None,
    )


def snapshot(*, force: bool = False) -> dict[str, Any]:
    """Return the current resource picture. Cached for a few seconds to keep it cheap."""
    now = time.monotonic()
    if not force and _CACHE["value"] is not None and (now - _CACHE["at"]) * 1000 < _GPU_CACHE_MS:
        return dict(_CACHE["value"])

    memory = psutil.virtual_memory()
    gpu = _nvidia_smi()
    value: dict[str, Any] = {
        "cpu_count": psutil.cpu_count(logical=True) or 0,
        "cpu_physical": psutil.cpu_count(logical=False) or 0,
        "cpu_percent": psutil.cpu_percent(interval=None),
        "ram_total_mb": int(memory.total / (1024 * 1024)),
        "ram_available_mb": int(memory.available / (1024 * 1024)),
        "gpu": asdict(gpu) if gpu else None,
        "disk_free_gb": _disk_free_gb(),
        "checked_at": time.time(),
    }
    _CACHE["at"] = now
    _CACHE["value"] = value
    return dict(value)


def _disk_free_gb() -> float | None:
    try:
        return round(shutil.disk_usage(Path.home()).free / (1024**3), 1)
    except OSError:
        return None


def reset_cache() -> None:
    _CACHE["at"] = 0.0
    _CACHE["value"] = None
