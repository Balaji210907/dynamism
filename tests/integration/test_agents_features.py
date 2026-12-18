"""Phase 07 skill activation, disable/enable, persistence, cancellation and assistant."""

from __future__ import annotations

import json
import threading
import time
import uuid

from tests.phase07_helpers import (
    StubRouter,
    execute,
    research_output,
    seed_task,
    summary_output,
)


def test_skill_suggestions_do_not_activate_without_consent(client) -> None:
    seeded = seed_task(client, claims=["Revenue was 120 units."])
    project_id, task_id = seeded["project_id"], seeded["task_id"]
    evidence_id = seeded["evidence_ids"][0]
    suggestion = client.post(
        "/api/v1/agents/research.source_analysis/skill-suggestions",
        json={"instruction": "Check the existing claims and support."},
    )
    assert suggestion.status_code == 200, suggestion.text
    items = suggestion.json()["items"]
    assert [item["skill_id"] for item in items] == ["claims.retrieval"]
    assert items[0]["state"] == "suggested"
    assert "keyword" in items[0]["reason"]

    stub = StubRouter([research_output(evidence_id)])
    response, _ = execute(
        client,
        "research.source_analysis",
        project_id,
        task_id,
        instruction="Check the existing claims and support.",
        stub=stub,
    )
    body = response.json()
    assert body["status"] == "SUCCEEDED"
    assert [item["id"] for item in body["skills"]] == [
        "evidence.retrieval", "source.analysis", "citation.attach"
    ]
    assert body["context"]["claims_count"] == 0
    assert [item["tool_id"] for item in body["tool_calls"]] == ["evidence.list"]
    assert body["suggestions"][0]["skill_id"] == "claims.retrieval"
    assert body["auto_added"] == []
    assert "EXISTING CLAIMS" not in stub.calls[0]["messages"][1]["content"]


def test_auto_add_skill_is_recorded_and_reusable(client) -> None:
    seeded = seed_task(client, claims=["Revenue was 120 units."])
    project_id, task_id = seeded["project_id"], seeded["task_id"]
    evidence_id = seeded["evidence_ids"][0]
    stub = StubRouter([research_output(evidence_id)])
    response, _ = execute(
        client,
        "research.source_analysis",
        project_id,
        task_id,
        instruction="Check the existing claims and support.",
        auto_add_skills=True,
        stub=stub,
    )
    body = response.json()
    assert body["status"] == "SUCCEEDED"
    skill = next(item for item in body["skills"] if item["id"] == "claims.retrieval")
    assert skill["activation"] == "AUTO"
    assert body["auto_added"] == ["claims.retrieval"]
    assert "claims.list" in [item["tool_id"] for item in body["tool_calls"]]
    assert body["context"]["claims_count"] == 1
    assert "EXISTING CLAIMS" in stub.calls[0]["messages"][1]["content"]
    # The same optional skill is compatible with a second agent family.
    summary = client.post(
        "/api/v1/agents/content.summarisation/skill-suggestions",
        json={"instruction": "Summarise the claims."},
    ).json()
    assert summary["items"][0]["skill_id"] == "claims.retrieval"
    summary_response, _ = execute(
        client,
        "content.summarisation",
        project_id,
        task_id,
        instruction="Check the existing claims and summarise.",
        stub=StubRouter([summary_output(evidence_id)]),
    )
    assert summary_response.json()["suggestions"][0]["skill_id"] == "claims.retrieval"


