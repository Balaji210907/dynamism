"""Phase 11 end-to-end API journeys over the real app, database, storage and transformation pipeline.

These tests are backend end-to-end tests using FastAPI TestClient plus the real worker
threads. UI navigation and visual checks are recorded separately in the Phase 11 report.
"""

from __future__ import annotations

import io
import json
import time

from phase08_helpers import patched_router
from phase09_helpers import TERMINAL, DeliverableRouter, default_content, seed_task, submit_transformation

from dynamism.paths import repo_root
from dynamism.services.deliverables.registry import load_deliverable_registry


def _registry():
    return load_deliverable_registry(repo_root())


def _wait(client, transformation_id: str, *, timeout: float = 60.0):
    deadline = time.monotonic() + timeout
    last: dict = {}
    while time.monotonic() < deadline:
        response = client.get(f"/api/v1/transformations/{transformation_id}")
        assert response.status_code == 200, response.text
        last = response.json()
        if last["status"] == "AWAITING_APPROVAL":
            approved = client.post(f"/api/v1/transformations/{transformation_id}/approve")
            assert approved.status_code == 200, approved.text
            time.sleep(0.1)
            continue
        if last["status"] in TERMINAL:
            return last
        time.sleep(0.05)
    raise AssertionError(f"transformation {transformation_id} did not finish; last status {last.get('status')}")


def _submit(client, definition_id: str, formats: list[str], *, title_suffix: str = "lead"):
    fixture = seed_task(client, f"Phase 11 E2E {title_suffix}")
    evidence_id = fixture["evidence_ids"][0]
    definition = _registry().get(definition_id).definition
    content = default_content(definition, evidence_id)
    router = DeliverableRouter(_registry(), {definition_id: content}, evidence_id=evidence_id)
    with patched_router(router):
        response = submit_transformation(
            client,
            fixture,
            deliverable_ids=[definition_id],
            deliverable_formats={definition_id: formats},
            request_text="Prepare the executive brief for human review.",
            config={
                "audience": "EXECUTIVES",
                "tone": "FORMAL",
                "detail": "STANDARD",
                "language": "en",
                "objective": "inform",
                "style": "NEUTRAL",
            },
        )
        assert response.status_code == 201, response.text
        body = response.json()
        assert body["task_id"] == fixture["task_id"]
        assert body["project_id"] == fixture["project_id"]
        final = _wait(client, body["id"])
    assert final["status"] in {"GENERATED", "GENERATED_WITH_WARNINGS"}, json.dumps(final)[:2000]
    assert final["timeline"], "real transformation timeline must be recorded"
    return fixture, final, final["outputs"][0], content, evidence_id


