"""Live Phase 07 end-to-end acceptance with real local inference.

Uses the registered local chat model through the real Phase 06 gateway and the API. Skips
with an explicit reason when the model is not installed. A stub is never accepted here.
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
from tests.phase07_helpers import seed_task

REPO = Path(__file__).resolve().parents[2]
CHAT_MODEL = "qwen3:4b-instruct-2507-q4_K_M"


def _ollama_models() -> list[str]:
    exe = shutil.which("ollama")
    if not exe:
        for candidate in (Path.home() / "AppData" / "Local" / "Programs" / "Ollama" / "ollama.exe",):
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


@pytest.fixture(scope="module")
def live_gateway_url(tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    from services.model_gateway.app import create_app

    tmp = tmp_path_factory.mktemp("agent_gateway")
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
        pytest.skip("The live gateway did not start.")
    url = f"http://127.0.0.1:{port}"
    # Wait until the loopback HTTP endpoint actually answers, not only the started flag.
    import httpx

    deadline = time.monotonic() + 20
    last_error = ""
    while time.monotonic() < deadline:
        try:
            response = httpx.get(f"{url}/health", timeout=2)
            if response.status_code == 200:
                break
            last_error = f"HTTP {response.status_code}"
        except httpx.HTTPError as exc:
            last_error = type(exc).__name__
        time.sleep(0.1)
    else:
        server.should_exit = True
        thread.join(timeout=10)
        raise RuntimeError(f"The live gateway did not answer /health: {last_error}")
    try:
        yield url
    finally:
        server.should_exit = True
        thread.join(timeout=10)


@needs_chat
def test_research_and_governance_agents_run_on_the_real_local_model(
    live_gateway_url: str, tmp_path: Path
) -> None:
    from dynamism.config import Settings
    from dynamism.main import create_app

    settings = Settings(
        environment="test",
        data_dir=tmp_path / "data",
        database_url=f"sqlite:///{(tmp_path / 'live.db').as_posix()}",
        log_level="WARNING",
        gateway_url=live_gateway_url,
        assistant_provider="router",
        inference_timeout_seconds=240.0,
    )
    settings.ensure_directories()
    app = create_app(settings)
    with TestClient(app) as client:
        seeded = seed_task(
            client,
            texts=[
                "The North region sold 120 units in March 2026.",
                "The South region sold 80 units in March 2026.",
            ],
            claims=["The North region sold 120 units in March 2026."],
        )
        project_id, task_id, evidence_ids = (
            seeded["project_id"],
            seeded["task_id"],
            seeded["evidence_ids"],
        )

        research = client.post(
            "/api/v1/agents/research.source_analysis/executions",
            headers={"Idempotency-Key": f"live-research-{time.time_ns()}"},
            json={
                "project_id": project_id,
                "task_id": task_id,
                "instruction": (
                    "Analyse the permitted evidence. Report only what the evidence states. "
                    "Use kind direct_observation for facts and cite at least one valid evidence id "
                    "from the provided list for every finding."
                ),
                "focus": "Compare North and South unit sales.",
            },
        )
        assert research.status_code == 200, research.text
        research_body = research.json()
        assert research_body["status"] in {"SUCCEEDED", "PARTIAL"}, json.dumps(research_body)[:2000]
        assert research_body["output"], research_body
        assert research_body["validation"]["schema_valid"] is True
        assert research_body["validation"]["citation_valid"] is True
        assert research_body["validation"]["citations"], research_body
        assert research_body["is_mock"] is False
        assert "MOCK_RUNTIME_USED" not in research_body["warnings"]
        call = research_body["model_calls"][0]
        assert call["model_id"] == "mdl_qwen3_4b_instruct"
        assert call["runtime"] == "ollama"
        assert call["is_mock"] is False
        assert call["status"] == "ok"
        assert research_body["duration_ms"] > 0
        assert research_body["model_ms"] > 0
        cited = {
            ref
            for finding in research_body["output"]["findings"]
            for ref in finding.get("evidence_ids", [])
        }
        assert cited and cited <= set(evidence_ids)

        governance = client.post(
            "/api/v1/agents/governance.evidence_review/executions",
            headers={"Idempotency-Key": f"live-governance-{time.time_ns()}"},
            json={
                "project_id": project_id,
                "task_id": task_id,
                "instruction": (
                    "Review the evidence and existing claims for quality. Report findings only, "
                    "never approval. Every finding must have a code, severity, target, detail and evidence_ids."
                ),
            },
        )
        assert governance.status_code == 200, governance.text
        governance_body = governance.json()
        assert governance_body["status"] in {"SUCCEEDED", "PARTIAL"}, json.dumps(governance_body)[:2000]
        assert governance_body["output"]
        assert governance_body["validation"]["schema_valid"] is True
        assert governance_body["is_mock"] is False
        assert governance_body["model_calls"][0]["model_id"] == "mdl_qwen3_4b_instruct"

        # Execution records are readable through the API after real inference.
        for execution_id in (research_body["execution_id"], governance_body["execution_id"]):
            stored = client.get(f"/api/v1/agent-executions/{execution_id}")
            assert stored.status_code == 200
            assert stored.json()["is_mock"] is False
