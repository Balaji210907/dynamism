"""Live verification of the local model ecosystem against a running DYNAMISM stack.

Exercises real endpoints only: upload -> ingest -> PaddleOCR understanding (through the
Model Router), embeddings + reranked retrieval + retrieval evaluation, and the new
evaluation/principal/settings listings. It creates a fresh project and leaves its data in
place for inspection.

Run with the production stack up:
    .venv/Scripts/python scripts/verify_model_ecosystem.py
"""

from __future__ import annotations

import io
import json
import sys
import time
from typing import Any

import httpx

BASE = "http://127.0.0.1:8000/api/v1"
REPO = __import__("pathlib").Path(__file__).resolve().parents[1]
CLIENT = httpx.Client(timeout=60.0)


def check(response: httpx.Response, expected: int = 200) -> dict[str, Any]:
    if response.status_code != expected:
        raise SystemExit(f"{response.request.method} {response.request.url} -> {response.status_code}: {response.text[:400]}")
    return response.json()


def wait_for(label: str, fetch, predicate, timeout: float = 150.0, interval: float = 1.5):
    started = time.time()
    last = None
    while time.time() - started < timeout:
        last = fetch()
        if predicate(last):
            return last
        time.sleep(interval)
    raise SystemExit(f"Timed out waiting for {label}. Last state: {json.dumps(last, default=str)[:500]}")


def upload(project_id: str, filename: str, data: bytes, mime: str) -> dict[str, Any]:
    return check(
        CLIENT.post(f"{BASE}/uploads", files={"file": (filename, io.BytesIO(data), mime)}, data={"project_id": project_id}),
        201,
    )


def file_input(uploaded: dict[str, Any]) -> dict[str, Any]:
    return {
        "kind": "file",
        "sha256": uploaded["sha256"],
        "filename": uploaded["filename"],
        "mime_type": uploaded["mime_type"],
        "size_bytes": uploaded["size_bytes"],
    }


def image_only_pdf() -> bytes:
    from PIL import Image, ImageDraw

    image = Image.new("RGB", (900, 420), "white")
    draw = ImageDraw.Draw(image)
    draw.text((40, 60), "SCANNED REPORT 2026", fill="black", font_size=48)
    draw.text((40, 160), "Quarterly revenue grew twelve percent", fill="black", font_size=34)
    draw.text((40, 240), "Region North delivered 120 units", fill="black", font_size=34)
    buffer = io.BytesIO()
    image.save(buffer, format="PDF")
    return buffer.getvalue()


