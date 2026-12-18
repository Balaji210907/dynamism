"""Phase 12 security checks for the new readiness endpoint and observability."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from dynamism.config import Settings
from dynamism.main import create_app


def test_readiness_endpoint_is_cheap_and_does_not_expose_secrets(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    canary = "phase12-canary-token-9f2a7c"
    settings = Settings(
        environment="test",
        data_dir=data_dir,
        database_url=f"sqlite:///{(data_dir / 'dynamism.db').as_posix()}",
        log_level="INFO",
        gateway_url="http://127.0.0.1:9",
        gateway_timeout_seconds=0.2,
        local_token=canary,
        gateway_token=canary,
    )
    app = create_app(settings)
    with TestClient(app) as client:
        # Health paths are exempt from the local token gate, so supervision works.
        ready = client.get("/api/v1/health/ready")
        assert ready.status_code == 200, ready.text
        body = ready.json()
        assert body["status"] == "ready"
        assert set(body["checks"]) == {"database", "storage"}
        assert canary not in ready.text
        assert "api_key" not in ready.text.lower()
        assert str(data_dir) not in ready.text

        # The deep health endpoint reports the gateway as unavailable, not healthy.
        deep = client.get("/api/v1/health")
        assert deep.status_code == 200
        health = deep.json()
        assert health["application"] == "available"
        assert health["components"]["models"]["status"] == "unavailable"
        assert canary not in deep.text

        # Other routes still require the local token.
        protected = client.get("/api/v1/projects")
        assert protected.status_code == 401

    # Logs record path, status and timing, not tokens or request bodies.
    for log_file in sorted((data_dir / "logs").glob("*.jsonl")):
        content = log_file.read_text(encoding="utf-8")
        assert canary not in content
        for line in content.splitlines():
            if line.strip():
                json.loads(line)


def test_cors_preflight_allows_idempotency_key_for_browser_mutations(tmp_path: Path) -> None:
    """Regression: browser transformations/agents/workflows send Idempotency-Key.

    Without it in the CORS allow-list, preflight returned HTTP 400 and no request was
    created, so every conversion and agent action failed before reaching the API.
    """
    settings = Settings(
        environment="test",
        data_dir=tmp_path / "data",
        database_url=f"sqlite:///{(tmp_path / 'data' / 'dynamism.db').as_posix()}",
        log_level="WARNING",
        gateway_url="http://127.0.0.1:9",
        web_origin="http://127.0.0.1:3000",
    )
    app = create_app(settings)
    with TestClient(app) as client:
        for path in ("/api/v1/transformations", "/api/v1/tasks", "/api/v1/agents/agent.research/executions"):
            response = client.options(
                path,
                headers={
                    "Origin": "http://127.0.0.1:3000",
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "content-type, idempotency-key",
                },
            )
            assert response.status_code == 200, (path, response.text)
            assert "idempotency-key" in response.headers["access-control-allow-headers"].lower()
        blocked = client.options(
            "/api/v1/transformations",
            headers={
                "Origin": "http://127.0.0.1:3000",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type, x-unknown-header",
            },
        )
        assert blocked.status_code == 400
