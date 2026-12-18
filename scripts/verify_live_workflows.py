"""Live verification of DYNAMISM workflows with local models.

Covers:
1. Scanned image-only PDF -> ingest -> PaddleOCR understanding -> CES evidence ->
   real reasoning model -> technical report PDF/DOCX -> human approval -> artifact download.
2. Multi-agent workflow on the same task with real local models through the Model Router.

The script only records what the live API returns. It never fakes a status.
"""

from __future__ import annotations

import io
import json
import sys
import time
from pathlib import Path
from typing import Any

import httpx

REPO = Path(__file__).resolve().parents[1]
BASE = "http://127.0.0.1:8000/api/v1"
CLIENT = httpx.Client(timeout=240.0)

TRANSFORMATION_TERMINAL = {
    "GENERATED",
    "GENERATED_WITH_WARNINGS",
    "PARTIALLY_GENERATED",
    "FAILED",
    "BLOCKED",
    "CANCELLED",
}
WORKFLOW_TERMINAL = {"SUCCEEDED", "PARTIALLY_SUCCEEDED", "FAILED", "BLOCKED", "CANCELLED"}


def check(response: httpx.Response, expected: int | tuple[int, ...] = 200) -> dict[str, Any]:
    allowed = (expected,) if isinstance(expected, int) else expected
    if response.status_code not in allowed:
        raise SystemExit(f"{response.request.method} {response.request.url} -> {response.status_code}: {response.text[:800]}")
    try:
        return response.json()
    except ValueError:
        return {"_raw": response.text[:400]}


def wait_for(label: str, fetch, predicate, timeout: float = 240.0, interval: float = 2.0):
    started = time.time()
    last: Any = None
    while time.time() - started < timeout:
        last = fetch()
        if predicate(last):
            return last
        time.sleep(interval)
    raise SystemExit(f"Timed out waiting for {label}. Last state: {json.dumps(last, default=str)[:900]}")


def scanned_report_pdf() -> bytes:
    from PIL import Image, ImageDraw, ImageFont

    image = Image.new("RGB", (1400, 760), "white")
    draw = ImageDraw.Draw(image)
    try:
        title_font = ImageFont.load_default(size=52)
        body_font = ImageFont.load_default(size=36)
    except TypeError:
        title_font = ImageFont.load_default()
        body_font = ImageFont.load_default()
    draw.text((50, 40), "SCANNED REPORT 2026", fill="black", font=title_font)
    lines = [
        "Quarterly revenue grew twelve percent",
        "Region North delivered 120 units",
        "Region South delivered 80 units",
        "Battery charging time is the main risk for night shifts",
        "The safety review approved a phased rollout for 40 units",
        "The Helix gripper arm reduced package damage by 18 percent",
    ]
    y = 150
    for line in lines:
        draw.text((50, y), line, fill="black", font=body_font)
        y += 85
    buffer = io.BytesIO()
    image.save(buffer, format="PDF")
    return buffer.getvalue()


