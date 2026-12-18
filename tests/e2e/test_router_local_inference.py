"""Live local inference acceptance tests.

These run real inference through the Model Router against the local Ollama runtime and
the registered models. They skip with an explicit reason when the model is not installed,
so a machine without weights never reports a false pass.

Run: pytest tests/e2e/test_router_local_inference.py -q
"""

from __future__ import annotations

import json
import shutil
import socket
import subprocess
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
import uvicorn
from fastapi.testclient import TestClient

REPO = Path(__file__).resolve().parents[2]
CHAT_MODEL = "qwen3:4b-instruct-2507-q4_K_M"
EMBED_MODEL = "nomic-embed-text:latest"


def _ollama_models() -> list[str]:
    exe = shutil.which("ollama")
    if not exe:
        for candidate in (
            Path.home() / "AppData" / "Local" / "Programs" / "Ollama" / "ollama.exe",
        ):
            if candidate.is_file():
                exe = str(candidate)
                break
    if not exe:
        return []
    try:
        output = subprocess.run([exe, "list"], capture_output=True, text=True, timeout=20, check=False)
    except (OSError, subprocess.SubprocessError):
        return []
    return [line.split()[0] for line in output.stdout.splitlines()[1:] if line.strip()]


INSTALLED = _ollama_models()
needs_chat = pytest.mark.skipif(CHAT_MODEL not in INSTALLED, reason=f"{CHAT_MODEL} is not installed")
needs_embed = pytest.mark.skipif(EMBED_MODEL not in INSTALLED, reason=f"{EMBED_MODEL} is not installed")


@pytest.fixture(scope="module")
def gateway_url(tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    from services.model_gateway.app import create_app

    tmp = tmp_path_factory.mktemp("gateway")
    app = create_app(state_path=tmp / "state.json", log_path=tmp / "requests.jsonl")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = int(sock.getsockname()[1])
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 20
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.05)
    if not server.started:
        pytest.skip("The gateway server did not start.")
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.should_exit = True
        thread.join(timeout=10)


def infer(gateway_url: str, **overrides) -> dict:
    import httpx

    body = {
        "request_id": f"inf_live_{int(time.time() * 1000)}",
        "capability": "chat",
        "priority": "interactive",
        "messages": [{"role": "user", "content": "Reply with the single word: OK"}],
        "constraints": {"max_output_tokens": 32, "temperature": 0.0},
    }
    body.update(overrides)
    return httpx.post(f"{gateway_url}/v1/infer", json=body, timeout=180).json()


@needs_chat
def test_health_reports_the_real_model(gateway_url: str) -> None:
    import httpx

    body = httpx.get(f"{gateway_url}/health", timeout=30).json()
    assert body["status"] == "ok"
    assert body["runtimes"]["ollama"]["status"] == "ok"
    states = {item["id"]: item["state"] for item in body["models"]}
    assert states["mdl_qwen3_4b_instruct"] == "AVAILABLE"
    assert CHAT_MODEL in body["runtimes"]["ollama"]["installed"]


@needs_chat
def test_live_chat_generation(gateway_url: str) -> None:
    body = infer(gateway_url)
    assert body["status"] == "ok", json.dumps(body)[:400]
    assert body["model"]["id"] == "mdl_qwen3_4b_instruct"
    assert body["model"]["is_mock"] is False
    assert body["output"]["content"].strip()
    assert body["usage"]["completion_tokens"]
    assert body["timing"]["total_ms"] > 0


@needs_chat
def test_live_structured_output(gateway_url: str) -> None:
    schema = {
        "type": "object",
        "required": ["answer"],
        "properties": {"answer": {"type": "string"}},
        "additionalProperties": False,
    }
    body = infer(
        gateway_url,
        messages=[{"role": "user", "content": 'Return only JSON: {"answer": "OK"}'}],
        response_format={"type": "json", "schema": schema},
        constraints={"max_output_tokens": 64, "temperature": 0.0},
    )
    assert body["status"] == "ok", json.dumps(body)[:400]
    assert body["output"]["parsed"]["answer"]


@needs_chat
def test_live_streaming(gateway_url: str) -> None:
    import httpx

    payload = {
        "request_id": f"inf_live_stream_{int(time.time() * 1000)}",
        "capability": "chat",
        "priority": "interactive",
        "messages": [{"role": "user", "content": "Count from one to five."}],
        "constraints": {"max_output_tokens": 40, "temperature": 0.0},
    }
    tokens = 0
    done = None
    with httpx.stream("POST", f"{gateway_url}/v1/infer/stream", json=payload, timeout=180) as response:
        assert response.status_code == 200
        event = ""
        for line in response.iter_lines():
            if line.startswith("event:"):
                event = line.split(":", 1)[1].strip()
            elif line.startswith("data:"):
                data = json.loads(line.split(":", 1)[1].strip() or "{}")
                if event == "token":
                    tokens += 1
                elif event == "done":
                    done = data
    assert tokens > 1
    assert done and done["status"] == "ok"


@needs_embed
def test_live_embeddings(gateway_url: str) -> None:
    import httpx

    body = httpx.post(
        f"{gateway_url}/v1/embed",
        json={"request_id": "inf_live_embed", "capability": "embeddings", "inputs": ["alpha", "beta"]},
        timeout=120,
    ).json()
    assert body["status"] == "ok", json.dumps(body)[:300]
    assert body["dimensions"] == [768]


@needs_chat
def test_unavailable_capability_is_explicit(gateway_url: str) -> None:
    body = infer(gateway_url, capability="asr")
    assert body["detail"]["code"] == "NO_CAPABLE_MODEL"


@needs_chat
def test_disable_and_reenable_a_model(gateway_url: str) -> None:
    import httpx

    off = httpx.post(f"{gateway_url}/v1/models/mdl_qwen3_4b_instruct/enabled", json={"enabled": False}, timeout=30)
    assert off.status_code == 200
    refused = infer(gateway_url)
    assert refused["detail"]["code"] in {"NO_CAPABLE_MODEL", "MODEL_NOT_INSTALLED"}
    on = httpx.post(f"{gateway_url}/v1/models/mdl_qwen3_4b_instruct/enabled", json={"enabled": True}, timeout=30)
    assert on.status_code == 200
    assert infer(gateway_url)["status"] == "ok"


@needs_chat
def test_api_chat_uses_the_real_local_model(gateway_url: str, tmp_path: Path) -> None:
    from dynamism.config import Settings
    from dynamism.main import create_app

    settings = Settings(
        environment="test",
        data_dir=tmp_path / "data",
        database_url=f"sqlite:///{(tmp_path / 'live.db').as_posix()}",
        log_level="WARNING",
        gateway_url=gateway_url,
        assistant_provider="router",
        inference_timeout_seconds=180.0,
    )
    settings.ensure_directories()
    app = create_app(settings)
    with TestClient(app) as client:
        conversation = client.post("/api/v1/assistant/conversations", json={}).json()
        reply = client.post(
            f"/api/v1/assistant/conversations/{conversation['id']}/messages",
            json={"content": "What is DYNAMISM? Answer in one sentence."},
        )
        assert reply.status_code == 200, reply.text
        body = reply.json()
        assert body["provider"] == "router"
        assert body["is_mock"] is False
        assert body["assistant"]["content"].strip()
