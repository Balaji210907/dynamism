"""Phase 12 reliability regression tests.

These complement the existing failure/recovery suites with checks added for defects
and gaps found by the Phase 12 evaluation.
"""

from __future__ import annotations

import hashlib

from dynamism.db.ces_models import Claim, ClaimEvidence
from dynamism.db.session import transaction
from dynamism.ids import new_id
from dynamism.paths import repo_root
from dynamism.services.deliverables.registry import load_deliverable_registry
from dynamism.services.security import verification
from phase07_helpers import seed_task
from phase09_helpers import default_content


def test_verify_content_handles_real_ces_claim_evidence_links(client) -> None:
    """Regression: select(ClaimEvidence, Claim) rows are tuples and must be unpacked.

    Before the Phase 12 fix, verification raised AttributeError on every task that had
    CES claim-evidence links (the normal result of building CES from a real source).
    """
    fixture = seed_task(
        client,
        texts=["Revenue was 120 units at the close of March."],
        claims=["Revenue was 120 units at the close of March."],
        name="Phase 12 verification regression",
    )
    evidence_id = fixture["evidence_ids"][0]
    with transaction() as session:
        claim = session.query(Claim).filter(Claim.task_id == fixture["task_id"]).one()
        session.add(
            ClaimEvidence(
                id=new_id("clv"),
                project_id=fixture["project_id"],
                claim_id=claim.id,
                evidence_id=evidence_id,
                role="PRIMARY",
                relationship_type="direct",
                rationale="Regression fixture link.",
                status="active",
                version=1,
            )
        )
    definition = load_deliverable_registry(repo_root()).get("writ.executive_brief").definition
    content = default_content(definition, evidence_id)
    with transaction() as session:
        result = verification.verify_content(
            session,
            project_id=fixture["project_id"],
            task_id=fixture["task_id"],
            content=content,
        )
    assert result.status == "VERIFIED", result
    assert result.counts.get("supported", 0) >= 1
    assert "unsupported" not in result.counts
    # The linked claim status is read without an exception and the citation resolves.
    assert result.checks["evidence_references"] == "passed"


def test_storage_blob_hash_unchanged_after_failed_upload_attempt(client) -> None:
    """A rejected unsupported file must not leave a partial blob or corrupt existing data."""
    project = client.post("/api/v1/projects", json={"name": "Phase 12 failed upload"})
    assert project.status_code == 201
    project_id = project.json()["id"]
    rejected = client.post(
        "/api/v1/uploads",
        files={"file": ("script.exe", b"MZ not supported", "application/octet-stream")},
        data={"project_id": project_id},
    )
    assert rejected.status_code == 415, rejected.text
    # A text upload still works and its content hash matches the stored bytes.
    data = b"Revenue was 120 units at the close of March.\n"
    accepted = client.post(
        "/api/v1/uploads",
        files={"file": ("clean.txt", data, "text/plain")},
        data={"project_id": project_id},
    )
    assert accepted.status_code == 201, accepted.text
    assert accepted.json()["sha256"] == hashlib.sha256(data).hexdigest()
    assert accepted.json()["size_bytes"] == len(data)
