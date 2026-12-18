"""Hardware discovery. Collected once at startup and cached.

Nothing is inferred: a value that cannot be detected is reported as ``unknown``.
"""

from __future__ import annotations

import platform
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class HardwareProfile:
    os_name: str
    os_version: str
    architecture: str
    python_version: str
    cpu_model: str
    cpu_cores_physical: int | None
    cpu_cores_logical: int | None
    ram_total_gb: float | None
    gpu_models: list[str]
    gpu_vram_gb: list[float | None]
    disk_free_gb: float | None
    disk_total_gb: float | None


def _run(command: list[str], timeout: float = 3.0) -> str | None:
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=timeout, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    return result.stdout.strip()


def _windows_gpu() -> tuple[list[str], list[float | None]]:
    if sys.platform != "win32":
        return [], []
    script = (
        "Get-CimInstance Win32_VideoController | "
        "Select-Object Name,AdapterRAM | ConvertTo-Json -Compress"
    )
    output = _run(["powershell.exe", "-NoProfile", "-Command", script], timeout=8.0)
    if not output:
        return [], []
    import json

    try:
        parsed = json.loads(output)
    except json.JSONDecodeError:
        return [], []
    items = parsed if isinstance(parsed, list) else [parsed]
    names = [str(item.get("Name", "unknown")) for item in items]
    vram = [
        round(item["AdapterRAM"] / (1024**3), 2) if item.get("AdapterRAM") else None for item in items
    ]
    return names, vram


def _ram_gb() -> float | None:
    if sys.platform == "win32":
        output = _run(["powershell.exe", "-NoProfile", "-Command", "(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory"])
        try:
            return round(int(output) / (1024**3), 1) if output else None
        except ValueError:
            return None
    try:
        import os

        return round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / (1024**3), 1)
    except (ValueError, OSError, AttributeError):
        return None


_cached: HardwareProfile | None = None


def collect(data_dir: Path, *, refresh: bool = False) -> HardwareProfile:
    """Collect the profile once per process; probing subprocesses is not cheap."""
    global _cached
    if _cached is not None and not refresh:
        return _cached
    _cached = _collect(data_dir)
    return _cached


def _collect(data_dir: Path) -> HardwareProfile:
    import os

    cpu_model = platform.processor() or "unknown"
    physical = None
    logical = os.cpu_count()
    if sys.platform == "win32":
        output = _run(["powershell.exe", "-NoProfile", "-Command", "(Get-CimInstance Win32_Processor).Name"])
        if output:
            cpu_model = output
        cores = _run(
            ["powershell.exe", "-NoProfile", "-Command", "(Get-CimInstance Win32_Processor).NumberOfCores"]
        )
        if cores and cores.isdigit():
            physical = int(cores)
    gpus, vram = _windows_gpu()
    try:
        usage = shutil.disk_usage(data_dir)
        free_gb = round(usage.free / (1024**3), 1)
        total_gb = round(usage.total / (1024**3), 1)
    except OSError:
        free_gb, total_gb = None, None
    return HardwareProfile(
        os_name=platform.system() or "unknown",
        os_version=platform.release() or "unknown",
        architecture=platform.machine() or "unknown",
        python_version=platform.python_version(),
        cpu_model=cpu_model,
        cpu_cores_physical=physical,
        cpu_cores_logical=logical,
        ram_total_gb=_ram_gb(),
        gpu_models=gpus,
        gpu_vram_gb=vram,
        disk_free_gb=free_gb,
        disk_total_gb=total_gb,
    )


def as_dict(profile: HardwareProfile) -> dict[str, object]:
    return asdict(profile)