def test_e2e_task_create_file_upload_configure_process_and_full_review_export(client) -> None:
    """Scenarios 3-8, 10-13: file input, settings, live status, review, edit, approve, export, stale approval."""
    from dynamism.db.models import DeliverableVersion
    from dynamism.db.session import transaction

    # Scenario 3-4: stage a document and create a task with transformation settings.
    project = client.post("/api/v1/projects", json={"name": "Phase 11 E2E project"})
    assert project.status_code == 201
    project_id = project.json()["id"]
    upload = client.post(
        "/api/v1/uploads",
        files={"file": ("board-notes.md", io.BytesIO(b"# Board notes\n\nRevenue was 120 units.\n"), "text/markdown")},
        data={"project_id": project_id},
    )
    assert upload.status_code == 201, upload.text
    stored = upload.json()
    task = client.post(
        "/api/v1/tasks",
        json={
            "project_id": project_id,
            "title": "Board notes transformation",
            "objective": "Prepare an executive brief for review",
            "audience": "Executives",
            "tone": "formal",
            "inputs": [
                {"kind": "prompt", "text": "Prepare the brief", "text_role": "instruction"},
                {"kind": "prompt", "text": "Revenue was 120 units.", "text_role": "source"},
                {
                    "kind": "file",
                    "sha256": stored["sha256"],
                    "filename": stored["filename"],
                    "mime_type": stored["mime_type"],
                    "size_bytes": stored["size_bytes"],
                },
            ],
        },
    )
    assert task.status_code == 201, task.text
    task_id = task.json()["id"]
    assert client.post(f"/api/v1/tasks/{task_id}/start").status_code == 202

    # Scenario 5: observe real task/event state without fabricated progress.
    from dynamism.worker import run_once

    for _ in range(5):
        if not run_once("phase11-e2e"):
            break
    task_state = client.get(f"/api/v1/tasks/{task_id}").json()
    assert task_state["status"] == "PLANNED"
    events = client.get(f"/api/v1/tasks/{task_id}/events?after=0", timeout=30).text
    assert "task.started" in events and "task.planned" in events

    # Scenario 4/6: configure a transformation for a real seeded task and open the generated output.
    fixture, final, output, content, evidence_id = _submit(client, "writ.executive_brief", ["md", "pdf"], title_suffix="review")
    version_id = output["content_version_id"]
    workspace = client.get(f"/api/v1/reviews/{version_id}").json()
    assert workspace["project"]["id"] == fixture["project_id"]
    assert workspace["task"]["id"] == fixture["task_id"]
    assert workspace["version"]["status"] == "AWAITING_HUMAN_REVIEW"
    assert workspace["version"]["version_number"] == 1

    # Scenario 7: inspect evidence and automated verification results.
    assert workspace["evidence"]["items"]
    assert workspace["evidence"]["items"][0]["id"] == evidence_id
    assert workspace["verification"].get("status") is not None
    assert workspace["security"]["gate_outcome"] in {"PASS", "NEEDS_REVIEW"}

    # Approve v1 first so the stale-approval scenario is genuine.
    assert client.post(f"/api/v1/reviews/{version_id}/approve", json={"note": "stale approval"}).status_code == 200

    # Scenario 8: edit content, verify new immutable version and preserved history.
    edited = json.loads(json.dumps(content))
    edited["title"] = "Executive brief - E2E edited"
    edited["sections"][0]["blocks"][0]["text"] = "Revenue was 120 units in the edited E2E version."
    edit = client.post(
        f"/api/v1/reviews/{version_id}/edit",
        json={"content": edited, "change_summary": "E2E edit"},
    )
    assert edit.status_code == 200, edit.text
    version_two = edit.json()["version"]["id"]
    assert version_two != version_id
    assert edit.json()["version"]["version_number"] == 2
    history = client.get(f"/api/v1/reviews/{version_two}").json()
    assert len(history["versions"]) == 2
    assert history["versions"][0]["is_latest"] is True
    assert history["versions"][1]["is_latest"] is False

    # Scenario 11: unapproved version cannot be exported.
    unapproved = client.post("/api/v1/exports", json={"version_ids": [version_two], "formats": ["md"]})
    assert unapproved.status_code == 409

    # Scenario 12: stale approval for v1 cannot authorize export after v2 exists.
    stale = client.post("/api/v1/exports", json={"version_ids": [version_id], "formats": ["md"]})
    assert stale.status_code == 409
    assert "latest version" in stale.json()["detail"].lower()

    # Scenario 10: approve the valid latest version and export real files with matching hashes.
    assert client.post(f"/api/v1/reviews/{version_two}/approve", json={"note": "E2E approved"}).status_code == 200
    export = client.post("/api/v1/exports", json={"version_ids": [version_two], "formats": ["md", "pdf"]})
    assert export.status_code == 201, export.text
    job = export.json()
    assert {entry["format"] for entry in job["entries"]} == {"md", "pdf"}
    for entry in job["entries"]:
        download = client.get(entry["download_url"])
        assert download.status_code == 200
        assert download.headers["x-content-sha256"] == entry["sha256"]
        assert download.headers["content-disposition"].startswith("attachment;")
    archive = client.get(job["zip_url"])
    assert archive.status_code == 200 and len(archive.content) > 0

    # Scenario 13: content hash tampering invalidates the approval and blocks export.
    with transaction() as session:
        row = session.get(DeliverableVersion, version_two)
        assert row is not None
        row.content_hash = "0" * 64
    revoked = client.post("/api/v1/exports", json={"version_ids": [version_two], "formats": ["md"]})
    assert revoked.status_code == 409


