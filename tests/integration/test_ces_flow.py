"""Phase 05 CES through the real API, database, ingestion and understanding pipeline."""

from __future__ import annotations

from tests.integration.test_ingestion_flow import _drain, _project, _task


def _ingest_text_sources(client, project_id: str, texts: list[str]) -> str:
    task_id = _task(
        client,
        project_id,
        [{"kind": "prompt", "text": text, "text_role": "source"} for text in texts],
    )
    assert client.post(f"/api/v1/tasks/{task_id}/start").status_code == 202
    _drain()
    response = client.post(f"/api/v1/tasks/{task_id}/understand")
    assert response.status_code == 200, response.text
    _drain()
    return task_id


def _build(client, task_id: str) -> dict:
    response = client.post(f"/api/v1/tasks/{task_id}/ces/build")
    assert response.status_code == 202, response.text
    return response.json()


def test_ces_build_claims_evidence_and_provenance(client) -> None:
    project_id = _project(client, "CES basic")
    task_id = _ingest_text_sources(
        client,
        project_id,
        ["Revenue was 120 units on 2026-03-12.", "Revenue was 130 units on 2026-04-01."],
    )

    built = _build(client, task_id)
    assert built["evidence_created"] > 0
    assert built["claims_created"] > 0
    assert built["version"] == 1

    claims = client.get(f"/api/v1/tasks/{task_id}/claims").json()
    assert claims["items"], claims
    for claim in claims["items"]:
        assert claim["origin"] in {"source_derived", "ai_extracted", "ai_inferred", "user_provided"}
        assert claim["verification_status"] != "supported" or claim["origin"] == "source_derived"
        assert claim["classification"] in {"PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"}

    detail = client.get(f"/api/v1/claims/{claims['items'][0]['id']}")
    assert detail.status_code == 200, detail.text
    body = detail.json()
    assert body["links"], "every generated claim is linked to its evidence"
    link = next(item for item in body["links"] if item["status"] == "active")
    evidence = link["evidence"]
    assert evidence["text_hash"]
    assert evidence["provenance"]["extractor_id"]
    assert evidence["provenance"]["classification_source"] in {"source", "default"}
    assert evidence["source_id"]
    assert evidence["location"]["location_type"]

    evidence_list = client.get(f"/api/v1/tasks/{task_id}/evidence").json()
    assert evidence_list["items"]
    assert evidence_list["items"][0]["source_content_hash"]

    context = client.get(f"/api/v1/evidence/{evidence['id']}/source-context").json()
    assert context["available"] is True
    assert context["segments"]

    summary = client.get(f"/api/v1/tasks/{task_id}/ces").json()
    assert summary["latest_snapshot"]["version"] == 1
    assert summary["claims"]["total"] == built["claims_created"]
    assert summary["note"]


def test_rebuild_is_idempotent_and_keeps_human_review(client) -> None:
    project_id = _project(client, "CES idempotent")
    task_id = _ingest_text_sources(client, project_id, ["Revenue was 120 units."])
    first = _build(client, task_id)
    assert first["evidence_created"] > 0

    claims = client.get(f"/api/v1/tasks/{task_id}/claims").json()["items"]
    claim_id = claims[0]["id"]
    verify = client.post(
        f"/api/v1/claims/{claim_id}/verify",
        json={"status": "supported", "reason": "span checked by reviewer"},
    )
    assert verify.status_code == 200, verify.text
    assert verify.json()["claim"]["verification_status"] == "supported"
    assert verify.json()["claim"]["human_review_status"] == "confirmed"

    second = _build(client, task_id)
    assert second["evidence_created"] == 0
    assert second["version"] == 2
    reviewed = client.get(f"/api/v1/claims/{claim_id}").json()["claim"]
    assert reviewed["verification_status"] == "supported"
    assert reviewed["human_review_status"] == "confirmed"


def test_conflicting_values_make_a_potential_contradiction(client) -> None:
    project_id = _project(client, "CES conflict")
    task_id = _ingest_text_sources(
        client,
        project_id,
        ["Revenue was 120 units on 2026-03-12.", "Revenue was 130 units on 2026-04-01."],
    )
    _build(client, task_id)

    contradictions = client.get(f"/api/v1/tasks/{task_id}/contradictions").json()["items"]
    assert contradictions, "different values for the same subject must be reported"
    value_conflicts = [item for item in contradictions if item["kind"] == "VALUE_CONFLICT"]
    assert value_conflicts
    conflict = value_conflicts[0]
    assert conflict["status"] == "potential"
    assert conflict["resolution"] == "unresolved"
    assert conflict["left_claim_id"] != conflict["right_claim_id"]
    assert conflict["left_evidence_id"] and conflict["right_evidence_id"]
    assert conflict["left_value"] != conflict["right_value"]
    assert conflict["left_claim"]["verification_status"] != "contradicted"

    # Confirming the contradiction marks both statements, and keeps both.
    resolved = client.post(
        f"/api/v1/contradictions/{conflict['id']}/resolve",
        json={"status": "confirmed", "resolution": "unresolved", "rationale": "Two sources disagree."},
    )
    assert resolved.status_code == 200, resolved.text
    assert resolved.json()["contradiction"]["status"] == "confirmed"
    left = client.get(f"/api/v1/claims/{conflict['left_claim_id']}").json()["claim"]
    right = client.get(f"/api/v1/claims/{conflict['right_claim_id']}").json()["claim"]
    assert left["verification_status"] == "contradicted"
    assert right["verification_status"] == "contradicted"
    assert left["text"] != right["text"]
    history = client.get(f"/api/v1/claims/{left['id']}/history").json()["items"]
    assert any(item["change_type"] == "verify" for item in history)