def main() -> int:
    report: dict[str, Any] = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    project = check(CLIENT.post(f"{BASE}/projects", json={"name": f"Ecosystem verification {int(time.time())}"}), 201)
    project_id = project["id"]
    report["project_id"] = project_id
    print("project", project_id)

    # --- OCR pipeline: image with text + image-only PDF -------------------------------
    png = (REPO / "ocr_probe.png").read_bytes()
    image_upload = upload(project_id, "ocr_probe.png", png, "image/png")
    pdf_upload = upload(project_id, "scanned_report.pdf", image_only_pdf(), "application/pdf")
    task = check(
        CLIENT.post(
            f"{BASE}/tasks",
            json={
                "project_id": project_id,
                "title": "OCR verification task",
                "objective": "Extract text from the uploaded image and scanned PDF.",
                "inputs": [
                    {"kind": "prompt", "text": "Extract the visible text.", "text_role": "instruction"},
                    file_input(image_upload),
                    file_input(pdf_upload),
                ],
            },
        ),
        201,
    )
    task_id = task["id"]
    report["ocr_task_id"] = task_id
    check(CLIENT.post(f"{BASE}/tasks/{task_id}/start"), 202)

    def sources_ready():
        return check(CLIENT.get(f"{BASE}/tasks/{task_id}/sources"))

    wait_for(
        "source ingestion",
        sources_ready,
        lambda body: len(body.get("items", [])) >= 2
        and all(item.get("ingestion_status") in {"COMPLETED", "COMPLETED_WITH_WARNINGS"} for item in body.get("items", [])),
    )

    check(CLIENT.post(f"{BASE}/tasks/{task_id}/understand", json={"force": True}), 200)

    def observation_state():
        return check(CLIENT.get(f"{BASE}/tasks/{task_id}/observations"))

    observations = wait_for(
        "OCR observations",
        observation_state,
        lambda body: (
            "DYNAMISM OCR test 2026" in "\n".join(str(i.get("text") or "") for i in body.get("items", []) if str(i.get("model_id") or "").startswith("paddleocr"))
            and "SCANNED REPORT 2026" in "\n".join(str(i.get("text") or "") for i in body.get("items", []) if str(i.get("model_id") or "").startswith("paddleocr"))
        ),
        timeout=180.0,
    )
    paddle_items = [item for item in observations["items"] if str(item.get("model_id") or "").startswith("paddleocr")]
    models_seen = sorted({str(item.get("model_id")) for item in observations["items"] if item.get("model_id")})
    ocr_text = "\n".join(str(item.get("text") or "") for item in paddle_items)
    report["ocr"] = {
        "observations": len(observations["items"]),
        "paddleocr_observations": len(paddle_items),
        "models_seen": models_seen,
        "expected_png_text_found": "DYNAMISM OCR test 2026" in ocr_text,
        "expected_pdf_text_found": "SCANNED REPORT 2026" in ocr_text,
        "sample": paddle_items[0] if paddle_items else None,
    }
    print("ocr", json.dumps(report["ocr"], default=str)[:700])

    # --- RAG: index, embeddings, reranked search, evaluation -------------------------
    source_text = (
        "Acme Robotics builds warehouse automation cells in Pune. "
        "The Helix gripper arm reduced package damage by 18 percent during the Q3 2026 pilot. "
        "Battery charging time remains the main operational risk for night shifts. "
        "The safety review approved a phased rollout for 40 units."
    )
    rag_task = check(
        CLIENT.post(
            f"{BASE}/tasks",
            json={
                "project_id": project_id,
                "title": "RAG verification task",
                "objective": "Index and retrieve facts.",
                "inputs": [{"kind": "prompt", "text": source_text, "text_role": "source"}],
            },
        ),
        201,
    )
    rag_task_id = rag_task["id"]
    report["rag_task_id"] = rag_task_id
    check(CLIENT.post(f"{BASE}/tasks/{rag_task_id}/start"), 202)
    wait_for(
        "RAG task ingestion",
        lambda: check(CLIENT.get(f"{BASE}/tasks/{rag_task_id}/sources")),
        lambda body: bool(body.get("items")) and all(item.get("ingestion_status") in {"COMPLETED", "COMPLETED_WITH_WARNINGS"} for item in body.get("items", [])),
    )

    index = check(CLIENT.post(f"{BASE}/rag/index", json={"project_id": project_id, "task_id": rag_task_id, "embed": True}))
    report["index"] = {
        "chunks_indexed": index.get("chunks_indexed"),
        "embedding_used": index.get("embedding_used"),
        "embedding_model": index.get("embedding_model"),
        "embedding_error": index.get("embedding_error"),
    }
    print("index", report["index"])

    query = "which operational risk affects night shifts?"
    reranked = check(
        CLIENT.post(f"{BASE}/rag/search", json={"query": query, "project_id": project_id, "task_id": rag_task_id, "scopes": ["source", "project"], "top_k": 3, "rerank": True})
    )
    keyword = check(
        CLIENT.post(f"{BASE}/rag/search", json={"query": query, "project_id": project_id, "task_id": rag_task_id, "scopes": ["source", "project"], "top_k": 3, "rerank": False})
    )
    report["search"] = {
        "retrieval_mode": reranked.get("retrieval_mode"),
        "embedding_used": reranked.get("embedding_used"),
        "rerank_applied": reranked.get("rerank_applied"),
        "rerank_model": reranked.get("rerank_model"),
        "rerank_error": reranked.get("rerank_error"),
        "top_text_reranked": (reranked["items"][0]["text"][:120] if reranked.get("items") else None),
        "rerank_scores": [item.get("rerank_score") for item in reranked.get("items", [])],
        "top_text_without_rerank": (keyword["items"][0]["text"][:120] if keyword.get("items") else None),
    }
    print("search", json.dumps(report["search"])[:700])

    evaluation = check(
        CLIENT.post(
            f"{BASE}/rag/evaluate",
            json={
                "project_id": project_id,
                "task_id": rag_task_id,
                "scopes": ["source", "project"],
                "rerank": True,
                "top_k": 3,
                "cases": [
                    {"query": "package damage reduction Helix gripper", "expected_keywords": ["helix", "damage", "package"]},
                    {"query": "operational risk night shifts", "expected_keywords": ["risk", "night"]},
                    {"query": "cafeteria lunch menu", "expected_keywords": ["cafeteria", "menu"]},
                ],
            },
        )
    )
    report["evaluation"] = {"summary": evaluation.get("summary"), "rerank_applied": evaluation.get("rerank_applied"), "modes": evaluation.get("retrieval_modes")}
    print("evaluation", json.dumps(report["evaluation"]))

    # --- New Control Center endpoints ------------------------------------------------
    principals = check(CLIENT.get(f"{BASE}/security/principals"))
    evaluations = check(CLIENT.get(f"{BASE}/evaluations"))
    models = check(CLIENT.get(f"{BASE}/models"))
    registry = check(CLIENT.get(f"{BASE}/models/capabilities"))
    report["control_center"] = {
        "principals_mode": principals.get("mode"),
        "principals_count": principals.get("count"),
        "stored_benchmark_runs": evaluations.get("count"),
        "registered_models": [{"id": m["id"], "state": m["state"], "capabilities": m["capabilities"]} for m in models.get("models", [])],
        "available_capabilities": sorted((registry.get("capabilities") or {}).keys()),
    }
    print("control_center", json.dumps(report["control_center"])[:900])

    out = REPO / "benchmarks" / "results" / f"ecosystem-verification-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("written", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