def test_e2e_reject_lifecycle_unapproved_and_mandatory_security_block(client) -> None:
    """Scenarios 9, 11, 14: rejection closes version; unapproved and insecure versions cannot release."""
    _fixture, _final, output, _content_body, _evidence_id = _submit(client, "writ.executive_brief", ["md"], title_suffix="reject")
    version_id = output["content_version_id"]

    # Scenario 11: unapproved export refused.
    unapproved = client.post("/api/v1/exports", json={"version_ids": [version_id], "formats": ["md"]})
    assert unapproved.status_code == 409

    # Scenario 9: rejection requires a reason, closes the version and records the decision.
    assert client.post(f"/api/v1/reviews/{version_id}/reject", json={"reason": ""}).status_code == 422
    rejected = client.post(f"/api/v1/reviews/{version_id}/reject", json={"reason": "E2E rejection reason."})
    assert rejected.status_code == 200, rejected.text
    workspace = client.get(f"/api/v1/reviews/{version_id}").json()
    assert workspace["version"]["status"] == "REJECTED"
    assert workspace["approvals"][0]["decision"].lower() == "rejected"
    assert client.post(f"/api/v1/reviews/{version_id}/approve", json={}).status_code == 409

    # Scenario 14: incomplete mandatory security inspection (PNG OCR unavailable) blocks release.
    _fixture2, _final2, png_output, _content2, _evidence2 = _submit(
        client, "vis.process_diagram", ["png"], title_suffix="blocked"
    )
    png_version = png_output["content_version_id"]
    png_workspace = client.get(f"/api/v1/reviews/{png_version}").json()
    assert png_workspace["eligibility"]["can_approve"] is False
    assert png_workspace["export_eligibility"]["can_export"] is False
    assert any("incomplete" in reason.lower() for reason in png_workspace["eligibility"]["blocking_reasons"])
    assert client.post(f"/api/v1/reviews/{png_version}/approve", json={}).status_code == 409
    blocked = client.post("/api/v1/exports", json={"version_ids": [png_version], "formats": ["png"]})
    assert blocked.status_code == 409


def test_e2e_navigation_modules_and_chatbot_context(client) -> None:
    """Scenarios 15-16: registered module contracts and integrated chatbot explain/navigate."""
    from dynamism.paths import catalog_dir
    from dynamism.services.assistant.registries import load_registries

    registries = load_registries(catalog_dir())
    expected_routes = {
        "/": "workspace.home",
        "/tasks/new": "tasks.new",
        "/tasks": "tasks.list",
        "/projects": "projects.list",
        "/library": "library.outputs",
        "/skills": "skills.library",
        "/templates": "templates.list",
        "/models": "models.list",
        "/assistant": "assistant.page",
        "/settings": "settings.page",
        "/help": "help.page",
        "/review": "review.queue",
        "/deliverables": "deliverables.list",
    }
    by_path = {route.path: route.id for route in registries.routes.values()}
    for path, route_id in expected_routes.items():
        assert by_path.get(path) == route_id
        assert registries.routes[route_id].status == "available"
    assert registries.features["review"].status == "available"

    conversation = client.post("/api/v1/assistant/conversations", json={}).json()
    answer = client.post(
        f"/api/v1/assistant/conversations/{conversation['id']}/messages",
        json={"content": "How do I review and export an output?"},
    )
    assert answer.status_code == 200, answer.text
    content = answer.json()["assistant"]["content"]
    assert "Awaiting human review" in content
    assert "cannot approve, reject or export" in content
    assert "not available" not in content.lower()

    # Assistant has no route to approve or export, even through direct API calls.
    for path in (
        f"/api/v1/assistant/conversations/{conversation['id']}/approve",
        f"/api/v1/assistant/conversations/{conversation['id']}/export",
    ):
        assert client.post(path, json={}).status_code in {404, 405}
