"""Phase 10 remedial checks: roles, token principals, audited denials, release binding.

Synthetic values only. These tests exercise the production policy path and the real
release decision, not a copy of it.
"""

from __future__ import annotations

import hashlib
import io
import json

import pytest

from dynamism.services.security import gate, inspection
from dynamism.services.security.policy import (
    ROLE_ACTIONS,
    Action,
    PolicyEnforcer,
    Principal,
    PrincipalConfigError,
    Role,
    bearer_token,
    load_principals,
    principal_from_token,
)
from dynamism.services.security.service import release_block_reason
from dynamism.services.security.verification import VerificationResult


# --------------------------------------------------------------------- roles / tokens
def test_every_role_is_default_deny() -> None:
    viewer = Principal(id="prf_v", display_name="Viewer", role=Role.VIEWER.value, allowed_actions=ROLE_ACTIONS[Role.VIEWER.value])
    assert viewer.can(Action.PROJECT_READ) is True
    assert viewer.can(Action.PROJECT_WRITE) is False
    assert viewer.can(Action.DELIVERABLE_WRITE) is False
    assert viewer.can(Action.RELEASE_APPROVE) is False
    assert viewer.can(Action.SECURITY_WRITE) is False

    contributor = Principal(id="prf_c", display_name="Contributor", role=Role.CONTRIBUTOR.value, allowed_actions=ROLE_ACTIONS[Role.CONTRIBUTOR.value])
    assert contributor.can(Action.DELIVERABLE_WRITE) is True
    assert contributor.can(Action.RELEASE_APPROVE) is False
    assert contributor.can(Action.SECURITY_WRITE) is False

    reviewer = Principal(id="prf_r", display_name="Reviewer", role=Role.REVIEWER.value, allowed_actions=ROLE_ACTIONS[Role.REVIEWER.value])
    assert reviewer.can(Action.RELEASE_APPROVE) is True
    assert reviewer.can(Action.DELIVERABLE_WRITE) is False

    owner = Principal(id="prf_o", display_name="Owner", role=Role.OWNER.value, allowed_actions=ROLE_ACTIONS[Role.OWNER.value])
    assert owner.can(Action.SECURITY_WRITE) is False
    assert owner.can(Action.SETTINGS_WRITE) is False
    assert owner.can(Action.DELIVERABLE_WRITE) is True

    officer = Principal(id="prf_s", display_name="Officer", role=Role.SECURITY_OFFICER.value, allowed_actions=ROLE_ACTIONS[Role.SECURITY_OFFICER.value])
    assert officer.can(Action.SECURITY_WRITE) is True
    assert officer.can(Action.DELIVERABLE_WRITE) is False


def test_clearance_limits_classified_reads() -> None:
    from dynamism.errors import DynamismError
    from dynamism.services.security.policy import ROLE_CLEARANCE

    assert ROLE_CLEARANCE[Role.VIEWER.value] == "INTERNAL"
    assert ROLE_CLEARANCE[Role.REVIEWER.value] == "CONFIDENTIAL"
    viewer = PolicyEnforcer(
        Principal(
            id="prf_v",
            display_name="Viewer",
            role=Role.VIEWER.value,
            clearance="INTERNAL",
            allowed_actions=ROLE_ACTIONS[Role.VIEWER.value],
        )
    )
    assert viewer.allows_classification("PUBLIC") is True
    assert viewer.allows_classification("INTERNAL") is True
    assert viewer.allows_classification("CONFIDENTIAL") is False
    assert viewer.allows_classification("RESTRICTED") is False
    with pytest.raises(DynamismError) as refused:
        viewer.enforce_clearance("CONFIDENTIAL")
    assert refused.value.code.value == "FORBIDDEN"


def test_project_scope_denies_a_known_but_foreign_project() -> None:
    principal = Principal(
        id="prf_scope",
        display_name="Scoped",
        role=Role.VIEWER.value,
        project_scope=frozenset({"prj_a"}),
        allowed_actions=ROLE_ACTIONS[Role.VIEWER.value],
    )
    assert principal.can(Action.PROJECT_READ, "prj_a") is True
    assert principal.can(Action.PROJECT_READ, "prj_b") is False
    assert principal.can(Action.RELEASE_APPROVE, "prj_a") is False


def test_token_registry_matches_hashes_and_refuses_unknown_tokens() -> None:
    token = "tok_synthetic_reviewer"
    registry = json.dumps(
        [
            {
                "id": "prf_rev",
                "name": "Reviewer",
                "role": "reviewer",
                "projects": ["prj_a"],
                "token_sha256": hashlib.sha256(token.encode()).hexdigest(),
            }
        ]
    )
    principal = principal_from_token(token, registry)
    assert principal is not None
    assert principal.id == "prf_rev"
    assert principal.project_scope == frozenset({"prj_a"})
    assert principal_from_token("wrong-token", registry) is None
    assert principal_from_token(None, registry) is None


