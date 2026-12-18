"""Integration tests for the local model ecosystem additions.

Covers the gateway rerank/OCR routes with a labelled fake adapter, the RAG retrieval
evaluation endpoint with real arithmetic, the principal listing endpoint and the stored
evaluation listing. No test claims real model inference.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from services.model_gateway.app import create_app

from phase07_helpers import make_project

ECOSYSTEM_REGISTRY = """
registry_version: 2
runtime:
  primary: fake
  endpoint: http://127.0.0.1:11434
  approved_adapters: [fake]
limits:
  max_concurrent: 1
  queue_depth: 4
  interactive_deadline_ms: 5000
  normal_deadline_ms: 10000
models:
  - id: mdl_fake_rerank
    name: fake-rerank
    runtime: fake
    runtime_ref: fake-rerank
    capabilities: [reranking]
    context_window: 4096
    licence: "test"
    licence_review: done
  - id: mdl_fake_ocr
    name: fake-ocr
    runtime: fake
    runtime_ref: fake-ocr
    capabilities: [ocr]
    context_window: 4096
    licence: "test"
    licence_review: done
"""


class FakeEcosystemAdapter:
    name = "fake"
    supports_rerank = True
    supports_ocr = True
    supports_generate = False
    supports_stream = False
    supports_embed = False
    supports_unload = False

    def health(self):
        return {"status": "ok", "detail": "fake ready", "installed": ["fake-rerank", "fake-ocr"]}

    def installed(self):
        return ["fake-rerank", "fake-ocr"]

    def describe(self, model_name):
        return {"digest": None, "family": "fake", "quantization": "none", "context_window": 4096, "licence": "test", "capabilities": []}

    def rerank(self, model, query, documents, *, timeout, top_n=None):
        scored = [{"index": i, "logit": float(len(doc)), "score": round(len(doc) / 100.0, 4)} for i, doc in enumerate(documents)]
        scored.sort(key=lambda item: -item["score"])
        return scored[:top_n] if top_n else scored

    def ocr(self, model, image_base64, *, filename="image.png", mode="ocr", lang="en", timeout=180.0):
        return {"engine": "FakeOCR", "mode": mode, "blocks": [{"text": "hello", "score": 0.9, "box": [[0, 0], [10, 0], [10, 5], [0, 5]]}], "text": "hello"}


@pytest.fixture()
def ecosystem_gateway(tmp_path: Path):
    registry = tmp_path / "registry.yaml"
    registry.write_text(ECOSYSTEM_REGISTRY, encoding="utf-8")
    log_path = tmp_path / "requests.jsonl"
    app = create_app(
        registry_path=registry,
        state_path=tmp_path / "state.json",
        adapters={"fake": FakeEcosystemAdapter()},
        log_path=log_path,
    )
    with TestClient(app) as client:
        yield client, log_path


def test_gateway_rerank_route_uses_registered_reranker(ecosystem_gateway) -> None:
    client, log_path = ecosystem_gateway
    response = client.post(
        "/v1/rerank",
        json={
            "request_id": "req_test_rerank_01",
            "query": "risk",
            "documents": ["short", "a much longer document about risk"],
            "top_n": 2,
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["model"]["id"] == "mdl_fake_rerank"
    assert body["results"][0]["index"] == 1
    assert body["results"][0]["score"] > body["results"][1]["score"]
    rows = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert rows[-1]["capability"] == "reranking"
    assert "risk" not in json.dumps(rows[-1])
    assert "longer document" not in json.dumps(rows[-1])


def test_gateway_ocr_route_uses_registered_ocr_model(ecosystem_gateway) -> None:
    client, log_path = ecosystem_gateway
    response = client.post(
        "/v1/ocr",
        json={
            "request_id": "req_test_ocr_0001",
            "image_base64": "aGVsbG8gaW1hZ2U=",
            "filename": "scan.png",
            "mode": "ocr",
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["model"]["id"] == "mdl_fake_ocr"
    assert body["result"]["text"] == "hello"
    rows = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert rows[-1]["capability"] == "ocr"


def _seed_indexed_project(client) -> tuple[str, str]:
    from dynamism.db.models import ExtractedContent, ExtractedSegment, IngestionSource
    from dynamism.db.session import transaction
    from dynamism.ids import new_id

    project_id = make_project(client, "Evaluation project")
    task_response = client.post(
        "/api/v1/tasks",
        json={
            "project_id": project_id,
            "title": "Evaluation task",
            "inputs": [{"kind": "prompt", "text": "Source text", "text_role": "source"}],
        },
    )
    assert task_response.status_code == 201, task_response.text
    task_id = task_response.json()["id"]
    with transaction() as db:
        source = IngestionSource(
            id=new_id("src"),
            project_id=project_id,
            task_id=task_id,
            source_type="text",
            source_name="safety.txt",
            ingestion_status="COMPLETED",
            extraction_status="COMPLETED",
        )
        db.add(source)
        db.flush()
        content = ExtractedContent(
            id=new_id("exc"),
            source_id=source.id,
            text_content="Workplace injuries fell by 18 percent in Q3 2026. Forklift traffic is the main remaining risk in Warehouse B.",
            structural_json="{}",
            extraction_method="manual-text",
            content_hash="eval",
            char_count=110,
            word_count=17,
        )
        db.add(content)
        db.flush()
        db.add(
            ExtractedSegment(
                id=new_id("seg"),
                content_id=content.id,
                ordinal=0,
                location_type="paragraph",
                page_number=1,
                text="Workplace injuries fell by 18 percent in Q3 2026. Forklift traffic is the main remaining risk in Warehouse B.",
            )
        )
    index = client.post("/api/v1/rag/index", json={"project_id": project_id, "task_id": task_id, "embed": False})
    assert index.status_code == 200, index.text
    return project_id, task_id


def test_rag_evaluate_measures_labelled_queries(client) -> None:
    project_id, task_id = _seed_indexed_project(client)
    response = client.post(
        "/api/v1/rag/evaluate",
        json={
            "project_id": project_id,
            "task_id": task_id,
            "scopes": ["source", "project"],
            "rerank": False,
            "top_k": 3,
            "cases": [
                {"query": "forklift risk Warehouse", "expected_keywords": ["forklift", "risk"]},
                {"query": "cafeteria lunch menu", "expected_keywords": ["cafeteria", "menu"]},
            ],
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["summary"]["cases"] == 2
    assert body["summary"]["recall_at_k"] == 0.5
    first, second = body["results"]
    assert first["hit"] is True and first["reciprocal_rank"] == 1.0
    assert first["citation_accuracy"] == 1.0
    assert second["hit"] is False and second["recall"] == 0.0
    assert body["rerank_applied"] is False


def test_rag_evaluate_falls_back_when_reranker_is_unavailable(client) -> None:
    project_id, task_id = _seed_indexed_project(client)
    response = client.post(
        "/api/v1/rag/evaluate",
        json={
            "project_id": project_id,
            "task_id": task_id,
            "scopes": ["source"],
            "rerank": True,
            "top_k": 2,
            "cases": [{"query": "forklift risk", "expected_keywords": ["forklift"]}],
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["rerank_applied"] is False
    assert body["results"][0]["hit"] is True


def test_security_principals_lists_local_principal_without_secrets(client) -> None:
    response = client.get("/api/v1/security/principals")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["mode"] == "local"
    assert body["count"] == 1
    principal = body["principals"][0]
    assert principal["id"] == "prf_local"
    assert principal["all_projects"] is True
    assert "token_sha256" not in principal
    assert len(principal["actions"]) > 10


def test_evaluations_lists_stored_benchmark_runs(client) -> None:
    response = client.get("/api/v1/evaluations")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["count"] >= 1
    kinds = {run["kind"] for run in body["runs"]}
    assert "phase12-evaluation" in kinds
    assert any(run["file"].startswith("benchmarks/results/") for run in body["runs"])