def test_manual_and_explicit_skill_selection(client) -> None:
    seeded = seed_task(client, claims=["Revenue was 120 units."])
    project_id, task_id = seeded["project_id"], seeded["task_id"]
    evidence_id = seeded["evidence_ids"][0]

    manual, _ = execute(
        client,
        "research.source_analysis",
        project_id,
        task_id,
        instruction="Analyse the evidence.",
        skills=["claims.retrieval"],
        stub=StubRouter([research_output(evidence_id)]),
    )
    manual_body = manual.json()
    item = next(row for row in manual_body["skills"] if row["id"] == "claims.retrieval")
    assert item["activation"] == "MANUAL"

    explicit, _ = execute(
        client,
        "research.source_analysis",
        project_id,
        task_id,
        instruction="Use @claims.retrieval on the evidence.",
        auto_add_skills=True,
        stub=StubRouter([research_output(evidence_id)]),
    )
    explicit_body = explicit.json()
    item2 = next(row for row in explicit_body["skills"] if row["id"] == "claims.retrieval")
    assert item2["activation"] == "EXPLICIT"
    # The mention is a trusted request token, not hidden from the prompt as an instruction.
    assert "@claims.retrieval" in explicit_body["input"]["instruction"]

    unknown, _ = execute(
        client,
        "research.source_analysis",
        project_id,
        task_id,
        instruction="Use @not.a.real.skill please.",
        stub=StubRouter(),
    )
    assert unknown.status_code == 422
    assert unknown.json()["code"] == "SKILL_NOT_FOUND"
    blocked = client.get(
        f"/api/v1/agent-executions?project_id={project_id}&task_id={task_id}"
    ).json()["items"]
    assert blocked[0]["status"] == "BLOCKED"
    assert blocked[0]["error_code"] == "SKILL_NOT_FOUND"

    incompatible, _ = execute(
        client,
        "research.source_analysis",
        project_id,
        task_id,
        skills=["content.summarisation"],
        stub=StubRouter(),
    )
    assert incompatible.status_code == 422
    assert incompatible.json()["code"] == "SKILL_INCOMPATIBLE"


def test_skill_enable_disable_control_and_required_skill_block(client) -> None:
    seeded = seed_task(client, claims=["Revenue was 120 units."])
    project_id, task_id = seeded["project_id"], seeded["task_id"]
    evidence_id = seeded["evidence_ids"][0]

    disabled = client.post("/api/v1/skills/claims.retrieval/enabled", json={"enabled": False})
    assert disabled.status_code == 200, disabled.text
    assert disabled.json()["skill"]["status"] == "DISABLED"
    assert disabled.json()["skill"]["enabled"] is False

    detail = client.get("/api/v1/agents/research.source_analysis").json()
    assert detail["state"] == "READY"  # optional skill is disabled, agent still ready
    hidden = client.post(
        "/api/v1/agents/research.source_analysis/skill-suggestions",
        json={"instruction": "Check the claims."},
    ).json()
    assert hidden["items"] == []
    denied, _ = execute(
        client,
        "research.source_analysis",
        project_id,
        task_id,
        instruction="Use @claims.retrieval.",
        stub=StubRouter(),
    )
    assert denied.status_code == 409
    assert denied.json()["code"] == "SKILL_DISABLED"
    manual_denied, _ = execute(
        client,
        "research.source_analysis",
        project_id,
        task_id,
        skills=["claims.retrieval"],
        stub=StubRouter(),
    )
    assert manual_denied.status_code == 409

    enabled = client.post("/api/v1/skills/claims.retrieval/enabled", json={"enabled": True})
    assert enabled.json()["skill"]["status"] == "ACTIVE"

    evidence_disabled = client.post("/api/v1/skills/evidence.retrieval/enabled", json={"enabled": False})
    assert evidence_disabled.status_code == 200
    not_ready = client.get("/api/v1/agents").json()
    research = next(item for item in not_ready["items"] if item["id"] == "research.source_analysis")
    assert research["state"] == "REGISTERED"
    assert research["can_execute"] is False
    blocked, _ = execute(
        client,
        "research.source_analysis",
        project_id,
        task_id,
        stub=StubRouter(research_output(evidence_id)),
    )
    assert blocked.status_code == 409
    assert blocked.json()["code"] == "AGENT_NOT_READY"
    client.post("/api/v1/skills/evidence.retrieval/enabled", json={"enabled": True})
    ok, _ = execute(
        client,
        "research.source_analysis",
        project_id,
        task_id,
        stub=StubRouter([research_output(evidence_id)]),
    )
    assert ok.status_code == 200
    assert ok.json()["status"] == "SUCCEEDED"