def test_conflicting_dates_make_a_date_contradiction(client) -> None:
    project_id = _project(client, "CES dates")
    task_id = _ingest_text_sources(client, project_id, ["The audit closed."])
    _build(client, task_id)

    for text in ("Audit closed on 2026-03-12.", "Audit closed on 2026-04-01."):
        created = client.post(
            f"/api/v1/tasks/{task_id}/claims", json={"text": text, "claim_kind": "FACT"}
        )
        assert created.status_code == 201, created.text
    _build(client, task_id)

    assertions = client.get(f"/api/v1/tasks/{task_id}/claims?limit=200").json()["items"]
    assert all(item["text"] not in {"2026-03-12", "2026-04-01"} for item in assertions)
    dated = [item for item in assertions if "Audit closed on" in item["text"]]
    assert len(dated) == 2
    for claim in dated:
        detail = client.get(f"/api/v1/claims/{claim['id']}").json()
        assert detail["temporals"], claim
        assert detail["temporals"][0]["certainty"] == "stated"
    contradictions = client.get(f"/api/v1/tasks/{task_id}/contradictions").json()["items"]
    date_conflicts = [item for item in contradictions if item["kind"] == "DATE_CONFLICT"]
    assert date_conflicts
    assert date_conflicts[0]["left_value"] != date_conflicts[0]["right_value"]


def test_ai_inference_cannot_be_marked_supported_without_evidence(client) -> None:
    project_id = _project(client, "CES guard")
    task_id = _ingest_text_sources(client, project_id, ["Revenue was 120 units."])
    _build(client, task_id)

    created = client.post(
        f"/api/v1/tasks/{task_id}/claims",
        json={"text": "Revenue will double next year.", "claim_kind": "PREDICTION"},
    )
    assert created.status_code == 201, created.text
    claim = created.json()
    assert claim["origin"] == "user_provided"
    assert claim["verification_status"] == "awaiting_review"
    assert claim["human_review_status"] == "in_review"

    refused = client.post(
        f"/api/v1/claims/{claim['id']}/verify",
        json={"status": "supported", "reason": "looks right"},
    )
    assert refused.status_code == 409, refused.text
    assert refused.json()["code"] in {"CONFLICT", "INVALID_TRANSITION"}

    # A status outside the reviewer set is rejected by input validation.
    invalid = client.post(
        f"/api/v1/claims/{claim['id']}/verify",
        json={"status": "verified", "reason": "nope"},
    )
    assert invalid.status_code == 422


def test_link_unlink_and_claim_revision_keep_history(client) -> None:
    project_id = _project(client, "CES links")
    task_id = _ingest_text_sources(client, project_id, ["Revenue was 120 units on 2026-03-12."])
    _build(client, task_id)
    evidence = client.get(f"/api/v1/tasks/{task_id}/evidence").json()["items"][0]

    created = client.post(
        f"/api/v1/tasks/{task_id}/claims",
        json={"text": "Revenue was 120 units.", "claim_kind": "FACT"},
    ).json()
    linked = client.post(
        f"/api/v1/claims/{created['id']}/links",
        json={
            "evidence_id": evidence["id"],
            "role": "PRIMARY",
            "relationship_type": "direct",
            "rationale": "same sentence",
        },
    )
    assert linked.status_code == 201, linked.text
    link_id = linked.json()["link"]["id"]
    assert linked.json()["claim"]["classification"] == evidence["classification"]

    verified = client.post(
        f"/api/v1/claims/{created['id']}/verify",
        json={"status": "supported", "reason": "source text matches"},
    )
    assert verified.status_code == 200, verified.text

    removed = client.delete(
        f"/api/v1/claims/{created['id']}/links/{link_id}",
        params={"reason": "attached to the wrong claim"},
    )
    assert removed.status_code == 200, removed.text
    assert removed.json()["link"]["status"] == "removed"
    assert removed.json()["claim"]["human_review_status"] == "reverification_required"

    history = client.get(f"/api/v1/claims/{created['id']}/history").json()["items"]
    assert [item["change_type"] for item in history][:4] == ["create", "link", "verify", "unlink"][: len(history)]

    edited = client.patch(
        f"/api/v1/claims/{created['id']}",
        json={"text": "Revenue was 120 units in March.", "reason": "clarify the period"},
    )
    assert edited.status_code == 200, edited.text
    successor = edited.json()["claim"]
    assert successor["supersedes_claim_id"] == created["id"]
    old = client.get(f"/api/v1/claims/{created['id']}").json()["claim"]
    assert old["verification_status"] == "superseded"
    assert client.get(f"/api/v1/claims/{created['id']}/history").json()["items"]


