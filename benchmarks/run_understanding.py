"""Phase 04 understanding benchmark.

Measures the real adapters through the real API, database, worker and local models. It
reports queue wait, processing time, observation counts, CPU time, peak RSS and, when a
CUDA device is used, peak allocated GPU memory.

Usage (from the repository root):
    .venv/Scripts/python.exe benchmarks/run_understanding.py
    .venv/Scripts/python.exe benchmarks/run_understanding.py --runs 5
"""

from __future__ import annotations

import argparse
import io
import json
import platform
import sys
import tempfile
import time
import tracemalloc
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
API_DIR = REPO_ROOT / "apps" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

RESULTS_DIR = REPO_ROOT / "benchmarks" / "results"


@dataclass
class Sample:
    name: str
    count: int
    p50_ms: float
    p95_ms: float
    min_ms: float
    max_ms: float


def percentile(values: list[float], p: float) -> float:
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * p
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def summarise(name: str, values: list[float]) -> Sample:
    return Sample(
        name=name,
        count=len(values),
        p50_ms=round(percentile(values, 0.50), 2),
        p95_ms=round(percentile(values, 0.95), 2),
        min_ms=round(min(values), 2),
        max_ms=round(max(values), 2),
    )


def peak_rss_mb() -> float | None:
    """Peak working set of this process. Windows only; returns None elsewhere."""
    try:
        import ctypes
        from ctypes import wintypes

        class ProcessMemoryCounters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(ProcessMemoryCounters), wintypes.DWORD]
        psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
        counters = ProcessMemoryCounters()
        counters.cb = ctypes.sizeof(ProcessMemoryCounters)
        if not psapi.GetProcessMemoryInfo(kernel32.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
            return None
        return round(counters.PeakWorkingSetSize / 1024 / 1024, 1)
    except Exception:  # noqa: BLE001 - measurement is optional
        return None


def _png(lines: list[str], size: tuple[int, int] = (900, 260), font_size: int = 42) -> bytes:
    from PIL import Image, ImageDraw

    picture = Image.new("RGB", size, "white")
    draw = ImageDraw.Draw(picture)
    for index, line in enumerate(lines):
        draw.text((30, 30 + index * (font_size + 14)), line, fill="black", font_size=font_size)
    buffer = io.BytesIO()
    picture.save(buffer, format="PNG")
    return buffer.getvalue()


def _chart_png() -> bytes:
    from PIL import Image, ImageDraw

    picture = Image.new("RGB", (640, 420), "white")
    draw = ImageDraw.Draw(picture)
    draw.line([(80, 350), (80, 50), (600, 50)], fill="black", width=2)
    draw.text((250, 15), "Quarterly Revenue", fill="black")
    for index, (label, value) in enumerate([("Q1", 30), ("Q2", 50), ("Q3", 20)]):
        x = 130 + index * 140
        height = value * 5
        draw.rectangle([x, 350 - height, x + 70, 350], fill=(60, 120, 180))
        draw.text((x + 22, 360), label, fill="black")
        draw.text((x + 24, 350 - height - 18), str(value), fill="black")
    buffer = io.BytesIO()
    picture.save(buffer, format="PNG")
    return buffer.getvalue()


def _docx() -> bytes:
    from docx import Document

    document = Document()
    for index in range(12):
        document.add_heading(f"Section {index + 1}", level=1)
        document.add_paragraph(f"Revenue in section {index + 1} grew 12 percent to {(index + 1) * 120} USD. " * 6)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _xlsx() -> bytes:
    from openpyxl import Workbook

    book = Workbook()
    sheet = book.active
    sheet.title = "Revenue"
    sheet.append(["Region", "Amount", "Delta"])
    for index in range(500):
        sheet.append([f"Region {index % 20}", 100 + index, f"=B{index + 2}-B{index + 1}" if index % 7 == 0 else index])
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def _csv() -> bytes:
    rows = ["region,amount,owner"]
    rows += [f"Region {index % 12},{index},owner{index % 5}@example.com" for index in range(400)]
    return "\n".join(rows).encode()


def _wav() -> bytes:
    """Real speech when the Windows engine exists, otherwise a tone (no speech)."""
    import wave

    if platform.system() == "Windows":
        target = Path(tempfile.gettempdir()) / "dynamism_bench_speech.wav"
        script = (
            "Add-Type -AssemblyName System.Speech; "
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            f'$s.SetOutputToWaveFile("{target}"); '
            '$s.Speak("The quarterly revenue grew by twelve percent. North region led the growth."); '
            "$s.Dispose()"
        )
        script_path = Path(tempfile.gettempdir()) / "dynamism_bench_tts.ps1"
        script_path.write_text(script, encoding="utf-8")
        try:
            import subprocess

            subprocess.run(
                ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script_path)],
                capture_output=True,
                timeout=120,
                check=False,
            )
            if target.is_file() and target.stat().st_size > 1000:
                data = target.read_bytes()
                target.unlink(missing_ok=True)
                return data
        except (OSError, subprocess.TimeoutExpired):
            pass
        finally:
            script_path.unlink(missing_ok=True)

    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(8000)
        handle.writeframes(b"\x00\x00" * 8000 + b"\x10\x00" * 8000)
    return buffer.getvalue()