def test_cancel_running_execution_and_no_duplicate_completion(client) -> None:
    seeded = seed_task(client)
    project_id, task_id = seeded["project_id"], seeded["task_id"]
    evidence_id = seeded["evidence_ids"][0]
    from dynamism.context import get_agent_registry
    from dynamism.db.models import AgentExecution, EventRecord
    from dynamism.db.session import session_scope, transaction
    from dynamism.services.agents.runtime import execute_agent
    from dynamism.services.security.policy import PolicyEnforcer

    stub = StubRouter([research_output(evidence_id)], delay=1.2)
    result: dict[str, object] = {}

    def run() -> None:
        session = session_scope()
        try:
            execution = execute_agent(
                session,
                get_agent_registry(),
                agent_id="research.source_analysis",
                project_id=project_id,
                task_id=task_id,
                instruction="Analyse the evidence slowly.",
                enforcer=PolicyEnforcer(),
                router=stub,
                request_id="req_cancel_test",
            )
            result["status"] = execution.status
        finally:
            session.close()

    worker = threading.Thread(target=run, daemon=True)
    worker.start()
    execution_id = None
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        with transaction() as session:
            row = (
                session.query(AgentExecution)
                .filter(AgentExecution.task_id == task_id)
                .order_by(AgentExecution.created_at.desc())
                .first()
            )
            if row is not None and row.status in {"VALIDATING", "RUNNING"}:
                execution_id = row.id
                break
        time.sleep(0.05)
    assert execution_id is not None, "execution did not start"
    # Give the runtime time to commit RUNNING and enter the model call.
    time.sleep(0.15)
    cancel = client.post(f"/api/v1/agent-executions/{execution_id}/cancel")
    assert cancel.status_code == 200, cancel.text
    assert cancel.json()["status"] == "CANCELLED"
    assert cancel.json()["error_code"] == "AGENT_CANCELLED"
    worker.join(timeout=6)
    assert not worker.is_alive()
    assert result.get("status") == "CANCELLED"
    final = client.get(f"/api/v1/agent-executions/{execution_id}").json()
    assert final["status"] == "CANCELLED"
    assert final["output"] is None
    with transaction() as session:
        completions = [
            row
            for row in session.query(EventRecord).filter(EventRecord.type == "agent.completed").all()
            if json.loads(row.payload_json or "{}").get("execution_id") == execution_id
        ]
    assert len(completions) == 1
    # Cancelling an already terminal execution is an idempotent read, not an error.
    again = client.post(f"/api/v1/agent-executions/{execution_id}/cancel")
    assert again.status_code == 200
    assert again.json()["status"] == "CANCELLED"


def test_router_timeout_tool_failure_and_restart_are_explicit(client, settings) -> None:
    from fastapi.testclient import TestClient

    from dynamism.errors import DynamismError, ErrorCode
    from dynamism.main import create_app

    seeded = seed_task(client)
    project_id, task_id = seeded["project_id"], seeded["task_id"]
    timeout = DynamismError(ErrorCode.INFERENCE_TIMEOUT, 504, "Inference timed out", "The model took too long.")
    response, _ = execute(
        client,
        "research.source_analysis",
        project_id,
        task_id,
        stub=StubRouter(error=timeout),
    )
    body = response.json()
    assert response.status_code == 200
    assert body["status"] == "FAILED"
    assert body["error_code"] == "INFERENCE_TIMEOUT"
    assert body["output"] is None

    # A tool failure is recorded as a typed failure, never as a success.
    import dynamism.services.agents.tools as tools_module

    original = tools_module.ces.evidence_for_task

    def broken(*args, **kwargs):
        raise RuntimeError("simulated database failure with secret-like detail")

    tools_module.ces.evidence_for_task = broken
    try:
        failed, _ = execute(
            client,
            "research.source_analysis",
            project_id,
            task_id,
            stub=StubRouter([research_output(seeded["evidence_ids"][0])]),
        )
    finally:
        tools_module.ces.evidence_for_task = original
    failed_body = failed.json()
    assert failed_body["status"] == "FAILED"
    assert failed_body["error_code"] == "AGENT_EXECUTION_FAILED"
    assert "secret-like" not in (failed_body["error_detail"] or "")
    assert failed_body["output"] is None

    # The execution record is durable: a new application process can read it.
    fresh_app = create_app(settings)
    with TestClient(fresh_app) as fresh:
        stored = fresh.get(f"/api/v1/agent-executions/{body['execution_id']}")
        assert stored.status_code == 200
        assert stored.json()["status"] == "FAILED"
        assert stored.json()["error_code"] == "INFERENCE_TIMEOUT"


