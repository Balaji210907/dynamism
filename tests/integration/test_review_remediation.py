"""Phase 11 remediation tests: regeneration lineage, transition guards, export revalidation."""

from __future__ import annotations

import copy
import hashlib
import io
import json
import zipfile

from phase08_helpers import patched_router
from phase09_helpers import TERMINAL, DeliverableRouter, default_content, seed_task, submit_transformation


def _wait(client, transformation_id: str, *, timeout: float = 60.0):
    """Wait for a transformation, approving an orchestration plan when one is required."""
    import time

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

from dynamism.paths import repo_root
from dynamism.services.deliverables.registry import load_deliverable_registry


def _registry():
    return load_deliverable_registry(repo_root())


def _content(definition_id: str, evidence_id: str, **overrides):
    definition = _registry().get(definition_id).definition
    return default_content(definition, evidence_id, **overrides)


def _generate(
    client,
    *,
    audience: str = "EXECUTIVES",
    title: str | None = None,
    formats: list[str] | None = None,
    definition_id: str = "writ.executive_brief",
):
    fixture = seed_task(client, "Phase 11 remediation")
    evidence_id = fixture["evidence_ids"][0]
    content = _content(definition_id, evidence_id)
    if title is not None:
        content["title"] = title
    router = DeliverableRouter(_registry(), {definition_id: content}, evidence_id=evidence_id)
    with patched_router(router):
        response = submit_transformation(
            client,
            fixture,
            deliverable_ids=[definition_id],
            formats={definition_id: formats or ["md"]},
            config={
                "audience": audience,
                "tone": "FORMAL",
                "detail": "STANDARD",
                "language": "en",
                "objective": "inform",
                "style": "NEUTRAL",
            },
        )
        assert response.status_code == 201, response.text
        final = _wait(client, response.json()["id"])
    assert final["status"] in {"GENERATED", "GENERATED_WITH_WARNINGS"}, json.dumps(final)[:2000]
    output = final["outputs"][0]
    return fixture, final, output, content, evidence_id


def _regenerate(client, version_id: str, router: DeliverableRouter, *, mode: str, section_id: str = ""):
    with patched_router(router):
        response = client.post(
            f"/api/v1/reviews/{version_id}/regenerate",
            json={"mode": mode, "section_id": section_id, "comment": "Use clearer wording."},
        )
        assert response.status_code == 200, response.text
        transformation_id = response.json()["transformation"]["id"]
        final = _wait(client, transformation_id)
    return final


def test_section_regeneration_creates_next_version_and_preserves_other_sections(client) -> None:
    fixture, final, output, content, evidence_id = _generate(client)
    version_id = output["content_version_id"]
    original = client.get(f"/api/v1/reviews/{version_id}").json()
    original_content = original["version"]["content"]
    original_deliverable = original["version"]["deliverable_record_id"]
    old_artifact_id = original["artifacts"][0]["id"]

    regenerated = copy.deepcopy(content)
    regenerated["title"] = "Router tried to change the title"
    for section in regenerated["sections"]:
        if section["id"] == "summary":
            section["blocks"][0]["text"] = "Revenue was 120 units in the reviewed update."
        else:
            section["blocks"][0]["text"] = "This other section must not replace reviewed bytes."
    router = DeliverableRouter(_registry(), {"writ.executive_brief": regenerated}, evidence_id=evidence_id)
    regen_final = _regenerate(client, version_id, router, mode="section", section_id="summary")
    assert regen_final["status"] in {"GENERATED", "GENERATED_WITH_WARNINGS"}, json.dumps(regen_final)[:2000]
    new_output = regen_final["outputs"][0]
    new_version_id = new_output["content_version_id"]
    assert new_version_id and new_version_id != version_id

    workspace = client.get(f"/api/v1/reviews/{new_version_id}").json()
    assert workspace["version"]["version_number"] == 2
    assert workspace["version"]["parent_version_id"] == version_id
    assert workspace["version"]["deliverable_record_id"] == original_deliverable
    assert workspace["version"]["status"] == "AWAITING_HUMAN_REVIEW"
    # Section mode keeps every top-level field and every non-target section from the source.
    assert workspace["version"]["title"] == original_content["title"]
    original_sections = {section["id"]: section for section in original_content["sections"]}
    new_sections = {section["id"]: section for section in workspace["version"]["content"]["sections"]}
    assert new_sections["summary"]["blocks"][0]["text"] == "Revenue was 120 units in the reviewed update."
    for section_id, section in original_sections.items():
        if section_id != "summary":
            assert new_sections[section_id] == section
    assert len(workspace["versions"]) == 2
    old_summary = next(item for item in workspace["versions"] if item["id"] == version_id)
    assert old_summary["is_latest"] is False
    assert old_summary["superseded_by"] == new_version_id
    assert workspace["artifacts"][0]["content_version_id"] == new_version_id
    assert workspace["artifacts"][0]["parent_artifact_id"] == old_artifact_id
    comparison = client.get(f"/api/v1/reviews/compare?left={version_id}&right={new_version_id}").json()
    assert [item["section_id"] for item in comparison["section_changes"]] == ["summary"]