def main() -> int:
    report: dict[str, Any] = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    project = check(CLIENT.post(f"{BASE}/projects", json={"name": f"Live workflow verification {int(time.time())}"}), 201)
    project_id = project["id"]
    report["project_id"] = project_id
    print("project", project_id)

    pdf_bytes = scanned_report_pdf()
    upload = check(
        CLIENT.post(
            f"{BASE}/uploads",
            files={"file": ("scanned_report_live.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
            data={"project_id": project_id},
        ),
        201,
    )
    task = check(
        CLIENT.post(
            f"{BASE}/tasks",
            json={
                "project_id": project_id,
                "title": "Scanned report technical report task",
                "objective": "Turn the scanned report into a technical report.",
                "inputs": [
                    {
                        "kind": "file",
                        "sha256": upload["sha256"],
                        "filename": upload["filename"],
                        "mime_type": upload["mime_type"],
                        "size_bytes": upload["size_bytes"],
                    }
                ],
            },
        ),
        201,
    )
    task_id = task["id"]
    report["task_id"] = task_id
    check(CLIENT.post(f"{BASE}/tasks/{task_id}/start"), 202)
    wait_for(
        "source ingestion",
        lambda: check(CLIENT.get(f"{BASE}/tasks/{task_id}/sources")),
        lambda body: bool(body.get("items"))
        and all(item.get("ingestion_status") in {"COMPLETED", "COMPLETED_WITH_WARNINGS"} for item in body.get("items", [])),
    )
    queued = check(CLIENT.post(f"{BASE}/tasks/{task_id}/understand", json={"force": False}))
    report["understand_queue"] = queued.get("status")
    understanding = wait_for(
        "task understanding",
        lambda: check(CLIENT.get(f"{BASE}/tasks/{task_id}/understanding")),
        lambda body: body.get("observation_count", 0) > 0
        and body.get("jobs", {}).get("running", 0) == 0
        and body.get("jobs", {}).get("queued", 0) == 0,
        timeout=240.0,
    )
    observations = check(CLIENT.get(f"{BASE}/tasks/{task_id}/observations"))
    report["understanding"] = {
        "observation_count": understanding.get("observation_count"),
        "by_type": understanding.get("by_type"),
        "by_modality": understanding.get("by_modality"),
        "job_status": understanding.get("jobs", {}).get("latest", {}).get("status"),
        "ocr_models": sorted({str(i.get("model_id")) for i in observations.get("items", []) if i.get("observation_type") in {"ocr_text", "page_ocr_text"}}),
        "ocr_text_sample": next((str(i.get("text"))[:200] for i in observations.get("items", []) if i.get("observation_type") == "ocr_text"), ""),
    }
    print("understanding", json.dumps(report["understanding"], default=str)[:600])

    # --- PDF -> technical report with real model, evidence, approval and downloads ----
    started = time.time()
    request = check(
        CLIENT.post(
            f"{BASE}/transformations",
            json={
                "project_id": project_id,
                "task_id": task_id,
                "request_text": "Create a technical report from the scanned report covering revenue growth, units, safety and operational risks.",
                "deliverable_ids": ["writ.technical_report"],
                "deliverable_formats": {"writ.technical_report": ["pdf", "docx"]},
                "audience": "TECHNICAL",
                "tone": "formal",
                "language": "en",
                "detail_level": "detailed",
                "objective": "analyse",
                "style": "neutral",
            },
        ),
        201,
    )
    transformation_id = request["id"]
    report["transformation_id"] = transformation_id
    final = wait_for(
        "transformation",
        lambda: check(CLIENT.get(f"{BASE}/transformations/{transformation_id}")),
        lambda body: body.get("status") in TRANSFORMATION_TERMINAL,
        timeout=300.0,
        interval=2.0,
    )
    report["transformation"] = {
        "status": final.get("status"),
        "warnings": final.get("warnings"),
        "timings": final.get("timings"),
        "source_refs": final.get("source_refs"),
        "output_count": final.get("output_count"),
        "artifact_count": final.get("artifact_count"),
        "wall_seconds": round(time.time() - started, 1),
    }
    outputs = final.get("outputs") or []
    report["transformation"]["outputs"] = [
        {
            "deliverable_id": out.get("deliverable_id"),
            "status": out.get("status"),
            "validation": out.get("validation"),
            "warnings": out.get("warnings"),
            "content_version_id": out.get("content_version_id"),
            "artifacts": [
                {"id": art.get("id"), "format": art.get("format"), "filename": art.get("filename"), "size_bytes": art.get("size_bytes")}
                for art in out.get("artifacts") or []
            ],
        }
        for out in outputs
    ]
    print("transformation", json.dumps(report["transformation"], default=str)[:900])

    report["approval"] = {}
    report["export"] = {}
    report["downloads"] = []
    if final.get("status") in {"GENERATED", "GENERATED_WITH_WARNINGS"}:
        version_ids = [str(out.get("content_version_id")) for out in outputs if out.get("content_version_id")]
        if version_ids:
            version_id = version_ids[0]
            approval_response = CLIENT.post(
                f"{BASE}/reviews/{version_id}/approve",
                json={"note": "Approved after human review of the validated technical report."},
            )
            approval_body = approval_response.json() if approval_response.headers.get("content-type", "").startswith("application/json") else {"raw": approval_response.text[:400]}
            report["approval"] = {
                "version_id": version_id,
                "http_status": approval_response.status_code,
                "status": approval_body.get("version", {}).get("status"),
                "current_approval": approval_body.get("current_approval"),
                "export_eligibility": approval_body.get("export_eligibility"),
                "detail": approval_body.get("detail") or approval_body.get("raw"),
            }
            if approval_response.status_code == 200:
                export_response = CLIENT.post(f"{BASE}/exports", json={"version_ids": [version_id], "formats": ["pdf", "docx"]})
                export_body = export_response.json() if export_response.headers.get("content-type", "").startswith("application/json") else {"raw": export_response.text[:400]}
                export_id = export_body.get("id") or export_body.get("export_id")
                export_detail = check(CLIENT.get(f"{BASE}/exports/{export_id}")) if export_id else {}
                download_response = CLIENT.get(f"{BASE}/exports/{export_id}/download") if export_id else None
                report["export"] = {
                    "http_status": export_response.status_code,
                    "export_id": export_id,
                    "status": export_detail.get("status"),
                    "formats": export_detail.get("formats"),
                    "error_code": export_detail.get("error_code"),
                    "error_detail": export_detail.get("error_detail"),
                    "download_http": download_response.status_code if download_response is not None else None,
                    "download_bytes": len(download_response.content) if download_response is not None else 0,
                    "zip_magic_ok": bool(download_response is not None and download_response.content[:2] == b"PK"),
                }
        artifact_ids = [art.get("id") for out in outputs for art in out.get("artifacts") or []]
        for artifact_id in artifact_ids:
            download = CLIENT.get(f"{BASE}/artifacts/{artifact_id}/download")
            report["downloads"].append(
                {
                    "artifact_id": artifact_id,
                    "http_status": download.status_code,
                    "bytes": len(download.content),
                    "magic_ok": download.content[:4] == b"%PDF" or download.content[:2] == b"PK",
                    "detail": None if download.status_code == 200 else download.text[:300],
                }
            )
        # Content preview for the first artifact, if available.
        if artifact_ids:
            preview = CLIENT.get(f"{BASE}/artifacts/{artifact_ids[0]}/preview")
            if preview.status_code == 200:
                payload = preview.json()
                report["preview_excerpt"] = str(payload.get("preview_text") or "")[:500]
    print("approval", json.dumps(report["approval"], default=str)[:400])
    print("export", json.dumps(report["export"], default=str)[:400])
    print("downloads", json.dumps(report["downloads"], default=str)[:400])

    # --- Multi-agent workflow with approval gate -------------------------------------
    started = time.time()
    workflow = check(
        CLIENT.post(
            f"{BASE}/workflows",
            json={
                "project_id": project_id,
                "task_id": task_id,
                "objective": "Analyse the scanned report and prepare a verified multi-agent technical analysis.",
                "focus": "revenue growth, delivered units, safety rollout and operational risks",
                "require_approval": True,
                "max_parallelism": 1,
            },
        ),
        201,
    )
    workflow_id = workflow["id"]
    report["workflow_id"] = workflow_id
    report["workflow_initial_status"] = workflow.get("status")
    if workflow.get("status") == "AWAITING_APPROVAL":
        check(CLIENT.post(f"{BASE}/workflows/{workflow_id}/approve"), 200)
    execute = CLIENT.post(f"{BASE}/workflows/{workflow_id}/execute")
    report["workflow_execute_http"] = execute.status_code
    if execute.status_code not in {200, 409}:
        report["workflow_execute_error"] = execute.text[:400]
    wf_final = wait_for(
        "workflow",
        lambda: check(CLIENT.get(f"{BASE}/workflows/{workflow_id}")),
        lambda body: body.get("status") in WORKFLOW_TERMINAL,
        timeout=300.0,
        interval=2.0,
    )
    tasks_payload = check(CLIENT.get(f"{BASE}/workflows/{workflow_id}/tasks"))
    report["workflow"] = {
        "status": wf_final.get("status"),
        "approval_state": wf_final.get("approval_state"),
        "task_counts": wf_final.get("task_counts"),
        "error_code": wf_final.get("error_code"),
        "error_detail": wf_final.get("error_detail"),
        "wall_seconds": round(time.time() - started, 1),
        "tasks": [
            {
                "task_key": t.get("task_key") or t.get("key"),
                "title": t.get("title") or t.get("name"),
                "status": t.get("status"),
                "agent_id": t.get("agent_id"),
                "model_id": t.get("model_id"),
                "error_code": t.get("error_code"),
            }
            for t in (tasks_payload.get("items") or tasks_payload.get("tasks") or [])
        ][:12],
    }
    print("workflow", json.dumps(report["workflow"], default=str)[:900])

    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    out_path = REPO / "benchmarks" / "results" / f"live-workflows-{stamp}.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    print("written", out_path)
    ok = (
        report["transformation"]["status"] in {"GENERATED", "GENERATED_WITH_WARNINGS"}
        and report.get("approval", {}).get("status") == "APPROVED"
        and report.get("export", {}).get("status") == "EXPORT_READY"
        and report.get("export", {}).get("zip_magic_ok") is True
        and report["workflow"]["status"] in {"SUCCEEDED", "PARTIALLY_SUCCEEDED"}
    )
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
