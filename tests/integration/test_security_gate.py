"""Phase 10 integration tests: API surfaces and pipeline enforcement."""

from __future__ import annotations

import json

from phase08_helpers import patched_router
from phase09_helpers import DeliverableRouter, default_content, seed_task, submit_transformation, wait_for

from dynamism.paths import repo_root
from dynamism.services.deliverables.registry import load_deliverable_registry


def _registry():
    return load_deliverable_registry(repo_root())


def _content(definition_id: str, evidence_id: str, **overrides):
    definition = _registry().get(definition_id).definition
    return default_content(definition, evidence_id, **overrides)


def test_security_api_meta_scan_and_disclosure(client) -> None:
    meta = client.get("/api/v1/security/meta")
    assert meta.status_code == 200, meta.text
    body = meta.json()
    assert body["policy_version"] == "10.0.0"
    assert any(item["id"] == "CREDENTIALS_SECRETS" for item in body["classifications"])
    assert set(body["gate_outcomes"]) == {"PASS", "FAIL", "NEEDS_REVIEW", "INCOMPLETE", "BLOCKED"}

    scan = client.post(
        "/api/v1/security/scan",
        json={"text": "Contact alice@example.com, key sk-abcdefghijklmnop1234", "current_classification": "INTERNAL"},
    )
    assert scan.status_code == 200, scan.text
    payload = scan.json()
    assert payload["classification"] == "CREDENTIALS_SECRETS"
    assert payload["base_classification"] == "RESTRICTED"
    categories = {item["category"] for item in payload["detections"]}
    assert {"EMAIL", "API_KEY"} <= categories
    assert "alice@example.com" not in json.dumps(payload["detections"])
    assert "alice" not in payload["redacted_preview"]

    decision = client.post(
        "/api/v1/security/disclosure/preview",
        json={"text": "Contact alice@example.com", "audience": "PUBLIC", "classification": "PERSONAL_DATA"},
    )
    assert decision.status_code == 200
    assert decision.json()["action"] in {"REDACT", "BLOCK"}


def test_transformation_with_personal_data_is_blocked_for_executive_audience(client) -> None:
    fixture = seed_task(client, "Phase 10 personal data")
    evidence_id = fixture["evidence_ids"][0]
    content = _content("writ.executive_brief", evidence_id, title="Contact alice@example.com")
    router = DeliverableRouter(_registry(), {"writ.executive_brief": content}, evidence_id=evidence_id)
    with patched_router(router):
        response = submit_transformation(
            client,
            fixture,
            deliverable_ids=["writ.executive_brief"],
            formats={"writ.executive_brief": ["md"]},
            config={"audience": "EXECUTIVES", "tone": "FORMAL", "detail": "STANDARD", "language": "en", "objective": "inform", "style": "NEUTRAL"},
        )
        assert response.status_code == 201, response.text
        final = wait_for(client, response.json()["id"])
    artifact = final["outputs"][0]["artifacts"][0]
    assert artifact["security_status"] in {"FAIL", "BLOCKED"}, artifact
    download = client.get(f"/api/v1/artifacts/{artifact['id']}/download")
    assert download.status_code == 409
    assert download.json()["code"] == "SECURITY_GATE_BLOCKED"

    detail = client.get(f"/api/v1/security/artifacts/{artifact['id']}")
    assert detail.status_code == 200
    body = detail.json()
    assert body["release_blocked"] is True
    assert body["gate"]["outcome"] in {"FAIL", "BLOCKED"}
    assert body["findings"]
    assert all("alice@example.com" != item["masked_value"] for item in body["findings"])
    gates = client.get(f"/api/v1/security/gates?resource_id={artifact['id']}").json()
    assert gates["count"] >= 1


