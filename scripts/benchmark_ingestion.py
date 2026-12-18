"""Local Phase 03 ingestion benchmark.

This measures this machine and this implementation only. It makes no competitor claim.
Run from the repository root:

    PYTHONPATH=apps/api .venv/Scripts/python.exe scripts/benchmark_ingestion.py
"""

from __future__ import annotations

import io
import json
import statistics
import tempfile
import time
from pathlib import Path

from fastapi.testclient import TestClient

from dynamism.config import Settings
from dynamism.main import create_app
from dynamism.services.ingestion.registry import FORMATS


def _pdf(text: str) -> bytes:
    content = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("latin-1", errors="replace")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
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


def _docx() -> bytes:
    from docx import Document

    document = Document()
    document.add_heading("Findings", level=1)
    for index in range(120):
        document.add_paragraph(f"Paragraph {index}: revenue grew twelve percent in the quarter.")
    table = document.add_table(rows=10, cols=4)
    for row in range(10):
        for col in range(4):
            table.cell(row, col).text = f"R{row}C{col}"
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _xlsx() -> bytes:
    from openpyxl import Workbook

    book = Workbook()
    sheet = book.active
    sheet.title = "Revenue"
    sheet.append(["Region", "Amount", "Delta", "Note"])
    for index in range(1500):
        sheet.append([f"Region {index % 20}", index * 10, index % 7, "text"])
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def _csv() -> bytes:
    lines = ["region,amount,note"]
    lines += [f"Region {index % 20},{index * 10},text" for index in range(4000)]
    return ("\n".join(lines)).encode()


def _png() -> bytes:
    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", (1200, 800), (21, 94, 239)).save(buffer, format="PNG")
    return buffer.getvalue()


def _mp4() -> bytes:
    import struct

    def box(kind: bytes, payload: bytes) -> bytes:
        return struct.pack(">I", 8 + len(payload)) + kind + payload

    ftyp = box(b"ftyp", b"isom" + struct.pack(">I", 512) + b"isomiso2")
    mvhd = box(
        b"mvhd",
        b"\x00\x00\x00\x00" + struct.pack(">I", 0) + struct.pack(">I", 0) + struct.pack(">I", 1000) + struct.pack(">I", 5000) + b"\x00" * 80,
    )
    return ftyp + box(b"moov", mvhd)


def run_once() -> bool:
    from dynamism.worker import run_once as worker_once

    return worker_once("benchmark-worker")


def main() -> int:
    root = Path(tempfile.mkdtemp(prefix="dynamism-bench-"))
    settings = Settings(
        environment="benchmark",
        data_dir=root / "data",
        database_url=f"sqlite:///{(root / 'bench.db').as_posix()}",
        log_level="ERROR",
        gateway_url="http://127.0.0.1:9",
        gateway_timeout_seconds=0.2,
    )
    app = create_app(settings)
    pdf = _pdf("Benchmark report text.")
    docx = _docx()
    xlsx = _xlsx()
    csv = _csv()
    png = _png()
    mp4 = _mp4()
    payloads = [
        ("report.pdf", pdf, "application/pdf"),
        ("report.docx", docx, "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
        ("revenue.xlsx", xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
        ("data.csv", csv, "text/csv"),
        ("image.png", png, "image/png"),
        ("clip.mp4", mp4, "video/mp4"),
    ]
    results: dict[str, object] = {"machine": {"python": __import__("platform").python_version()}, "runs": []}
    formats = {spec.id: spec.support for spec in FORMATS}
    results["registry"] = {
        "formats": len(FORMATS),
        "full": sum(1 for value in formats.values() if value == "full"),
        "metadata": sum(1 for value in formats.values() if value == "metadata"),
        "unsupported": sum(1 for value in formats.values() if value == "unsupported"),
    }

    with TestClient(app) as client:
        for iteration in range(2):
            project = client.post("/api/v1/projects", json={"name": f"Bench {iteration}"}).json()
            uploads = []
            upload_ms: list[float] = []
            upload_bytes = 0
            for name, data, mime in payloads:
                started = time.perf_counter()
                response = client.post(
                    "/api/v1/uploads",
                    files={"file": (name, io.BytesIO(data), mime)},
                    data={"project_id": project["id"]},
                )
                elapsed = (time.perf_counter() - started) * 1000
                assert response.status_code == 201, response.text
                upload_ms.append(elapsed)
                upload_bytes += len(data)
                stored = response.json()
                uploads.append(
                    {
                        "kind": "file",
                        "sha256": stored["sha256"],
                        "filename": stored["filename"],
                        "mime_type": stored["mime_type"],
                        "size_bytes": stored["size_bytes"],
                    }
                )
            deadline = time.perf_counter() + 20
            while time.perf_counter() < deadline:
                health = client.get("/api/v1/health").json()
                if health["components"]["worker"]["status"] == "ok":
                    break
                time.sleep(0.2)

            task_started = time.perf_counter()
            task = client.post(
                "/api/v1/tasks",
                json={
                    "project_id": project["id"],
                    "title": "Benchmark ingestion",
                    "inputs": [{"kind": "prompt", "text": "Summarise these sources.", "text_role": "instruction"}, *uploads],
                },
            ).json()
            start_response = client.post(f"/api/v1/tasks/{task['id']}/start")
            assert start_response.status_code == 202, start_response.text
            queue_wait = time.perf_counter() - task_started
            jobs: list[float] = []
            ingest_started = time.perf_counter()
            while time.perf_counter() - ingest_started < 180:
                before = time.perf_counter()
                worked = run_once()
                if not worked:
                    break
                jobs.append((time.perf_counter() - before) * 1000)
            total = time.perf_counter() - ingest_started
            sources = client.get(f"/api/v1/tasks/{task['id']}/sources").json()
            task_state = client.get(f"/api/v1/tasks/{task['id']}").json()
            results["runs"].append(
                {
                    "upload_ms": round(statistics.median(upload_ms), 2),
                    "upload_total_ms": round(sum(upload_ms), 2),
                    "upload_throughput_mb_s": round((upload_bytes / (1024 * 1024)) / max(sum(upload_ms) / 1000, 0.001), 2),
                    "queue_wait_ms": round(queue_wait * 1000, 2),
                    "source_jobs_ms": [round(value, 2) for value in jobs],
                    "total_ingestion_ms": round(total * 1000, 2),
                    "sources": sources["summary"]["sources"],
                    "content_chars": sources["summary"]["content_chars"],
                    "task_status": task_state["status"],
                    "task_bytes": sum(item["size_bytes"] for item in uploads),
                }
            )
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
