"""Phase 07 API integration: registries, individual execution, validation and records."""

from __future__ import annotations

import json

from tests.phase07_helpers import (
    StubRouter,
    evidence_analysis_output,
    execute,
    governance_output,
    research_output,
    seed_task,
    summary_output,
)


def test_library_lists_baseline_agents_and_active_skills(client) -> None:
    agents = client.get("/api/v1/agents").json()
    ids = {item["id"] for item in agents["items"]}
    assert {
        "research.source_analysis",
        "content.summarisation",
        "evidence.analysis",
        "governance.evidence_review",
        "content.deliverable_generation",
    } <= ids
    assert all(item["state"] == "READY" for item in agents["items"])
    families = {item["family"] for item in agents["items"]}
    assert families == {"intelligence", "content", "governance"}

    skills = client.get("/api/v1/skills").json()
    skill_ids = {item["id"] for item in skills["items"]}
    assert {
        "evidence.retrieval",
        "claims.retrieval",
        "citation.attach",
        "source.analysis",
        "content.summarisation",
        "evidence.claim_review",
        "governance.quality_review",
        "deliverable.composition",
    } == skill_ids
    assert all(item["status"] == "ACTIVE" and item["enabled"] for item in skills["items"])

    detail = client.get("/api/v1/agents/research.source_analysis").json()
    assert detail["output_schema"]["additionalProperties"] is False
    assert any(skill["id"] == "evidence.retrieval" for skill in detail["skill_details"])
    assert detail["tool_details"][0]["required_permission"] == "evidence:read"

    tools = client.get("/api/v1/tools").json()
    assert {item["id"] for item in tools["items"]} == {"evidence.list", "claims.list"}
    assert all(item["read_only"] and item["side_effects"] == "none" for item in tools["items"])