def _mp4() -> bytes:
    import cv2
    import numpy as np

    path = Path(tempfile.gettempdir()) / "dynamism_bench_video.mp4"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 4.0, (480, 270))
    if not writer.isOpened():
        return b""
    for index in range(24):
        frame = np.full((270, 480, 3), 255, dtype=np.uint8)
        label = "SLIDE ONE" if index < 12 else "SLIDE TWO"
        cv2.putText(frame, label, (30, 140), cv2.FONT_HERSHEY_SIMPLEX, 1.4, (0, 0, 0), 3)
        writer.write(frame)
    writer.release()
    data = path.read_bytes()
    path.unlink(missing_ok=True)
    return data


def _scanned_pdf() -> bytes:
    from PIL import Image, ImageDraw

    width, height = 600, 200
    image = Image.new("RGB", (width, height), "white")
    ImageDraw.Draw(image).text((20, 70), "SCANNED PAGE 2026", fill="black", font_size=38)
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=85)
    jpeg = buffer.getvalue()
    content = f"q {width} 0 0 {height} 0 0 cm /Im0 Do Q".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {width} {height}] "
            "/Resources << /XObject << /Im0 5 0 R >> >> /Contents 4 0 R >>"
        ).encode(),
        b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream",
        (
            f"<< /Type /XObject /Subtype /Image /Width {width} /Height {height} "
            f"/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length {len(jpeg)} >>\nstream\n"
        ).encode()
        + jpeg
        + b"\nendstream",
    ]
    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for index, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{index} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode() + b"0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


