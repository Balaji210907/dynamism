"""Phase 10 end-to-end acceptance scenarios against the real pipeline.

Each test runs a transformation through the orchestrator, the agent runtime, the
renderers and the security gate. Only the model router is a labelled stub.
"""

from __future__ import annotations

import json

from dynamism.paths import repo_root
from dynamism.services.deliverables.registry import load_deliverable_registry
from phase08_helpers import patched_router
from phase09_helpers import DeliverableRouter, default_content, seed_task, submit_transformation, wait_for

CONFIG = {
    "audience": "EXECUTIVES",
    "tone": "FORMAL",
    "detail": "STANDARD",
    "language": "en",
    "objective": "inform",
    "style": "NEUTRAL",
}


def _registry():
    return load_deliverable_registry(repo_root())


def _content(definition_id: str, evidence_id: str, **overrides):
    definition = _registry().get(definition_id).definition
    return default_content(definition, evidence_id, **overrides)


def _run(client, fixture, definition_id: str, content, formats=("md",)):
    router = DeliverableRouter(_registry(), {definition_id: content}, evidence_id=fixture["evidence_ids"][0])
    with patched_router(router):
        response = submit_transformation(
            client,
            fixture,
            deliverable_ids=[definition_id],
            formats={definition_id: list(formats)},
            config=CONFIG,
        )
        assert response.status_code == 201, response.text
        final = wait_for(client, response.json()["id"])
    assert final["outputs"], final
    return final["outputs"][0]["artifacts"][0]


def test_scenario_4_a_foreign_project_cannot_download_an_artifact(app, client) -> None:
    from dynamism.api.deps import policy
    from dynamism.services.security.policy import ROLE_ACTIONS, PolicyEnforcer, Principal, Role

    fixture = seed_task(client, "Phase 10 IDOR")
    artifact = _run(client, fixture, "writ.executive_brief", _content("writ.executive_brief", fixture["evidence_ids"][0]))
    assert artifact["security_status"] == "PASS"

    other_project = client.post("/api/v1/projects", json={"name": "Foreign"}).json()["id"]
    foreign = PolicyEnforcer(
        Principal(
            id="prf_foreign",
            display_name="Foreign reader",
            role=Role.VIEWER.value,
            project_scope=frozenset({other_project}),
            allowed_actions=ROLE_ACTIONS[Role.VIEWER.value],
        )
    )
    app.dependency_overrides[policy] = lambda: foreign
    try:
        download = client.get(f"/api/v1/artifacts/{artifact['id']}/download")
        assert download.status_code == 403
        assert download.json()["code"] == "PROJECT_SCOPE_DENIED"
        detail = client.get(f"/api/v1/security/artifacts/{artifact['id']}")
        assert detail.status_code == 403
        listing = client.get("/api/v1/artifacts").json()
        assert artifact["id"] not in {item["id"] for item in listing["items"]}
    finally:
        app.dependency_overrides.pop(policy, None)


def test_scenario_7_a_changed_file_cannot_inherit_the_previous_decision(client) -> None:
    from dynamism.db.deliverable_models import Artifact
    from dynamism.db.session import transaction

    fixture = seed_task(client, "Phase 10 revalidation")
    artifact = _run(client, fixture, "writ.executive_brief", _content("writ.executive_brief", fixture["evidence_ids"][0]))
    assert client.get(f"/api/v1/artifacts/{artifact['id']}/download").status_code == 200

    # Simulate a different content version: the stored decision now covers another file.
    with transaction() as session:
        row = session.get(Artifact, artifact["id"])
        payload = json.loads(row.security_json)
        payload["content_sha256"] = "0" * 64
        row.security_json = json.dumps(payload)
        row.security_status = "PASS"

    stale = client.get(f"/api/v1/artifacts/{artifact['id']}/download")
    assert stale.status_code == 409
    assert stale.json()["code"] == "SECURITY_GATE_INCOMPLETE"
    assert "changed after" in stale.json()["detail"]

    revalidated = client.post(f"/api/v1/security/artifacts/{artifact['id']}/revalidate")
    assert revalidated.status_code == 200, revalidated.text
    assert revalidated.json()["security"]["outcome"] == "PASS"
    assert client.get(f"/api/v1/artifacts/{artifact['id']}/download").status_code == 200

    # An audience change invalidates the decision too; it must be revalidated.
    from dynamism.db.deliverable_models import TransformationRequest

    with transaction() as session:
        request = session.get(TransformationRequest, artifact["transformation_id"])
        config = json.loads(request.config_json)
        config["audience"] = "TECHNICAL"
        request.config_json = json.dumps(config)
    audience_changed = client.get(f"/api/v1/artifacts/{artifact['id']}/download")
    assert audience_changed.status_code == 409
    assert "changed after" in audience_changed.json()["detail"]
    assert client.post(f"/api/v1/security/artifacts/{artifact['id']}/revalidate").status_code == 200
    assert client.get(f"/api/v1/artifacts/{artifact['id']}/download").status_code == 200