def test_full_regeneration_creates_next_version_under_same_deliverable(client) -> None:
    fixture, final, output, content, evidence_id = _generate(client)
    version_id = output["content_version_id"]
    original = client.get(f"/api/v1/reviews/{version_id}").json()
    regenerated = copy.deepcopy(content)
    regenerated["title"] = "Executive Brief - Regenerated"
    regenerated["sections"][0]["blocks"][0]["text"] = "Revenue was 120 units after correction."
    router = DeliverableRouter(_registry(), {"writ.executive_brief": regenerated}, evidence_id=evidence_id)
    regen_final = _regenerate(client, version_id, router, mode="full")
    assert regen_final["status"] in {"GENERATED", "GENERATED_WITH_WARNINGS"}, json.dumps(regen_final)[:2000]
    new_version_id = regen_final["outputs"][0]["content_version_id"]
    workspace = client.get(f"/api/v1/reviews/{new_version_id}").json()
    assert workspace["version"]["version_number"] == 2
    assert workspace["version"]["parent_version_id"] == version_id
    assert workspace["version"]["deliverable_record_id"] == original["version"]["deliverable_record_id"]
    assert workspace["version"]["content"]["title"] == "Executive Brief - Regenerated"
    assert len(workspace["versions"]) == 2
    # Old version remains readable and is not the latest approval target.
    old = client.get(f"/api/v1/reviews/{version_id}").json()
    assert old["version"]["status"] == "REGENERATION_REQUESTED"
    assert old["version"]["is_latest"] is False
    old_approval = client.post(f"/api/v1/reviews/{version_id}/approve", json={})
    assert old_approval.status_code == 409


def test_state_transition_guards_and_superseded_approval_export_refusal(client) -> None:
    fixture, final, output, content, evidence_id = _generate(client)
    v1 = output["content_version_id"]
    assert client.post(f"/api/v1/reviews/{v1}/approve", json={"note": "approved v1"}).status_code == 200
    approved_export = client.post("/api/v1/exports", json={"version_ids": [v1], "formats": ["md"]})
    assert approved_export.status_code == 201, approved_export.text
    old_job = approved_export.json()

    edited_content = copy.deepcopy(content)
    edited_content["title"] = "Executive Brief - Second Version"
    edited_content["sections"][0]["blocks"][0]["text"] = "Revenue was 120 units in the second version."
    edit = client.post(
        f"/api/v1/reviews/{v1}/edit",
        json={"content": edited_content, "change_summary": "Second version"},
    )
    assert edit.status_code == 200, edit.text
    v2 = edit.json()["version"]["id"]
    assert edit.json()["version"]["status"] == "AWAITING_HUMAN_REVIEW"
    old = client.get(f"/api/v1/reviews/{v1}").json()
    assert old["version"]["status"] in {"APPROVED", "EXPORT_READY", "DOWNLOADED"}
    assert old["version"]["is_latest"] is False
    assert old["export_eligibility"]["can_export"] is False
    # A prior approval never authorizes export after a newer version exists.
    stale_export = client.post("/api/v1/exports", json={"version_ids": [v1], "formats": ["md"]})
    assert stale_export.status_code == 409
    assert "Only the latest version" in stale_export.json()["detail"]
    stale_download = client.get(old_job["entries"][0]["download_url"])
    assert stale_download.status_code == 409

    # A version with a pending regeneration cannot be approved, rejected or edited.
    regen = client.post(
        f"/api/v1/reviews/{v2}/regenerate",
        json={"mode": "full", "comment": "Try another wording."},
    )
    assert regen.status_code == 200, regen.text
    assert regen.json()["transformation"]["review_source_version_id"] == v2
    assert client.post(f"/api/v1/reviews/{v2}/approve", json={}).status_code == 409
    assert client.post(f"/api/v1/reviews/{v2}/reject", json={"reason": "no"}).status_code == 409
    same = client.post(
        f"/api/v1/reviews/{v2}/edit",
        json={"content": edited_content, "change_summary": "blocked while regenerating"},
    )
    assert same.status_code == 409

    # Rejected versions are closed: no approval, edit or second rejection.
    _fixture2, _final2, output2, content2, _evidence2 = _generate(client, formats=["md"])
    rejected_id = output2["content_version_id"]
    rejected = client.post(f"/api/v1/reviews/{rejected_id}/reject", json={"reason": "Not usable."})
    assert rejected.status_code == 200
    assert client.post(f"/api/v1/reviews/{rejected_id}/approve", json={}).status_code == 409
    assert client.post(f"/api/v1/reviews/{rejected_id}/reject", json={"reason": "Again."}).status_code == 409
    edit_rejected = client.post(
        f"/api/v1/reviews/{rejected_id}/edit",
        json={"content": content2, "change_summary": "Reopen rejected"},
    )
    assert edit_rejected.status_code == 409