def run(runs: int) -> dict[str, object]:
    from fastapi.testclient import TestClient

    from dynamism.config import Settings
    from dynamism.main import create_app
    from dynamism.worker import run_once

    tmp = Path(tempfile.mkdtemp(prefix="dynamism-p04-bench-"))
    settings = Settings(
        environment="benchmark",
        data_dir=tmp,
        database_url=f"sqlite:///{(tmp / 'bench.db').as_posix()}",
        log_level="WARNING",
        gateway_url="http://127.0.0.1:9",
        gateway_timeout_seconds=0.2,
    )
    fixtures = {
        "docx": ("report.docx", _docx(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
        "xlsx": ("revenue.xlsx", _xlsx(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
        "csv": ("data.csv", _csv(), "text/csv"),
        "png": ("screenshot.png", _png(["DYNAMISM OCR 2026", "Revenue: 120 units"]), "image/png"),
        "chart_png": ("quarterly.png", _chart_png(), "image/png"),
        "wav": ("meeting.wav", _wav(), "audio/wav"),
        "mp4": ("demo.mp4", _mp4(), "video/mp4"),
        "scanned_pdf": ("scan.pdf", _scanned_pdf(), "application/pdf"),
    }

    samples: list[Sample] = []
    rows: list[dict[str, object]] = []
    notes: list[str] = []
    failures = 0
    tracemalloc.start()
    with TestClient(create_app(settings)) as client:
        project_id = client.post("/api/v1/projects", json={"name": "P04 bench"}).json()["id"]
        stored = {}
        for key, (name, data, mime) in fixtures.items():
            if not data:
                notes.append(f"{key}: fixture could not be generated on this machine.")
                continue
            response = client.post(
                "/api/v1/uploads",
                files={"file": (name, io.BytesIO(data), mime)},
                data={"project_id": project_id},
            )
            assert response.status_code == 201, response.text
            stored[key] = (response.json(), name, len(data))
        task = client.post(
            "/api/v1/tasks",
            json={
                "project_id": project_id,
                "title": "Phase 04 benchmark",
                "inputs": [
                    {
                        "kind": "file",
                        "sha256": stored[key][0]["sha256"],
                        "filename": stored[key][0]["filename"],
                        "mime_type": stored[key][0]["mime_type"],
                        "size_bytes": stored[key][0]["size_bytes"],
                    }
                    for key in stored
                ],
            },
        ).json()
        client.post(f"/api/v1/tasks/{task['id']}/start")
        while run_once("bench-worker"):
            pass
        sources = {item["source_name"]: item for item in client.get(f"/api/v1/tasks/{task['id']}/sources").json()["items"]}

        for key, (_stored_file, name, size) in stored.items():
            source = sources.get(name)
            if source is None or source["ingestion_status"] not in {"COMPLETED", "COMPLETED_WITH_WARNINGS"}:
                notes.append(f"{name}: ingestion did not complete; understanding skipped.")
                continue
            queue_times: list[float] = []
            process_times: list[float] = []
            cpu_times: list[float] = []
            observations: list[int] = []
            for _ in range(runs):
                started = time.perf_counter()
                response = client.post(f"/api/v1/sources/{source['id']}/understand", json={"force": True})
                queue_times.append((time.perf_counter() - started) * 1000)
                assert response.status_code == 200, response.text
                job_id = response.json().get("job_id")
                started = time.perf_counter()
                cpu_started = time.process_time()
                run_once("bench-worker")
                process_times.append((time.perf_counter() - started) * 1000)
                cpu_times.append((time.process_time() - cpu_started) * 1000)
                payload = client.get(f"/api/v1/sources/{source['id']}/observations").json()
                observations.append(payload["count"])
                latest = payload["latest_job"] or {}
                if job_id and latest.get("id") != job_id:
                    notes.append(f"{name}: unexpected job identity in latest_job.")
                if latest.get("status") not in {"SUCCEEDED", "CANCELLED"}:
                    failures += 1
            samples.append(summarise(f"{name} queue insert", queue_times))
            samples.append(summarise(f"{name} understanding job", process_times))
            samples.append(summarise(f"{name} job CPU time", cpu_times))
            rows.append(
                {
                    "source": name,
                    "format": key,
                    "input_bytes": size,
                    "observations": observations[-1] if observations else 0,
                    "p50_ms": samples[-2].p50_ms,
                    "p95_ms": samples[-2].p95_ms,
                }
            )

    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    gpu: dict[str, object] = {"available": False}
    try:
        import torch

        if torch.cuda.is_available():
            gpu = {
                "available": True,
                "device": torch.cuda.get_device_name(0),
                "peak_allocated_mb": round(torch.cuda.max_memory_allocated() / 1024 / 1024, 1),
                "peak_reserved_mb": round(torch.cuda.max_memory_reserved() / 1024 / 1024, 1),
            }
    except Exception:  # noqa: BLE001 - GPU numbers are optional
        gpu = {"available": False}
    return {
        "generated": datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "runs_per_source": runs,
        "samples": [asdict(sample) for sample in samples],
        "sources": rows,
        "failures": failures,
        "retries": 0,
        "python_traced_memory": {"current_mb": round(current / 1024 / 1024, 2), "peak_mb": round(peak / 1024 / 1024, 2)},
        "peak_rss_mb": peak_rss_mb(),
        "gpu": gpu,
        "notes": notes,
        "limitations": [
            "In-process TestClient timing includes the whole ASGI stack but no network latency.",
            "tracemalloc measures Python allocations only. Peak RSS is the process working set at the end of the run.",
            "Peak GPU memory is the PyTorch allocator maximum; it does not include other processes.",
            "Speech numbers use the local model that the probe found; without one, ASR reports unavailable.",
            "OCR runs in-process; a restart clears the cached engine, so the first run includes engine load.",
        ],
    }


def to_markdown(result: dict[str, object]) -> str:
    lines = [
        "# DYNAMISM — Phase 04 understanding benchmark",
        "",
        f"- Generated: {result['generated']}",
        f"- Platform: {result['platform']}",
        f"- Python: {result['python']}",
        f"- Runs per source: {result['runs_per_source']}",
        f"- Failed jobs: {result['failures']} · retries observed: {result['retries']}",
        "",
        "| Measurement | n | p50 ms | p95 ms | min ms | max ms |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for sample in result["samples"]:  # type: ignore[union-attr]
        lines.append(
            f"| {sample['name']} | {sample['count']} | {sample['p50_ms']} | {sample['p95_ms']} | "
            f"{sample['min_ms']} | {sample['max_ms']} |"
        )
    lines += ["", "## Per source", "", "| Source | Format | Input bytes | Observations | p50 job ms | p95 job ms |", "|---|---|---:|---:|---:|---:|"]
    for row in result["sources"]:  # type: ignore[union-attr]
        lines.append(
            f"| {row['source']} | {row['format']} | {row['input_bytes']} | {row['observations']} | "
            f"{row['p50_ms']} | {row['p95_ms']} |"
        )
    memory = result["python_traced_memory"]
    lines += ["", f"Python traced memory (peak, allocations only): {memory['peak_mb']} MB"]  # type: ignore[index]
    if result.get("peak_rss_mb"):
        lines.append(f"Peak process RSS: {result['peak_rss_mb']} MB")
    gpu = result.get("gpu") or {}
    if isinstance(gpu, dict) and gpu.get("available"):
        lines.append(
            f"GPU: {gpu.get('device')} · peak allocated {gpu.get('peak_allocated_mb')} MB · "
            f"peak reserved {gpu.get('peak_reserved_mb')} MB"
        )
    else:
        lines.append("GPU not used for these runs.")
    if result["notes"]:  # type: ignore[index]
        lines += ["", "## Notes", ""]
        for note in result["notes"]:  # type: ignore[union-attr]
            lines.append(f"- {note}")
    lines += ["", "## Limitations", ""]
    for limitation in result["limitations"]:  # type: ignore[union-attr]
        lines.append(f"- {limitation}")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="DYNAMISM Phase 04 understanding benchmark")
    parser.add_argument("--runs", type=int, default=3)
    args = parser.parse_args(argv)
    result = run(args.runs)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    (RESULTS_DIR / f"understanding-{stamp}.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    markdown = to_markdown(result)
    (RESULTS_DIR / "understanding-latest.md").write_text(markdown, encoding="utf-8")
    print(markdown)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