def test_invalid_registry_and_unknown_role_fail_closed() -> None:
    with pytest.raises(PrincipalConfigError):
        load_principals("{not json")
    with pytest.raises(PrincipalConfigError):
        principal_from_token(
            "x",
            json.dumps([{"id": "prf_x", "role": "superuser", "token_sha256": "0" * 64}]),
        )


def test_bearer_header_parsing() -> None:
    assert bearer_token("Bearer abc") == "abc"
    assert bearer_token("bearer  abc ") == "abc"
    assert bearer_token("Basic abc") is None
    assert bearer_token(None) is None


# --------------------------------------------------------------------- audited denial
def test_refused_action_writes_an_identifier_only_audit_row(settings) -> None:
    from fastapi.testclient import TestClient

    from dynamism.db.models import AuditEvent
    from dynamism.db.session import transaction
    from dynamism.main import create_app

    token = "tok_viewer_for_audit"
    registry = json.dumps(
        [
            {
                "id": "prf_audit_viewer",
                "name": "Viewer",
                "role": "viewer",
                "token_sha256": hashlib.sha256(token.encode()).hexdigest(),
            }
        ]
    )
    app = create_app(settings.model_copy(update={"security_principals_json": registry}))
    with TestClient(app) as client:
        assert client.get("/api/v1/projects").status_code == 401
        denied = client.post(
            "/api/v1/projects",
            json={"name": "Should not exist"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert denied.status_code == 403, denied.text
        assert denied.json()["code"] == "FORBIDDEN"
        allowed = client.get("/api/v1/projects", headers={"Authorization": f"Bearer {token}"})
        assert allowed.status_code == 200

    with transaction() as session:
        rows = list(session.query(AuditEvent).filter(AuditEvent.action == "access.denied").all())
    assert rows, "a refused action must write an access.denied audit row"
    payload = json.loads(rows[-1].payload_json)
    assert payload["action"] == "project:write"
    assert rows[-1].actor == "prf_audit_viewer"
    assert token not in rows[-1].payload_json


def test_project_list_hides_projects_outside_the_principal_scope(app, client) -> None:
    from dynamism.api.deps import policy
    from dynamism.services.security.policy import ROLE_ACTIONS, PolicyEnforcer, Principal, Role

    visible = client.post("/api/v1/projects", json={"name": "Visible"}).json()["id"]
    hidden = client.post("/api/v1/projects", json={"name": "Hidden"}).json()["id"]
    scoped = PolicyEnforcer(
        Principal(
            id="prf_list",
            display_name="Scoped reader",
            role=Role.VIEWER.value,
            project_scope=frozenset({visible}),
            allowed_actions=ROLE_ACTIONS[Role.VIEWER.value],
        )
    )
    app.dependency_overrides[policy] = lambda: scoped
    try:
        listed = client.get("/api/v1/projects")
        assert listed.status_code == 200
        ids = {item["id"] for item in listed.json()["items"]}
        assert visible in ids
        assert hidden not in ids
        assert client.get(f"/api/v1/projects/{hidden}").status_code == 403
    finally:
        app.dependency_overrides.pop(policy, None)


def test_tenant_principals_are_isolated(settings) -> None:
    from fastapi.testclient import TestClient

    from dynamism.main import create_app

    token_a = "tok_tenant_a_admin"
    token_b = "tok_tenant_b_admin"
    registry = json.dumps(
        [
            {
                "id": "prf_a",
                "name": "Tenant A admin",
                "role": "administrator",
                "tenant": "tnt_a",
                "token_sha256": hashlib.sha256(token_a.encode()).hexdigest(),
            },
            {
                "id": "prf_b",
                "name": "Tenant B admin",
                "role": "administrator",
                "tenant": "tnt_b",
                "token_sha256": hashlib.sha256(token_b.encode()).hexdigest(),
            },
        ]
    )
    app = create_app(settings.model_copy(update={"security_principals_json": registry}))
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}
    with TestClient(app) as client:
        created = client.post("/api/v1/projects", json={"name": "A secret project"}, headers=headers_a)
        assert created.status_code == 201, created.text
        project_id = created.json()["id"]
        assert created.json()["tenant_id"] == "tnt_a"

        assert client.get(f"/api/v1/projects/{project_id}", headers=headers_b).status_code == 403
        assert client.get(f"/api/v1/projects/{project_id}", headers=headers_a).status_code == 200
        listed_b = client.get("/api/v1/projects", headers=headers_b).json()["items"]
        assert project_id not in {item["id"] for item in listed_b}
        listed_a = client.get("/api/v1/projects", headers=headers_a).json()["items"]
        assert project_id in {item["id"] for item in listed_a}

        task_b = client.post(
            "/api/v1/tasks",
            json={"project_id": project_id, "title": "Foreign task", "inputs": [{"kind": "prompt", "text": "x"}]},
            headers=headers_b,
        )
        assert task_b.status_code == 403
        task_a = client.post(
            "/api/v1/tasks",
            json={"project_id": project_id, "title": "Own task", "inputs": [{"kind": "prompt", "text": "x"}]},
            headers=headers_a,
        )
        assert task_a.status_code in {201, 200}, task_a.text

        # The tenant boundary also applies to a second project created by tenant B.
        created_b = client.post("/api/v1/projects", json={"name": "B project"}, headers=headers_b)
        assert created_b.status_code == 201
        assert created_b.json()["tenant_id"] == "tnt_b"
        assert client.get(f"/api/v1/projects/{created_b.json()['id']}", headers=headers_a).status_code == 403


def test_local_principal_is_unchanged_without_a_registry(settings) -> None:
    from fastapi.testclient import TestClient

    from dynamism.main import create_app

    app = create_app(settings)
    with TestClient(app) as client:
        assert client.get("/api/v1/projects").status_code == 200


# --------------------------------------------------------------------- gate / release
def test_approval_cannot_turn_a_mandatory_failure_into_a_pass() -> None:
    decision = gate.evaluate_gate(
        authorized=True,
        project_access=True,
        audience="RESTRICTED_AUTHORISED",
        classification="CREDENTIALS_SECRETS",
        disclosure_action="BLOCK",
        inspection=inspection.inspect_bytes("md", b"key sk-abcdefghijklmnop1234"),
        verification=VerificationResult("VERIFIED", {}, [], {}, True),
        integrity_ok=True,
        blocking_findings=1,
        approval_status="APPROVED",
    )
    assert decision.outcome == "BLOCKED"
    assert decision.release_blocked is True


def _artifact(status: str, *, decision_hash: str | None, current_hash: str = "a" * 64, gate_id: str = "sgt_1"):
    class Row:
        security_status = status
        content_sha256 = current_hash
        security_json = json.dumps(
            {
                "outcome": status,
                "release_blocked": status in {"FAIL", "BLOCKED"},
                "gate_id": gate_id,
                "content_sha256": decision_hash,
                "policy_version": "10.0.0",
                "audience": "MANAGEMENT",
            }
        )

    return Row


def test_release_is_bound_to_the_inspected_file_hash() -> None:
    assert release_block_reason(_artifact("PASS", decision_hash="a" * 64)) is None
    assert release_block_reason(_artifact("PASS", decision_hash="b" * 64)) == "stale"
    assert release_block_reason(_artifact("PASS", decision_hash=None)) == "stale"
    assert release_block_reason(_artifact("PASS", decision_hash="a" * 64, gate_id="")) == "pending"
    assert release_block_reason(_artifact("PENDING", decision_hash=None)) == "pending"
    assert release_block_reason(_artifact("FAIL", decision_hash="a" * 64)) == "blocked"
    assert release_block_reason(_artifact("BLOCKED", decision_hash="a" * 64)) == "blocked"
    assert release_block_reason(_artifact("INCOMPLETE", decision_hash="a" * 64)) is None
    assert release_block_reason(_artifact("INCOMPLETE", decision_hash="a" * 64), strict_incomplete=True) == "incomplete"


# --------------------------------------------------------------------- hidden metadata
def test_docx_comment_metadata_with_a_secret_is_detected() -> None:
    from docx import Document

    document = Document()
    document.add_paragraph("Visible text.")
    document.core_properties.comments = "Temporary key sk-commentsecret123456"
    buffer = io.BytesIO()
    document.save(buffer)
    result = inspection.inspect_bytes("docx", buffer.getvalue())
    assert result.status == "COMPLETE"
    categories = {item.category for item in result.findings}
    assert "API_KEY" in categories
    assert all("sk-commentsecret123456" not in item.masked_value for item in result.findings)


def test_pdf_document_metadata_with_a_secret_is_detected() -> None:
    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.add_metadata({"/Author": "sk-pdfmetadata1234567890"})
    buffer = io.BytesIO()
    writer.write(buffer)
    result = inspection.inspect_bytes("pdf", buffer.getvalue())
    assert result.status == "INCOMPLETE"  # no text layer: reported honestly
    assert any(item.category == "API_KEY" and item.location == "metadata" for item in result.findings)
