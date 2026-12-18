"""Shared Phase 07 test helpers. No production code imports this module."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from dynamism.db.models import Claim, EvidenceRecord, IngestionSource
from dynamism.db.session import transaction
from dynamism.errors import DynamismError, ErrorCode
from dynamism.ids import new_id


def make_project(client, name: str = "Phase 07 project") -> str:
    response = client.post("/api/v1/projects", json={"name": name})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def make_task(client, project_id: str, title: str = "Phase 07 task") -> str:
    response = client.post(
        "/api/v1/tasks",
        json={
            "project_id": project_id,
            "title": title,
            "inputs": [{"kind": "prompt", "text": "Fixture source input.", "text_role": "source"}],
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def seed_evidence(
    project_id: str,
    task_id: str,
    texts: list[str],
    *,
    classification: str = "INTERNAL",
    claims: list[str] | None = None,
) -> list[str]:
    """Insert real CES rows for a task created through the API. Returns evidence ids."""
    evidence_ids: list[str] = []
    with transaction() as session:
        source = (
            session.query(IngestionSource)
            .filter(IngestionSource.task_id == task_id, IngestionSource.deleted_at.is_(None))
            .first()
        )
        assert source is not None
        for index, text in enumerate(texts):
            evidence = EvidenceRecord(
                id=new_id("evd"),
                project_id=project_id,
                task_id=task_id,
                source_id=source.id,
                source_version=source.schema_version or 1,
                source_content_hash=source.content_hash,
                modality="document",
                evidence_kind="QUOTE",
                text=text,
                text_hash=hashlib.sha256(text.encode("utf-8")).hexdigest(),
                location_type="span",
                section_path=f"section-{index + 1}",
                extractor_id="fixture@1.0",
                adapter_version="1.0",
                extraction_confidence=1.0,
                confidence_basis="not_applicable",
                evidence_class="extracted",
                classification=classification,
                classification_source="source",
                lifecycle_status="active",
                version=1,
            )
            session.add(evidence)
            evidence_ids.append(evidence.id)
        for text in claims or []:
            claim = Claim(
                id=new_id("clm"),
                project_id=project_id,
                task_id=task_id,
                text=text,
                normalised_text=text.lower(),
                claim_kind="FACT",
                origin="source_derived",
                verification_status="supported",
                human_review_status="not_reviewed",
                verification_basis="deterministic_span_match",
                classification=classification,
                classification_source="evidence",
                source_id=source.id,
                version=1,
            )
            session.add(claim)
    return evidence_ids


def seed_task(
    client,
    *,
    texts: list[str] | None = None,
    classification: str = "INTERNAL",
    claims: list[str] | None = None,
    name: str = "Phase 07 project",
) -> dict[str, Any]:
    project_id = make_project(client, name)
    task_id = make_task(client, project_id)
    evidence_ids = seed_evidence(
        project_id, task_id, texts or ["Revenue was 120 units at the close of March."],
        classification=classification, claims=claims
    )
    return {"project_id": project_id, "task_id": task_id, "evidence_ids": evidence_ids}


class StubRouter:
    """Deterministic router stub for tests. Always labels itself as a mock runtime."""

    def __init__(
        self,
        outputs: list[Any] | None = None,
        *,
        capabilities: dict[str, list[str]] | None = None,
        caps_error: Exception | None = None,
        delay: float = 0.0,
        error: Exception | None = None,
        is_mock: bool = True,
    ) -> None:
        self.outputs = list(outputs or [])
        self.capabilities_map = capabilities if capabilities is not None else {"chat": ["mdl_stub"]}
        self.caps_error = caps_error
        self.delay = delay
        self.error = error
        self.is_mock = is_mock
        self.calls: list[dict[str, Any]] = []

    def capabilities(self) -> dict[str, Any]:
        if self.caps_error is not None:
            raise self.caps_error
        return {"capabilities": self.capabilities_map, "models": len(self.capabilities_map)}

    def generate(self, messages: list[dict[str, str]], **kwargs: Any) -> dict[str, Any]:
        self.calls.append({"messages": messages, **kwargs})
        if self.delay:
            time.sleep(self.delay)
        if self.error is not None:
            raise self.error
        output = self.outputs.pop(0) if self.outputs else {
            "summary": "Stub summary.",
            "findings": [],
            "limitations": [],
        }
        if isinstance(output, Exception):
            raise output
        if isinstance(output, str):
            content = output
            parsed = None
        else:
            content = json.dumps(output)
            parsed = output
        return {
            "status": "ok",
            "request_id": kwargs.get("request_id"),
            "output": {"content": content, "parsed": parsed},
            "model": {
                "id": "mdl_stub",
                "name": "stub-instruct",
                "runtime": "stub",
                "version_digest": "sha256:stub",
                "is_mock": self.is_mock,
            },
            "usage": {"completion_tokens": 12, "total_tokens": 24},
            "timing": {"total_ms": 10},
        }


RESEARCH_OUTPUT = {
    "summary": "Revenue was 120 units.",
    "findings": [
        {
            "statement": "Revenue was 120 units.",
            "evidence_ids": [],
            "kind": "direct_observation",
        }
    ],
    "limitations": ["No quarterly comparison is stated."],
}


def research_output(evidence_id: str, statement: str = "Revenue was 120 units.") -> dict[str, Any]:
    return {
        "summary": statement,
        "findings": [
            {"statement": statement, "evidence_ids": [evidence_id], "kind": "direct_observation"}
        ],
        "limitations": ["No comparison is stated."],
    }


def summary_output(evidence_id: str, point: str = "Revenue was 120 units.") -> dict[str, Any]:
    return {
        "summary": point,
        "key_points": [
            {"point": point, "evidence_ids": [evidence_id], "kind": "source_derived_claim"}
        ],
        "open_questions": ["What was the prior period?"],
    }


def evidence_analysis_output(evidence_id: str, statement: str = "Revenue was 120 units.") -> dict[str, Any]:
    return {
        "summary": statement,
        "claims": [
            {"statement": statement, "evidence_ids": [evidence_id], "kind": "source_derived_claim"},
            {"statement": "Revenue will rise next quarter.", "evidence_ids": [], "kind": "ai_inference"},
        ],
        "gaps": ["No forecast source is present."],
    }


def governance_output(evidence_id: str) -> dict[str, Any]:
    return {
        "overall": "One claim needs a stronger citation.",
        "findings": [
            {
                "code": "UNSUPPORTED_CLAIM",
                "severity": "medium",
                "target": "claim-1",
                "detail": "The claim has no linked source.",
                "evidence_ids": [evidence_id],
            }
        ],
    }


def execute(
    client,
    agent_id: str,
    project_id: str,
    task_id: str,
    *,
    instruction: str = "Analyse the permitted evidence.",
    stub: StubRouter | None = None,
    **extra: Any,
):
    from dynamism.api.v1 import agents as agents_api

    router = stub or StubRouter()
    previous = agents_api._network
    agents_api._network = lambda: router
    try:
        response = client.post(
            f"/api/v1/agents/{agent_id}/executions",
            json={
                "project_id": project_id,
                "task_id": task_id,
                "instruction": instruction,
                **extra,
            },
        )
    finally:
        agents_api._network = previous
    return response, router


def unavailable_error() -> DynamismError:
    return DynamismError(
        ErrorCode.MODEL_UNAVAILABLE, 503, "Local inference failed", "The gateway is not running."
    )