def test_source_deletion_revokes_approval_and_commits_revocation(client) -> None:
    _fixture, _final, output, _content_body, evidence_id = _generate(client)
    version_id = output["content_version_id"]
    assert client.post(f"/api/v1/reviews/{version_id}/approve", json={"note": "ok"}).status_code == 200

    from dynamism.db.ces_models import EvidenceRecord
    from dynamism.db.session import transaction

    with transaction() as session:
        evidence = session.get(EvidenceRecord, evidence_id)
        assert evidence is not None
        evidence.lifecycle_status = "deleted"

    export = client.post("/api/v1/exports", json={"version_ids": [version_id], "formats": ["md"]})
    assert export.status_code == 409
    assert "APPROVAL_REVOKED" in export.json()["detail"]
    workspace = client.get(f"/api/v1/reviews/{version_id}").json()
    assert workspace["version"]["status"] == "APPROVAL_REVOKED"
    assert workspace["approvals"][0]["revoked_at"]
    assert "missing or inactive" in workspace["approvals"][0]["revoked_reason"]
    activity = client.get("/api/v1/reviews/activity").json()["items"]
    assert any(item["type"] == "approval.revoked" for item in activity)


def test_audience_change_blocks_export_until_revalidated(client) -> None:
    _fixture, _final, output, _content_body, _evidence_id = _generate(client)
    version_id = output["content_version_id"]
    assert client.post(f"/api/v1/reviews/{version_id}/approve", json={"note": "ok"}).status_code == 200
    from dynamism.db.deliverable_models import TransformationRequest
    from dynamism.db.session import transaction

    with transaction() as session:
        request = session.get(TransformationRequest, output["transformation_id"])
        assert request is not None
        config = json.loads(request.config_json)
        config["audience"] = "TECHNICAL"
        request.config_json = json.dumps(config)

    blocked = client.post("/api/v1/exports", json={"version_ids": [version_id], "formats": ["md"]})
    assert blocked.status_code == 409
    assert blocked.json()["code"] == "SECURITY_GATE_INCOMPLETE"
    assert "stale" in blocked.json()["detail"].lower()

    workspace = client.get(f"/api/v1/reviews/{version_id}").json()
    assert workspace["export_eligibility"]["can_export"] is False
    assert workspace["permissions"]["revalidate"] is True
    revalidated = client.post(f"/api/v1/reviews/{version_id}/revalidate")
    assert revalidated.status_code == 200, revalidated.text
    body = revalidated.json()
    assert body["revalidated"]
    assert body["export_eligibility"]["can_export"] is True
    exported = client.post("/api/v1/exports", json={"version_ids": [version_id], "formats": ["md"]})
    assert exported.status_code == 201, exported.text
    assert client.get(exported.json()["entries"][0]["download_url"]).status_code == 200


def test_security_policy_change_blocks_new_and_existing_export_jobs(client, monkeypatch) -> None:
    _fixture, _final, output, _content_body, _evidence_id = _generate(client)
    version_id = output["content_version_id"]
    assert client.post(f"/api/v1/reviews/{version_id}/approve", json={"note": "ok"}).status_code == 200
    export = client.post("/api/v1/exports", json={"version_ids": [version_id], "formats": ["md"]})
    assert export.status_code == 201, export.text
    job = export.json()

    import dynamism.services.security.service as security_service

    monkeypatch.setattr(security_service, "POLICY_VERSION", "99.0.0")
    new_export = client.post("/api/v1/exports", json={"version_ids": [version_id], "formats": ["md"]})
    assert new_export.status_code == 409
    assert new_export.json()["code"] == "SECURITY_GATE_INCOMPLETE"
    assert "stale" in new_export.json()["detail"].lower()
    old_download = client.get(job["entries"][0]["download_url"])
    assert old_download.status_code == 409
    assert old_download.json()["code"] == "SECURITY_GATE_INCOMPLETE"
    zip_download = client.get(job["zip_url"])
    assert zip_download.status_code == 409