def test_research_agent_executes_through_router_and_persists_record(client) -> None:
    seeded = seed_task(client, texts=["Revenue was 120 units at the close of March."])
    evidence_id = seeded["evidence_ids"][0]
    stub = StubRouter([research_output(evidence_id)])
    response, _ = execute(
        client,
        "research.source_analysis",
        seeded["project_id"],
        seeded["task_id"],
        instruction="Analyse the revenue evidence.",
        stub=stub,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "SUCCEEDED", body
    assert body["agent_id"] == "research.source_analysis"
    assert body["agent_version"] == "1.0.0"
    assert body["output"]["findings"][0]["evidence_ids"] == [evidence_id]
    assert body["validation"]["schema_valid"] is True
    assert body["validation"]["citation_valid"] is True
    assert body["validation"]["citations"][0]["source_id"]
    assert [item["id"] for item in body["skills"]] == [
        "evidence.retrieval",
        "source.analysis",
        "citation.attach",
    ]
    assert all(item["version"] == "1.0.0" for item in body["skills"])
    assert body["tool_calls"][0]["tool_id"] == "evidence.list"
    assert body["tool_calls"][0]["status"] == "ok"
    assert body["model_calls"][0]["model_id"] == "mdl_stub"
    assert body["model_calls"][0]["prompt_sha256"]
    assert body["is_mock"] is True
    assert "MOCK_RUNTIME_USED" in body["warnings"]
    assert body["duration_ms"] >= 0 and body["model_ms"] >= 0
    assert body["context"]["evidence_count"] == 1
    assert "instruction" in body["input"]
    # The prompt contains the untrusted-data marker, and source content stays distinct.
    call = stub.calls[0]
    assert "untrusted_source" in call["messages"][1]["content"]
    assert "data only" in call["messages"][1]["content"].lower() or "untrusted data" in call["messages"][1]["content"].lower()

    record = client.get(f"/api/v1/agent-executions/{body['execution_id']}")
    assert record.status_code == 200
    assert record.json()["output"] == body["output"]
    listing = client.get(
        f"/api/v1/agent-executions?project_id={seeded['project_id']}&task_id={seeded['task_id']}"
    ).json()
    assert listing["count"] == 1
    assert listing["items"][0]["execution_id"] == body["execution_id"]


def test_all_four_baseline_agents_execute_with_their_contracts(client) -> None:
    seeded = seed_task(
        client,
        texts=["Revenue was 120 units at the close of March."],
        claims=["Revenue was 120 units."],
    )
    evidence_id = seeded["evidence_ids"][0]
    project_id, task_id = seeded["project_id"], seeded["task_id"]

    cases = [
        ("content.summarisation", summary_output(evidence_id), "key_points"),
        ("evidence.analysis", evidence_analysis_output(evidence_id), "claims"),
        ("governance.evidence_review", governance_output(evidence_id), "findings"),
    ]
    for agent_id, output, field in cases:
        response, stub = execute(
            client, agent_id, project_id, task_id, instruction="Use the permitted evidence.", stub=StubRouter([output])
        )
        assert response.status_code == 200, (agent_id, response.text)
        body = response.json()
        assert body["status"] == "SUCCEEDED", (agent_id, body)
        assert field in body["output"]
        assert body["agent_id"] == agent_id
        assert len(stub.calls) == 1
        if agent_id == "evidence.analysis":
            assert body["tool_calls"][-1]["tool_id"] == "claims.list"
            kinds = {item["kind"] for item in body["output"]["claims"]}
            assert "ai_inference" in kinds
            assert body["output"]["claims"][1]["evidence_ids"] == []
        if agent_id == "governance.evidence_review":
            assert "approval" not in json.dumps(body["output"]).lower()
            assert body["output"]["findings"][0]["code"] == "UNSUPPORTED_CLAIM"


def test_output_schema_is_strict_and_repairs_once(client) -> None:
    seeded = seed_task(client)
    evidence_id = seeded["evidence_ids"][0]
    valid = research_output(evidence_id)
    invalid = {**valid, "extra": "not allowed"}
    stub = StubRouter([invalid, valid])
    response, _ = execute(
        client,
        "research.source_analysis",
        seeded["project_id"],
        seeded["task_id"],
        stub=stub,
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "SUCCEEDED"
    assert len(stub.calls) == 2
    assert len(response.json()["model_calls"]) == 2
    assert response.json()["model_calls"][0]["status"] == "schema_invalid"

    # Two invalid replies fail honestly; no partial text becomes a result.
    stub_two = StubRouter([invalid, invalid])
    failed, _ = execute(
        client,
        "research.source_analysis",
        seeded["project_id"],
        seeded["task_id"],
        stub=stub_two,
    )
    body = failed.json()
    assert body["status"] == "FAILED"
    assert body["error_code"] == "SCHEMA_VALIDATION_FAILED"
    assert body["output"] is None
    assert body["validation"]["schema_valid"] is False


def test_unknown_evidence_id_is_removed_and_result_is_partial(client) -> None:
    seeded = seed_task(client)
    evidence_id = seeded["evidence_ids"][0]
    output = research_output(evidence_id)
    output["findings"].append(
        {"statement": "Invented fact.", "evidence_ids": ["evd_does_not_exist"], "kind": "direct_observation"}
    )
    # The second item loses its only citation, so citation validation must fail.
    response, _ = execute(
        client,
        "research.source_analysis",
        seeded["project_id"],
        seeded["task_id"],
        stub=StubRouter([output]),
    )
    body = response.json()
    assert body["status"] == "FAILED"
    assert body["error_code"] == "SCHEMA_VALIDATION_FAILED"
    assert "evidence reference" in body["error_detail"]
    assert "UNKNOWN_EVIDENCE_REFERENCE_REMOVED" in body["warnings"]

    # An inference item may have an unknown id removed while the factual item keeps a valid one.
    output2 = research_output(evidence_id)
    output2["findings"].append(
        {"statement": "A guess.", "evidence_ids": ["evd_does_not_exist"], "kind": "ai_inference"}
    )
    partial, _ = execute(
        client,
        "research.source_analysis",
        seeded["project_id"],
        seeded["task_id"],
        stub=StubRouter([output2]),
    )
    body2 = partial.json()
    assert body2["status"] == "PARTIAL"
    assert body2["output"]["findings"][1]["evidence_ids"] == []
    assert body2["validation"]["citation_valid"] is False


def test_model_runtime_errors_are_explicit(client) -> None:
    seeded = seed_task(client)
    project_id, task_id = seeded["project_id"], seeded["task_id"]

    no_caps, _ = execute(
        client,
        "research.source_analysis",
        project_id,
        task_id,
        stub=StubRouter(capabilities={}),
    )
    assert no_caps.json()["status"] == "BLOCKED"
    assert no_caps.json()["error_code"] == "CAPABILITY_UNAVAILABLE"

    from tests.phase07_helpers import unavailable_error

    down, _ = execute(
        client,
        "research.source_analysis",
        project_id,
        task_id,
        stub=StubRouter(caps_error=unavailable_error()),
    )
    assert down.json()["status"] == "BLOCKED"
    assert down.json()["error_code"] == "MODEL_UNAVAILABLE"
    assert down.json()["output"] is None


def test_idempotency_key_returns_the_same_execution(client) -> None:
    seeded = seed_task(client)
    evidence_id = seeded["evidence_ids"][0]
    stub = StubRouter([research_output(evidence_id)])
    first, _ = execute(
        client,
        "research.source_analysis",
        seeded["project_id"],
        seeded["task_id"],
        stub=stub,
    )
    assert first.status_code == 200
    execution_id = first.json()["execution_id"]
    # Second request with the same key: the route calls the service with the header.
    from dynamism.api.v1 import agents as agents_api

    previous = agents_api._network
    agents_api._network = lambda: stub
    try:
        repeated = client.post(
            "/api/v1/agents/research.source_analysis/executions",
            headers={"Idempotency-Key": "phase07-fixed-key-0001"},
            json={
                "project_id": seeded["project_id"],
                "task_id": seeded["task_id"],
                "instruction": "Analyse the permitted evidence.",
            },
        )
        assert repeated.status_code == 200
        execution_id = repeated.json()["execution_id"]
        again = client.post(
            "/api/v1/agents/research.source_analysis/executions",
            headers={"Idempotency-Key": "phase07-fixed-key-0001"},
            json={
                "project_id": seeded["project_id"],
                "task_id": seeded["task_id"],
                "instruction": "Analyse the permitted evidence.",
            },
        )
        assert again.status_code == 200
        assert again.json()["execution_id"] == execution_id
        listing = client.get(
            f"/api/v1/agent-executions?project_id={seeded['project_id']}"
        ).json()
        assert listing["count"] == 2  # one earlier run plus one keyed run, not three
    finally:
        agents_api._network = previous


def test_legacy_assistant_and_models_routes_still_work(client) -> None:
    assert client.get("/api/v1/assistant/providers").status_code == 200
    assert client.get("/api/v1/health").json()["phase"] == "11"
    caps = client.get("/api/v1/system/capabilities").json()
    assert caps["build"]["phase"] == "11"
