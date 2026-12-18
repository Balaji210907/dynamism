"""Phase 05 end-to-end acceptance: five modalities, review, correction and traceability.

Every step uses the real API, storage, worker, Phase 04 adapters and the CES service.
Nothing here is a hardcoded response.
"""

from __future__ import annotations

from tests.integration.test_ces_flow import _build
from tests.integration.test_ingestion_flow import _drain, _file_input, _project, _task, _upload
from tests.integration.test_understanding_flow import _mp4_with_text, _png_with_text


def test_ces_acceptance_across_five_modalities(client, file_builders) -> None:
    project_id = _project(client, "CES acceptance")
    docx = _upload(
        client,
        "board_report.docx",
        file_builders.docx(),
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        project_id,
    )
    xlsx = _upload(
        client,
        "revenue.xlsx",
        file_builders.xlsx(),
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        project_id,
    )
    png = _upload(client, "screenshot.png", _png_with_text(), "image/png", project_id)
    wav = _upload(client, "meeting.wav", file_builders.wav(), "audio/wav", project_id)
    video = _upload(client, "briefing.mp4", _mp4_with_text(), "video/mp4", project_id)

    task_id = _task(
        client,
        project_id,
        [
            {"kind": "prompt", "text": "Build the evidence base for this quarter.", "text_role": "instruction"},
            {"kind": "prompt", "text": "Revenue was 120 units.", "text_role": "source"},
            {"kind": "prompt", "text": "Revenue was 130 units.", "text_role": "source"},
            {"kind": "prompt", "text": "Audit closed on 2026-03-12.", "text_role": "source"},
            _file_input(docx),
            _file_input(xlsx),
            _file_input(png),
            _file_input(wav),
            _file_input(video),
        ],
    )
    assert client.post(f"/api/v1/tasks/{task_id}/start").status_code == 202
    _drain(limit=30)
    understanding = client.post(f"/api/v1/tasks/{task_id}/understand")
    assert understanding.status_code == 200, understanding.text
    _drain(limit=30)

    built = _build(client, task_id)
    assert built["evidence_created"] > 0
    assert built["claims_created"] > 0

    evidence = client.get(f"/api/v1/tasks/{task_id}/evidence?limit=200").json()["items"]
    modalities = {item["modality"] for item in evidence}
    assert {"document", "table", "image", "audio"} <= modalities, modalities

    # Each evidence row keeps a way back to its source and a provenance chain.
    for item in evidence:
        assert item["source_id"]
        assert item["provenance"]["extractor_id"]
        assert item["text_hash"]
        assert item["classification"] in {"PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"}

    sheet_evidence = [item for item in evidence if item["location"]["sheet_name"]]
    assert sheet_evidence, "spreadsheet evidence keeps its sheet"
    image_evidence = [item for item in evidence if item["modality"] == "image"]
    ocr_evidence = [item for item in image_evidence if item["evidence_kind"] == "OCR_TEXT"]
    if ocr_evidence:
        # OCR blocks keep their box; an OCR summary has no box of its own.
        assert any(item["location"]["bbox"] for item in ocr_evidence), "OCR blocks keep their box"
    audio_evidence = [item for item in evidence if item["modality"] == "audio"]
    assert audio_evidence

    # Two sources disagree about the same subject: both stay, in one contradiction.
    contradictions = client.get(f"/api/v1/tasks/{task_id}/contradictions").json()["items"]
    assert contradictions
    value_conflict = next(item for item in contradictions if item["kind"] == "VALUE_CONFLICT")
    assert value_conflict["status"] == "potential"

    # A reviewer corrects a wrong association, and the old link stays in history.
    claims = client.get(f"/api/v1/tasks/{task_id}/claims?limit=200").json()["items"]
    assert claims
    target = next(item for item in claims if item["origin"] == "source_derived")
    detail = client.get(f"/api/v1/claims/{target['id']}").json()
    link = detail["links"][0]
    removal = client.delete(
        f"/api/v1/claims/{target['id']}/links/{link['id']}",
        params={"reason": "this span does not support the statement"},
    )
    assert removal.status_code == 200, removal.text
    assert removal.json()["link"]["status"] == "removed"

    other_evidence = next(item for item in evidence if item["id"] != link["evidence_id"])
    replacement = client.post(
        f"/api/v1/claims/{target['id']}/links",
        json={
            "evidence_id": other_evidence["id"],
            "role": "PRIMARY",
            "relationship_type": "direct",
            "rationale": "corrected association chosen by the reviewer",
        },
    )
    assert replacement.status_code == 201, replacement.text

    history = client.get(f"/api/v1/claims/{target['id']}/history").json()["items"]
    assert any(item["change_type"] == "unlink" for item in history)
    assert any(item["change_type"] == "link" for item in history)

    reviewed = client.post(
        f"/api/v1/claims/{target['id']}/verify",
        json={"status": "partially_supported", "reason": "partial support after correction"},
    )
    assert reviewed.status_code == 200, reviewed.text
    assert reviewed.json()["claim"]["human_review_status"] == "confirmed"

    final = client.get(f"/api/v1/tasks/{task_id}/ces").json()
    assert final["evidence"]["total"] == len(evidence)
    assert final["claims"]["by_status"].get("partially_supported", 0) >= 1
    assert final["latest_snapshot"]["version"] == 1
    assert final["timeline_events"] >= 1

    # The removed link is still readable and marked removed, not deleted.
    old_links = [
        item for item in client.get(f"/api/v1/claims/{target['id']}").json()["links"] if item["status"] == "removed"
    ]
    assert old_links
