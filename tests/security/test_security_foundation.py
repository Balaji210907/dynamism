"""Threat-oriented tests for the Phase 02 foundation."""

from __future__ import annotations

import io
import logging
import re
from pathlib import Path

import pytest


def test_cross_project_access_denied(client, app) -> None:
    from dynamism.api.deps import policy
    from dynamism.services.security.policy import PolicyEnforcer, Principal

    project_a = client.post("/api/v1/projects", json={"name": "A"}).json()["id"]
    project_b = client.post("/api/v1/projects", json={"name": "B"}).json()["id"]

    scoped = PolicyEnforcer(
        Principal(id="prf_scoped", display_name="Scoped", project_scope=frozenset({project_a}))
    )
    app.dependency_overrides[policy] = lambda: scoped
    try:
        assert client.get(f"/api/v1/projects/{project_a}").status_code == 200
        denied = client.get(f"/api/v1/projects/{project_b}")
        assert denied.status_code == 403
        assert denied.json()["code"] == "PROJECT_SCOPE_DENIED"
        assert client.get("/api/v1/projects").status_code == 200
    finally:
        app.dependency_overrides.pop(policy, None)


def test_path_traversal_upload_name_is_defanged(client) -> None:
    response = client.post(
        "/api/v1/uploads",
        files={"file": ("../../evil.txt", io.BytesIO(b"hello"), "text/plain")},
    )
    assert response.status_code == 201
    assert response.json()["filename"] == "evil.txt"
    assert ".." not in response.json()["relative_path"]


def test_upload_rejects_wrong_content(client) -> None:
    response = client.post(
        "/api/v1/uploads",
        files={"file": ("report.pdf", io.BytesIO(b"not a pdf"), "application/pdf")},
    )
    assert response.status_code == 415
    assert response.json()["code"] == "INVALID_FILE_SIGNATURE"


def test_origin_check_blocks_foreign_mutation(client) -> None:
    response = client.post(
        "/api/v1/projects",
        json={"name": "CSRF"},
        headers={"Origin": "https://evil.example"},
    )
    assert response.status_code == 403
    assert response.json()["code"] == "FORBIDDEN"


def test_local_token_gate(tmp_path: Path) -> None:
    from fastapi.testclient import TestClient

    from dynamism.config import Settings
    from dynamism.main import create_app

    settings = Settings(
        data_dir=tmp_path,
        database_url=f"sqlite:///{(tmp_path / 'token.db').as_posix()}",
        local_token="s3cret-token",
        log_level="WARNING",
        gateway_url="http://127.0.0.1:9",
    )
    app = create_app(settings)
    with TestClient(app) as test_client:
        assert test_client.get("/api/v1/health").status_code == 200
        assert test_client.get("/api/v1/projects").status_code == 401
        ok = test_client.get("/api/v1/projects", headers={"X-Dynamism-Token": "s3cret-token"})
        assert ok.status_code == 200


def test_content_canary_never_reaches_logs(client, caplog) -> None:
    canary = "CANARY-9f7d3a-secret-source-text"
    caplog.set_level(logging.DEBUG)
    project_id = client.post("/api/v1/projects", json={"name": "Canary"}).json()["id"]
    response = client.post(
        "/api/v1/tasks",
        json={"project_id": project_id, "title": "Canary task", "inputs": [{"kind": "prompt", "text": canary}]},
    )
    assert response.status_code == 201
    logged = "\n".join(record.getMessage() for record in caplog.records)
    assert canary not in logged
    assert canary not in str([getattr(record, "__dict__", {}) for record in caplog.records])


def test_log_redaction() -> None:
    from dynamism.logging_config import redact

    assert "abc" not in redact("Authorization: Bearer abc123")
    assert "sk-secretvalue" not in redact("key sk-secretvalue1234")
    assert redact("normal message") == "normal message"


def test_audit_hash_chain_detects_tampering(app) -> None:
    import json

    from fastapi.testclient import TestClient
    from sqlalchemy import update

    from dynamism.db.models import AuditEvent
    from dynamism.db.session import transaction
    from dynamism.services.security.audit import verify_chain

    with TestClient(app) as client:
        client.post("/api/v1/projects", json={"name": "Audited"})
        client.post("/api/v1/projects", json={"name": "Audited 2"})

    with transaction() as session:
        valid, bad = verify_chain(session)
        assert valid is True and bad is None

    with transaction() as session:
        first = session.query(AuditEvent).order_by(AuditEvent.seq.asc()).first()
        payload = json.loads(first.payload_json)
        payload["tampered"] = True
        session.execute(
            update(AuditEvent).where(AuditEvent.seq == first.seq).values(payload_json=json.dumps(payload))
        )

    with transaction() as session:
        valid, bad = verify_chain(session)
        assert valid is False
        assert bad == 1


def test_security_headers_present(client) -> None:
    response = client.get("/api/v1/health")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Referrer-Policy"] == "no-referrer"
    assert response.headers["X-Request-Id"].startswith("req_")


def test_error_bodies_do_not_leak_paths(client) -> None:
    response = client.get("/api/v1/tasks/tsk_missing")
    body = response.text
    assert response.status_code == 404
    assert "C:\\\\" not in body and "/home/" not in body
    assert re.search(r"Traceback", body) is None


@pytest.mark.parametrize(
    "path",
    ["/api/v1/projects/..%2F..%2Fetc", "/api/v1/tasks/%00", "/api/v1/uploads/limits"],
)
def test_hostile_paths_do_not_500(client, path: str) -> None:
    response = client.get(path)
    assert response.status_code < 500


def test_no_runtime_client_outside_gateway() -> None:
    """Only the gateway and the Phase 04 understanding adapters may load a model runtime.

    ADR-004 keeps chat and completion inference in the gateway. ADR-042 lets the local
    understanding adapters load their own models in the worker process. This test still
    fails for every other module, and it fails for a cloud client anywhere.
    """
    root = Path(__file__).resolve().parents[2] / "apps" / "api" / "dynamism"
    understanding = root / "services" / "understanding"
    forbidden = re.compile(r"^\s*(import|from)\s+(ollama|llama_cpp|transformers|torch|openai|anthropic)\b", re.M)
    cloud = re.compile(r"^\s*(import|from)\s+(openai|anthropic)\b", re.M)
    offenders = []
    for path in root.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        if cloud.search(text) or forbidden.search(text) and understanding not in path.parents:
            offenders.append(str(path))
    assert offenders == []


def test_assistant_does_not_import_export_module() -> None:
    assistant = Path(__file__).resolve().parents[2] / "apps" / "api" / "dynamism" / "services" / "assistant"
    for path in assistant.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "services.export" not in text
        assert "approve" not in text.lower() or "cannot" in text.lower()