def test_evidence_correction_supersedes_and_keeps_the_original(client) -> None:
    project_id = _project(client, "CES correction")
    task_id = _ingest_text_sources(client, project_id, ["Revenue was 120 units on 2026-03-12."])
    _build(client, task_id)
    evidence_items = client.get(f"/api/v1/tasks/{task_id}/evidence").json()["items"]
    evidence = None
    claim_id = None
    for item in evidence_items:
        claims = client.get(f"/api/v1/evidence/{item['id']}").json()["claims"]
        if claims:
            evidence = item
            claim_id = claims[0]["id"]
            break
    assert evidence is not None and claim_id is not None

    corrected = client.post(
        f"/api/v1/evidence/{evidence['id']}/correction",
        json={"corrected_text": "Revenue was 120 units in March 2026.", "reason": "OCR dropped a word"},
    )
    assert corrected.status_code == 201, corrected.text
    body = corrected.json()
    assert body["corrected"]["provenance"]["correction_of"] == evidence["id"]
    assert body["corrected"]["evidence_kind"] == "CORRECTION"
    assert body["original"]["lifecycle_status"] == "superseded"
    assert body["original"]["text"] == evidence["text"]

    original = client.get(f"/api/v1/evidence/{evidence['id']}").json()
    assert original["evidence"]["lifecycle_status"] == "superseded"
    claim = client.get(f"/api/v1/claims/{claim_id}").json()["claim"]
    assert claim["human_review_status"] == "reverification_required"


def test_entities_relationships_and_timeline_are_traceable(client) -> None:
    project_id = _project(client, "CES graph")
    task_id = _ingest_text_sources(
        client, project_id, ["Contact owner@example.com on 2026-03-12 about the incident."]
    )
    _build(client, task_id)

    entities = client.get(f"/api/v1/tasks/{task_id}/entities").json()["items"]
    assert any(item["entity_type"] == "ACCOUNT" for item in entities)
    entity = entities[0]
    assert entity["evidence_id"]
    assert entity["resolution_status"] == "proposed"
    assert entity["resolution_reason"]

    detail = client.get(f"/api/v1/entities/{entity['id']}")
    assert detail.status_code == 200, detail.text
    assert detail.json()["relationships"]

    relationships = client.get(f"/api/v1/tasks/{task_id}/relationships").json()["items"]
    assert any(item["predicate"] == "appears_in" for item in relationships)

    created = client.post(
        f"/api/v1/tasks/{task_id}/relationships",
        json={
            "subject_type": "entity",
            "subject_id": entity["id"],
            "predicate": "works_for",
            "object_type": "evidence",
            "object_id": entity["evidence_id"],
            "relationship_type": "inferred",
            "rationale": "stated in the same sentence",
        },
    )
    assert created.status_code == 201, created.text

    timeline = client.get(f"/api/v1/tasks/{task_id}/timeline").json()["items"]
    assert timeline, "a stated date becomes a timeline event"
    assert timeline[0]["certainty"] in {"stated", "uncertain"}

    manual = client.post(
        f"/api/v1/tasks/{task_id}/timeline",
        json={"description": "Review meeting", "certainty": "inferred", "event_type": "meeting"},
    )
    assert manual.status_code == 201, manual.text
    assert manual.json()["event"]["certainty"] == "inferred"


def test_ces_events_are_recorded_on_the_task_stream(client) -> None:
    project_id = _project(client, "CES events")
    task_id = _ingest_text_sources(client, project_id, ["Revenue was 120 units."])
    _build(client, task_id)

    events = client.get(f"/api/v1/tasks/{task_id}/events?after=0")
    assert events.status_code == 200
    # The durable log is read through the same SSE endpoint; check the table instead
    # of holding the stream open for a build that already finished.
    from sqlalchemy import select

    from dynamism.db.models import EventRecord
    from dynamism.db.session import transaction

    with transaction() as session:
        types = set(
            session.execute(
                select(EventRecord.type).where(EventRecord.task_id == task_id)
            ).scalars()
        )
    assert {"evidence.created", "claim.created", "ces.updated"} <= types


def test_repeated_build_and_duplicate_observations_do_not_duplicate_claims(client) -> None:
    project_id = _project(client, "CES duplicates")
    task_id = _ingest_text_sources(client, project_id, ["Revenue was 120 units."])
    first = _build(client, task_id)
    second = _build(client, task_id)
    third = _build(client, task_id)
    assert second["evidence_created"] == third["evidence_created"] == 0
    claims = client.get(f"/api/v1/tasks/{task_id}/claims").json()["items"]
    assert len(claims) == first["claims_created"]