def test_content_hash_tampering_and_stale_approval_are_refused(client) -> None:
    _fixture, _final, output, _content_body, _evidence_id = _generate(client)
    version_id = output["content_version_id"]
    assert client.post(f"/api/v1/reviews/{version_id}/approve", json={"note": "ok"}).status_code == 200

    from dynamism.db.models import DeliverableVersion
    from dynamism.db.session import transaction

    with transaction() as session:
        version = session.get(DeliverableVersion, version_id)
        assert version is not None
        version.content_hash = "0" * 64

    export = client.post("/api/v1/exports", json={"version_ids": [version_id], "formats": ["md"]})
    assert export.status_code == 409
    assert "NOT_APPROVED_FOR_THIS_VERSION" in export.json()["detail"]
    workspace = client.get(f"/api/v1/reviews/{version_id}").json()
    assert workspace["current_approval"] is None
    assert workspace["permissions"]["export"] is False


def test_all_operational_non_image_formats_export_with_matching_hashes(client) -> None:
    specs = {
        "writ.executive_brief": ["md", "pdf", "docx"],
        "writ.faq_document": ["html"],
        "aud.narration_script": ["txt"],
        "dat.normalised_dataset": ["csv", "xlsx", "json"],
        "int.api_contract": ["yaml"],
        "pres.board_deck": ["pptx"],
        "vis.process_diagram": ["svg"],
    }
    fixture = seed_task(client, "Phase 11 all formats")
    evidence_id = fixture["evidence_ids"][0]
    contents = {definition_id: _content(definition_id, evidence_id) for definition_id in specs}
    router = DeliverableRouter(_registry(), contents, evidence_id=evidence_id)
    with patched_router(router):
        response = submit_transformation(
            client,
            fixture,
            deliverable_ids=list(specs),
            formats=specs,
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
        final = _wait(client, response.json()["id"])
    assert final["status"] in {"GENERATED", "GENERATED_WITH_WARNINGS"}, json.dumps(final)[:2000]
    outputs = final["outputs"]
    assert len(outputs) == len(specs)
    version_ids = [output["content_version_id"] for output in outputs]
    for version_id in version_ids:
        workspace = client.get(f"/api/v1/reviews/{version_id}").json()
        assert workspace["eligibility"]["can_approve"] is True, workspace["eligibility"]
        approved = client.post(f"/api/v1/reviews/{version_id}/approve", json={"note": "all formats checked"})
        assert approved.status_code == 200, approved.text
    export = client.post("/api/v1/exports", json={"version_ids": version_ids})
    assert export.status_code == 201, export.text
    job = export.json()
    expected_formats = {"md", "pdf", "docx", "html", "txt", "csv", "xlsx", "json", "yaml", "pptx", "svg"}
    assert {entry["format"] for entry in job["entries"]} == expected_formats
    for entry in job["entries"]:
        download = client.get(entry["download_url"])
        assert download.status_code == 200, entry["format"]
        assert hashlib.sha256(download.content).hexdigest() == entry["sha256"]
        assert download.headers["content-disposition"].startswith("attachment;")
        assert download.headers["x-content-sha256"] == entry["sha256"]
    archive_response = client.get(job["zip_url"])
    assert archive_response.status_code == 200
    with zipfile.ZipFile(io.BytesIO(archive_response.content)) as archive:
        manifest = json.loads(archive.read("MANIFEST.json"))
        assert {item["format"] for item in manifest["files"]} == expected_formats
        for item in manifest["files"]:
            assert hashlib.sha256(archive.read(item["path"])).hexdigest() == item["sha256"]


def test_incomplete_image_inspection_blocks_approval_and_export(client) -> None:
    _fixture, _final, output, _content_body, _evidence_id = _generate(
        client, definition_id="vis.process_diagram", formats=["png"]
    )
    version_id = output["content_version_id"]
    workspace = client.get(f"/api/v1/reviews/{version_id}").json()
    png_gate = next(item for item in workspace["security"]["artifacts"] if item["format"] == "png")
    assert png_gate["outcome"] == "INCOMPLETE"
    assert png_gate["release_reason"] == "incomplete"
    assert workspace["eligibility"]["can_approve"] is False
    assert workspace["permissions"]["approve"] is False
    assert workspace["permissions"]["export"] is False
    approve = client.post(f"/api/v1/reviews/{version_id}/approve", json={})
    assert approve.status_code == 409
    export = client.post("/api/v1/exports", json={"version_ids": [version_id], "formats": ["md"]})
    assert export.status_code == 409
    # Revalidation cannot turn an incomplete image inspection into a pass.
    revalidated = client.post(f"/api/v1/reviews/{version_id}/revalidate")
    assert revalidated.status_code == 200
    remaining = next(item for item in revalidated.json()["security"]["artifacts"] if item["format"] == "png")
    assert remaining["outcome"] == "INCOMPLETE"