def test_transformation_with_credential_is_blocked(client) -> None:
    fixture = seed_task(client, "Phase 10 credential")
    evidence_id = fixture["evidence_ids"][0]
    content = _content("writ.executive_brief", evidence_id, title="Key sk-abcdefghijklmnop1234")
    router = DeliverableRouter(_registry(), {"writ.executive_brief": content}, evidence_id=evidence_id)
    with patched_router(router):
        response = submit_transformation(
            client,
            fixture,
            deliverable_ids=["writ.executive_brief"],
            formats={"writ.executive_brief": ["md"]},
            config={"audience": "EXECUTIVES", "tone": "FORMAL", "detail": "STANDARD", "language": "en", "objective": "inform", "style": "NEUTRAL"},
        )
        assert response.status_code == 201, response.text
        final = wait_for(client, response.json()["id"])
    artifact = final["outputs"][0]["artifacts"][0]
    assert artifact["security_status"] == "BLOCKED"


def test_clean_transformation_passes_and_is_downloadable(client) -> None:
    fixture = seed_task(client, "Phase 10 clean")
    evidence_id = fixture["evidence_ids"][0]
    content = _content("writ.executive_brief", evidence_id)
    router = DeliverableRouter(_registry(), {"writ.executive_brief": content}, evidence_id=evidence_id)
    with patched_router(router):
        response = submit_transformation(
            client,
            fixture,
            deliverable_ids=["writ.executive_brief"],
            formats={"writ.executive_brief": ["md"]},
            config={"audience": "EXECUTIVES", "tone": "FORMAL", "detail": "STANDARD", "language": "en", "objective": "inform", "style": "NEUTRAL"},
        )
        assert response.status_code == 201, response.text
        final = wait_for(client, response.json()["id"])
    artifact = final["outputs"][0]["artifacts"][0]
    assert artifact["security_status"] == "PASS", artifact.get("security")
    assert client.get(f"/api/v1/artifacts/{artifact['id']}/download").status_code == 200
    revalidate = client.post(f"/api/v1/security/artifacts/{artifact['id']}/revalidate")
    assert revalidate.status_code == 200, revalidate.text
    assert revalidate.json()["security"]["outcome"] == "PASS"


def test_security_findings_are_project_scoped(app, client) -> None:
    from dynamism.api.deps import policy
    from dynamism.services.security.policy import LOCAL_ALLOWED, PolicyEnforcer, Principal

    fixture = seed_task(client, "Phase 10 scope")
    project_a = fixture["project_id"]
    project_b = client.post("/api/v1/projects", json={"name": "Other"}).json()["id"]
    scoped = PolicyEnforcer(
        Principal(
            id="prc_sec",
            display_name="Security reader",
            project_scope=frozenset({project_b}),
            allowed_actions=frozenset(LOCAL_ALLOWED),
        )
    )
    app.dependency_overrides[policy] = lambda: scoped
    try:
        denied = client.get(f"/api/v1/security/findings?project_id={project_a}")
        assert denied.status_code == 403
        assert denied.json()["code"] == "PROJECT_SCOPE_DENIED"
        gates = client.get("/api/v1/security/gates")
        assert gates.status_code == 200
        assert all(item["project_id"] == project_b for item in gates.json()["items"])
        decisions = client.get("/api/v1/security/decisions")
        assert decisions.status_code == 200
        body = decisions.json()
        assert all(item["project_id"] == project_b for item in body["classifications"])
        assert all(item["project_id"] == project_b for item in body["disclosures"])
        events = client.get("/api/v1/security/events")
        assert events.status_code == 200
        assert events.json()["count"] == 0
    finally:
        app.dependency_overrides.pop(policy, None)


def test_security_events_are_privacy_safe(client) -> None:
    fixture = seed_task(client, "Phase 10 events")
    evidence_id = fixture["evidence_ids"][0]
    content = _content("writ.executive_brief", evidence_id, title="Contact alice@example.com")
    router = DeliverableRouter(_registry(), {"writ.executive_brief": content}, evidence_id=evidence_id)
    with patched_router(router):
        response = submit_transformation(
            client,
            fixture,
            deliverable_ids=["writ.executive_brief"],
            formats={"writ.executive_brief": ["md"]},
            config={"audience": "EXECUTIVES", "tone": "FORMAL", "detail": "STANDARD", "language": "en", "objective": "inform", "style": "NEUTRAL"},
        )
        wait_for(client, response.json()["id"])
    events = client.get("/api/v1/security/events").json()
    assert events["count"] >= 1
    assert "alice@example.com" not in json.dumps(events)
    assert all(item["type"].startswith("security.") for item in events["items"])
