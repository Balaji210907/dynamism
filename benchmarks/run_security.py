"""Measure the latency of the Phase 10 security engines.

This script is a measurement, not a benchmark claim. It reports p50 and p95 for the
deterministic engines on synthetic input and prints one JSON object. It uses no model,
no network and no database.

    .venv/Scripts/python.exe benchmarks/run_security.py
"""

from __future__ import annotations

import io
import json
import statistics
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
for entry in (REPO_ROOT, REPO_ROOT / "apps" / "api"):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

from dynamism.services.security import classification, detection, disclosure, gate, inspection  # noqa: E402
from dynamism.services.security.verification import VerificationResult  # noqa: E402


def _docx_bytes() -> bytes:
    from docx import Document

    document = Document()
    for index in range(40):
        document.add_paragraph(f"Paragraph {index}: revenue was {100 + index} units at close.")
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _time(function, iterations: int) -> dict[str, float]:
    samples: list[float] = []
    for _ in range(iterations):
        started = time.perf_counter()
        function()
        samples.append((time.perf_counter() - started) * 1000)
    samples.sort()
    return {
        "p50_ms": round(statistics.median(samples), 3),
        "p95_ms": round(samples[min(len(samples) - 1, int(len(samples) * 0.95))], 3),
        "mean_ms": round(statistics.fmean(samples), 3),
        "max_ms": round(samples[-1], 3),
    }


def main() -> None:
    text = (
        "Contact alice@example.com or +44 20 7946 0958. Card 4111 1111 1111 1111. "
        "Host 10.1.2.3 and db.internal. Key sk-abcdefghijklmnop1234. "
    ) * 60
    markdown = ("# Summary\n\nRevenue was 120 units at the close.\n\n" * 50).encode()
    docx = _docx_bytes()
    detections = detection.scan_text(text)
    inspection_result = inspection.inspect_bytes("md", markdown)
    verification = VerificationResult("VERIFIED", {}, [], {}, True)

    report = {
        "policy_version": classification.POLICY_VERSION,
        "iterations": 100,
        "detection_ms": _time(lambda: detection.scan_text(text), 100),
        "classification_ms": _time(
            lambda: classification.classify_text(text, current="INTERNAL"), 100
        ),
        "disclosure_ms": _time(
            lambda: disclosure.evaluate(
                text, audience="PUBLIC", classification="INTERNAL", detections=detections
            ),
            100,
        ),
        "inspection_markdown_ms": _time(
            lambda: inspection.inspect_bytes("md", markdown), 100
        ),
        "inspection_docx_ms": _time(lambda: inspection.inspect_bytes("docx", docx), 50),
        "gate_ms": _time(
            lambda: gate.evaluate_gate(
                authorized=True,
                project_access=True,
                audience="PUBLIC",
                classification="INTERNAL",
                disclosure_action="ALLOW",
                inspection=inspection_result,
                verification=verification,
                integrity_ok=True,
            ),
            100,
        ),
        "input_text_chars": len(text),
        "docx_bytes": len(docx),
        "note": "Single local process, no database. These numbers are indicative, not a guarantee.",
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
