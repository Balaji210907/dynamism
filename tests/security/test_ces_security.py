"""CES security: scoping, authorisation, malformed input and audit integrity."""

from __future__ import annotations

from tests.integration.test_ces_flow import _build, _ingest_text_sources
from tests.integration.test_ingestion_flow import _project


def _enforcer(project_scope: frozenset[str] | None, actions: frozenset | None = None):
    from dynamism.services.security.policy import LOCAL_ALLOWED, PolicyEnforcer, Principal

    return PolicyEnforcer(
        Principal(
            id="prc_test",
            display_name="Scoped reviewer",
            project_scope=project_scope,
            allowed_actions=actions if actions is not None else frozenset(LOCAL_ALLOWED),
        )
    )


def test_cross_project_read_and_write_are_denied(app, client) -> None:
    from dynamism.api.deps import policy

    project_id = _project(client, "CES scope A")
    task_id = _ingest_text_sources(client, project_id, ["Revenue was 120 units."])
    _build(client, task_id)
    claim_id = client.get(f"/api/v1/tasks/{task_id}/claims").json()["items"][0]["id"]

    app.dependency_overrides[policy] = lambda: _enforcer(frozenset({"prj_some_other_project"}))
    try:
        read = client.get(f"/api/v1/claims/{claim_id}")
        assert read.status_code == 403
        assert read.json()["code"] == "PROJECT_SCOPE_DENIED"
        build = client.post(f"/api/v1/tasks/{task_id}/ces/build")
        assert build.status_code == 403
        evidence = client.get(f"/api/v1/tasks/{task_id}/evidence")
        assert evidence.status_code == 403
    finally:
        app.dependency_overrides.pop(policy, None)


def test_reader_without_write_or_review_permission_is_denied(app, client) -> None:
    from dynamism.api.deps import policy
    from dynamism.services.security.policy import Action

    project_id = _project(client, "CES read only")
    task_id = _ingest_text_sources(client, project_id, ["Revenue was 120 units."])
    _build(client, task_id)
    claim_id = client.get(f"/api/v1/tasks/{task_id}/claims").json()["items"][0]["id"]

    app.dependency_overrides[policy] = lambda: _enforcer(None, frozenset({Action.EVIDENCE_READ}))
    try:
        assert client.get(f"/api/v1/claims/{claim_id}").status_code == 200
        refused = client.post(
            f"/api/v1/claims/{claim_id}/verify",
            json={"status": "supported", "reason": "reader tries to verify"},
        )
        assert refused.status_code == 403
        denied = client.post(
            f"/api/v1/tasks/{task_id}/claims",
            json={"text": "A claim a reader may not create."},
        )
        assert denied.status_code == 403
    finally:
        app.dependency_overrides.pop(policy, None)


def test_evidence_from_another_task_cannot_be_linked(client) -> None:
    project_id = _project(client, "CES cross link")
    task_a = _ingest_text_sources(client, project_id, ["Revenue was 120 units."])
    task_b = _ingest_text_sources(client, project_id, ["Revenue was 999 units."])
    _build(client, task_a)
    _build(client, task_b)
    claim = client.get(f"/api/v1/tasks/{task_a}/claims").json()["items"][0]
    foreign = client.get(f"/api/v1/tasks/{task_b}/evidence").json()["items"][0]

    response = client.post(
        f"/api/v1/claims/{claim['id']}/links",
        json={
            "evidence_id": foreign["id"],
            "role": "PRIMARY",
            "rationale": "wrong task",
        },
    )
    assert response.status_code == 403
    assert response.json()["code"] == "PROJECT_SCOPE_DENIED"


def test_malformed_payloads_are_rejected(client) -> None:
    project_id = _project(client, "CES malformed")
    task_id = _ingest_text_sources(client, project_id, ["Revenue was 120 units."])
    _build(client, task_id)

    empty = client.post(f"/api/v1/tasks/{task_id}/claims", json={"text": ""})
    assert empty.status_code == 422
    bad_role = client.post(
        f"/api/v1/tasks/{task_id}/claims",
        json={"text": "A claim.", "claim_kind": "NONSENSE"},
    )
    assert bad_role.status_code == 409
    unknown = client.get("/api/v1/claims/clm_does_not_exist")
    assert unknown.status_code == 404
    missing_evidence = client.post(
        f"/api/v1/tasks/{task_id}/claims",
        json={"text": "A claim.", "evidence_id": "evd_missing"},
    )
    assert missing_evidence.status_code == 404
    bad_resolve = client.post(
        "/api/v1/contradictions/ctr_missing/resolve",
        json={"status": "confirmed", "resolution": "unresolved", "rationale": "test"},
    )
    assert bad_resolve.status_code == 404


def test_evidence_span_update_is_blocked_by_the_database(client) -> None:
    from sqlalchemy import text
    from sqlalchemy.exc import DBAPIError

    from dynamism.db.session import transaction

    project_id = _project(client, "CES immutable")
    task_id = _ingest_text_sources(client, project_id, ["Revenue was 120 units."])
    _build(client, task_id)
    evidence = client.get(f"/api/v1/tasks/{task_id}/evidence").json()["items"][0]

    failed = False
    try:
        with transaction() as session:
            session.execute(
                text("UPDATE evidence_record SET text = 'tampered' WHERE id = :id"),
                {"id": evidence["id"]},
            )
    except DBAPIError:
        failed = True
    assert failed, "the database must refuse to rewrite a quoted span"
    unchanged = client.get(f"/api/v1/evidence/{evidence['id']}").json()["evidence"]
    assert unchanged["text"] == evidence["text"]


def test_audit_chain_stays_valid_and_holds_no_source_text(client) -> None:
    from sqlalchemy import select

    from dynamism.db.models import AuditEvent
    from dynamism.db.session import transaction
    from dynamism.services.security import audit

    project_id = _project(client, "CES audit")
    secret_text = "Revenue was 120 units and the codeword is PLUMBUS."
    task_id = _ingest_text_sources(client, project_id, [secret_text])
    _build(client, task_id)
    claim_id = client.get(f"/api/v1/tasks/{task_id}/claims").json()["items"][0]["id"]
    client.post(
        f"/api/v1/claims/{claim_id}/verify",
        json={"status": "supported", "reason": "checked"},
    )
    client.delete(
        f"/api/v1/claims/{claim_id}/links/{client.get(f'/api/v1/claims/{claim_id}').json()['links'][0]['id']}",
        params={"reason": "wrong association"},
    )

    with transaction() as session:
        valid, bad = audit.verify_chain(session)
        rows = list(
            session.execute(
                select(AuditEvent.payload_json).where(AuditEvent.resource_type.in_(["claim", "claim_evidence"]))
            ).scalars()
        )
    assert valid is True, f"audit chain broke at seq {bad}"
    assert rows
    assert all("PLUMBUS" not in payload for payload in rows)