def test_chatbot_explains_agents_and_runs_only_by_explicit_choice(app, client) -> None:
    from dynamism.api.deps import policy
    from dynamism.services.security.policy import Action, PolicyEnforcer, Principal

    seeded = seed_task(client)
    project_id, task_id = seeded["project_id"], seeded["task_id"]
    evidence_id = seeded["evidence_ids"][0]
    conversation = client.post("/api/v1/assistant/conversations", json={"title": "Agent chat"}).json()
    cid = conversation["id"]
    explained = client.post(
        f"/api/v1/assistant/conversations/{cid}/messages",
        json={"content": "Which specialist agent can analyse sources?"},
    )
    assert explained.status_code == 200, explained.text
    assert "Research and Source Analysis" in explained.json()["assistant"]["content"]
    assert explained.json()["assistant"]["is_mock"] is True

    # Refusal when the principal cannot run agents.
    readonly = PolicyEnforcer(
        Principal(
            id="prc_readonly",
            display_name="Reader",
            allowed_actions=frozenset({Action.ASSISTANT_READ, Action.ASSISTANT_WRITE, Action.AGENT_READ}),
        )
    )
    app.dependency_overrides[policy] = lambda: readonly
    try:
        refused = client.post(
            f"/api/v1/assistant/conversations/{cid}/agents/research.source_analysis/executions",
            json={
                "project_id": project_id,
                "task_id": task_id,
                "instruction": "Analyse the evidence.",
            },
        )
        assert refused.status_code == 403
        assert refused.json()["code"] == "FORBIDDEN"
    finally:
        app.dependency_overrides.pop(policy, None)

    # Explicit authorised selection runs the real runtime and stores the actual status.
    from dynamism.api.v1 import assistant as assistant_api

    original_execute = assistant_api.execute_agent
    stub = StubRouter([research_output(evidence_id)])

    def patched_execute(*args, **kwargs):
        kwargs["router"] = stub
        return original_execute(*args, **kwargs)

    assistant_api.execute_agent = patched_execute
    try:
        ran = client.post(
            f"/api/v1/assistant/conversations/{cid}/agents/research.source_analysis/executions",
            headers={"Idempotency-Key": f"chat-{uuid.uuid4()}"},
            json={
                "project_id": project_id,
                "task_id": task_id,
                "instruction": "Analyse the revenue evidence.",
            },
        )
    finally:
        assistant_api.execute_agent = original_execute
    assert ran.status_code == 200, ran.text
    body = ran.json()
    assert body["execution"]["status"] == "SUCCEEDED"
    assert body["execution"]["is_mock"] is True
    assert body["assistant"]["provider"] == "agent"
    assert body["assistant"]["is_mock"] is True
    assert "SUCCEEDED" in body["assistant"]["content"]
    assert "Revenue was 120 units" in body["assistant"]["content"]
    assert body["assistant"]["content"] != ""
    transcript = client.get(f"/api/v1/assistant/conversations/{cid}").json()
    assert len(transcript["messages"]) == 4  # explain pair + explicit agent run pair
    assert transcript["messages"][-1]["provider"] == "agent"


def test_chat_agent_execution_missing_model_is_reported_honestly(client) -> None:
    seeded = seed_task(client)
    conversation = client.post("/api/v1/assistant/conversations", json={}).json()
    cid = conversation["id"]
    # The assistant route builds its own InferenceRouter; the default test gateway is
    # unreachable, so this must return an explicit BLOCKED record, not a fake answer.
    response = client.post(
        f"/api/v1/assistant/conversations/{cid}/agents/content.summarisation/executions",
        json={
            "project_id": seeded["project_id"],
            "task_id": seeded["task_id"],
            "instruction": "Summarise the evidence.",
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["execution"]["status"] in {"BLOCKED", "FAILED"}
    assert body["execution"]["output"] is None
    assert body["assistant"]["content"].find("SUCCEEDED") == -1
    assert body["execution"]["error_code"]
