"""API <-> Model Router integration over real HTTP.

The gateway runs as a separate uvicorn server on a free loopback port. The runtime is the
deterministic mock adapter: this proves the wiring, not production inference.
"""

from __future__ import annotations

import socket
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
import uvicorn
from fastapi.testclient import TestClient
from services.model_gateway.adapters.mock import MockAdapter
from services.model_gateway.app import create_app as create_gateway

REGISTRY = """
registry_version: 2
runtime:
  primary: mock
  endpoint: http://127.0.0.1:11434
  approved_adapters: [mock]
limits:
  max_concurrent: 1
  queue_depth: 4
  interactive_deadline_ms: 10000
models:
  - id: mdl_mock
    name: mock-instruct
    runtime: mock
    capabilities: [chat, embeddings]
    context_window: 8192
    licence: "test"
    licence_review: done
"""


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@pytest.fixture()
def live_gateway(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    monkeypatch.setenv("DYNAMISM_ALLOW_MOCK_ADAPTER", "1")
    registry = tmp_path / "registry.yaml"
    registry.write_text(REGISTRY, encoding="utf-8")
    app = create_gateway(
        registry_path=registry,
        state_path=tmp_path / "state.json",
        adapters={"mock": MockAdapter()},
        log_path=tmp_path / "requests.jsonl",
    )
    port = _free_port()
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 15
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.05)
    if not server.started:
        raise RuntimeError("The test gateway did not start.")
    url = f"http://127.0.0.1:{port}"
    # The mock runtime only reports its models while the test flag is set, so wait for
    # one ready health answer before a test reads it.
    import httpx

    detail = ""
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        try:
            body = httpx.get(f"{url}/health", timeout=2).json()
        except httpx.HTTPError:
            time.sleep(0.1)
            continue
        if body.get("status") == "ok":
            break
        detail = str(body.get("detail"))
        time.sleep(0.1)
    else:
        raise RuntimeError(f"The test gateway never reported a usable model: {detail}")
    try:
        yield url
    finally:
        server.should_exit = True
        thread.join(timeout=10)


@pytest.fixture()
def routed_client(settings, live_gateway: str, tmp_path: Path):
    from dynamism.main import create_app

    updated = settings.model_copy(
        update={
            "gateway_url": live_gateway,
            "assistant_provider": "router",
            "database_url": f"sqlite:///{(tmp_path / 'router.db').as_posix()}",
            "data_dir": tmp_path / "router-data",
            "inference_timeout_seconds": 10.0,
        }
    )
    updated.ensure_directories()
    app = create_app(updated)
    with TestClient(app) as client:
        yield client


def test_model_page_reports_the_gateway(routed_client) -> None:
    body = routed_client.get("/api/v1/models").json()
    assert body["available"] is True
    assert body["gateway"]["status"] == "ok"
    assert [item["id"] for item in body["models"]] == ["mdl_mock"]
    assert body["queue"]["max_concurrent"] == 1


def test_assistant_uses_the_router(routed_client) -> None:
    conversation = routed_client.post("/api/v1/assistant/conversations", json={}).json()
    reply = routed_client.post(
        f"/api/v1/assistant/conversations/{conversation['id']}/messages",
        json={"content": "What is DYNAMISM?"},
    )
    assert reply.status_code == 200, reply.text
    body = reply.json()
    assert body["provider"] == "router"
    assert body["is_mock"] is True
    assert "What is DYNAMISM?" in body["assistant"]["content"]


def test_assistant_streams_tokens_and_stores_the_turn(routed_client) -> None:
    conversation = routed_client.post("/api/v1/assistant/conversations", json={}).json()
    frames: list[str] = []
    with routed_client.stream(
        "POST",
        f"/api/v1/assistant/conversations/{conversation['id']}/messages/stream",
        json={"content": "Explain evidence."},
    ) as response:
        assert response.status_code == 200
        for line in response.iter_lines():
            if line.startswith("event:"):
                frames.append(line.split(":", 1)[1].strip())
    assert frames[0] == "message.start"
    assert "message.delta" in frames
    assert frames[-1] == "message.done"

    stored = routed_client.get(f"/api/v1/assistant/conversations/{conversation['id']}").json()
    assert [message["role"] for message in stored["messages"]] == ["user", "assistant"]
    assert stored["messages"][1]["provider"] == "router"


def test_metrics_and_requests_are_metadata_only(routed_client) -> None:
    conversation = routed_client.post("/api/v1/assistant/conversations", json={}).json()
    canary = "CANARY-3d81-router-secret"
    routed_client.post(
        f"/api/v1/assistant/conversations/{conversation['id']}/messages",
        json={"content": canary},
    )
    metrics = routed_client.get("/api/v1/models/metrics").json()
    assert metrics["sample_size"] >= 1
    requests = routed_client.get("/api/v1/models/requests").json()
    assert canary not in str(requests)
    assert canary not in str(metrics)
    assert requests["items"][0]["prompt_sha256"]


def test_model_admin_requires_the_admin_action(settings, live_gateway: str, tmp_path: Path) -> None:
    from fastapi.testclient import TestClient as Client

    from dynamism.api.deps import policy
    from dynamism.main import create_app
    from dynamism.services.security.policy import Action, PolicyEnforcer, Principal

    updated = settings.model_copy(
        update={
            "gateway_url": live_gateway,
            "assistant_provider": "router",
            "database_url": f"sqlite:///{(tmp_path / 'admin.db').as_posix()}",
            "data_dir": tmp_path / "admin-data",
        }
    )
    updated.ensure_directories()
    app = create_app(updated)
    scoped = PolicyEnforcer(
        Principal(
            id="prf_reader",
            display_name="Read only",
            allowed_actions=frozenset({Action.MODEL_READ, Action.METRICS_READ}),
        )
    )
    app.dependency_overrides[policy] = lambda: scoped
    with Client(app) as client:
        assert client.get("/api/v1/models").status_code == 200
        denied = client.post("/api/v1/models/mdl_mock/enabled", json={"enabled": False})
        assert denied.status_code == 403
        assert denied.json()["code"] == "FORBIDDEN"


def test_gateway_down_is_an_explicit_503(settings, tmp_path: Path) -> None:
    from dynamism.main import create_app

    updated = settings.model_copy(
        update={
            "gateway_url": "http://127.0.0.1:9",
            "assistant_provider": "router",
            "database_url": f"sqlite:///{(tmp_path / 'down.db').as_posix()}",
            "data_dir": tmp_path / "down-data",
            "gateway_timeout_seconds": 0.2,
        }
    )
    updated.ensure_directories()
    app = create_app(updated)
    with TestClient(app) as client:
        page = client.get("/api/v1/models").json()
        assert page["available"] is False
        conversation = client.post("/api/v1/assistant/conversations", json={}).json()
        reply = client.post(
            f"/api/v1/assistant/conversations/{conversation['id']}/messages",
            json={"content": "Hello?"},
        )
        assert reply.status_code == 503
        assert reply.json()["code"] == "MODEL_UNAVAILABLE"