def test_scenario_8_a_failing_security_evaluator_blocks_release(client, monkeypatch) -> None:
    from dynamism.services.deliverables import service as deliverable_service

    fixture = seed_task(client, "Phase 10 failure")

    def _boom(*args, **kwargs):
        raise RuntimeError("inspection backend unavailable")

    monkeypatch.setattr(deliverable_service.security_service, "evaluate_artifact", _boom)
    artifact = _run(client, fixture, "writ.executive_brief", _content("writ.executive_brief", fixture["evidence_ids"][0]))
    assert artifact["security_status"] == "BLOCKED"
    download = client.get(f"/api/v1/artifacts/{artifact['id']}/download")
    assert download.status_code == 409
    assert download.json()["code"] == "SECURITY_GATE_BLOCKED"
    detail = client.get(f"/api/v1/security/artifacts/{artifact['id']}").json()
    assert detail["release_blocked"] is True


def test_evidence_and_artifacts_above_clearance_are_refused(app, client) -> None:
    from dynamism.api.deps import policy
    from dynamism.db.ces_models import EvidenceRecord
    from dynamism.db.session import transaction
    from dynamism.services.security.policy import ROLE_ACTIONS, PolicyEnforcer, Principal, Role

    fixture = seed_task(client, "Phase 10 clearance")
    evidence_id = fixture["evidence_ids"][0]
    with transaction() as session:
        session.get(EvidenceRecord, evidence_id).classification = "CONFIDENTIAL"

    artifact = _run(client, fixture, "writ.executive_brief", _content("writ.executive_brief", evidence_id))
    assert artifact["security_status"] == "PASS", artifact.get("security")
    assert client.get(f"/api/v1/artifacts/{artifact['id']}/download").status_code == 200

    reader = PolicyEnforcer(
        Principal(
            id="prf_low",
            display_name="Low clearance",
            role=Role.VIEWER.value,
            clearance="INTERNAL",
            allowed_actions=ROLE_ACTIONS[Role.VIEWER.value],
        )
    )
    app.dependency_overrides[policy] = lambda: reader
    try:
        evidence = client.get(f"/api/v1/evidence/{evidence_id}")
        assert evidence.status_code == 403
        assert evidence.json()["title"] == "Clearance denied"
        listed = client.get(f"/api/v1/tasks/{fixture['task_id']}/evidence")
        assert listed.status_code == 200
        assert evidence_id not in {item["id"] for item in listed.json()["items"]}
        assert client.get(f"/api/v1/artifacts/{artifact['id']}").status_code == 403
        assert client.get(f"/api/v1/artifacts/{artifact['id']}/download").status_code == 403
        assert client.get(f"/api/v1/security/artifacts/{artifact['id']}").status_code == 403
        assert artifact["id"] not in {item["id"] for item in client.get("/api/v1/artifacts").json()["items"]}

        from dynamism.db.deliverable_models import TransformationOutput

        with transaction() as session:
            output = session.get(TransformationOutput, artifact["output_id"])
            version_id = output.content_version_id
        version = client.get(f"/api/v1/deliverables/versions/{version_id}")
        assert version.status_code == 403
        assert version.json()["title"] == "Clearance denied"
    finally:
        app.dependency_overrides.pop(policy, None)


def test_scenario_2_an_unsupported_claim_is_not_marked_verified(client) -> None:
    fixture = seed_task(client, "Phase 10 unsupported claim")
    content = _content("writ.executive_brief", fixture["evidence_ids"][0])
    block = content["sections"][0]["blocks"][0]
    block["text"] = "The customer prefers blue packaging above all alternatives."
    artifact = _run(client, fixture, "writ.executive_brief", content)

    detail = client.get(f"/api/v1/security/artifacts/{artifact['id']}").json()
    verification = detail["gate"]["verification"]
    assert verification["status"] != "VERIFIED"
    assert verification["counts"].get("requires_human_review", 0) + verification["counts"].get("unsupported", 0) >= 1
    assert detail["gate"]["outcome"] in {"NEEDS_REVIEW", "INCOMPLETE", "FAIL", "BLOCKED"}
    assert detail["artifact_id"] == artifact["id"]
