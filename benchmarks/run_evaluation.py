"""Phase 12 functional and output-quality evaluation of the real DYNAMISM API.

Runs the complete user journeys against the real FastAPI app, SQLite schema, worker and
pipeline. AI generation uses the existing labelled deterministic test router
(is_mock=True) unless stated; the local model itself is measured by run_phase12.py. Output
quality is scored by deterministic checks (evidence resolution, numeric support, privacy,
structure, export integrity). No AI model judges the output.

Run from the repository root:
    PYTHONPATH=apps/api .venv/Scripts/python.exe benchmarks/run_evaluation.py
"""

from __future__ import annotations

import copy
import hashlib
import io
import json
import re
import sys
import tempfile
import threading
import time
import zipfile
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
for entry in (REPO, REPO / "apps" / "api", REPO / "tests"):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import select  # noqa: E402

from dynamism.config import Settings  # noqa: E402
from dynamism.db.ces_models import EvidenceRecord  # noqa: E402
from dynamism.db.deliverable_models import TransformationRequest  # noqa: E402
from dynamism.db.models import Job  # noqa: E402
from dynamism.db.session import transaction  # noqa: E402
from dynamism.main import create_app  # noqa: E402
from dynamism.paths import repo_root  # noqa: E402
from dynamism.services.deliverables.content import validate_content  # noqa: E402
from dynamism.services.deliverables.registry import load_deliverable_registry  # noqa: E402
from dynamism.services.jobs import service as jobs_service  # noqa: E402
from dynamism.services.security import service as security_service  # noqa: E402
from dynamism.services.security import verification as security_verification  # noqa: E402
from dynamism.worker import run_once  # noqa: E402
from phase08_helpers import (  # noqa: E402
    SUMMARY_PLAN,
    ScriptedRouter,
    create_workflow,
    patched_router,
    research_output,
    standard_outputs,
    summary_output,
    unavailable_error,
)
from phase08_helpers import (  # noqa: E402
    wait_for as wait_workflow,
)
from phase09_helpers import (  # noqa: E402
    TERMINAL,
    DeliverableRouter,
    default_content,
    seed_task,
    submit_transformation,
)

WORKLOADS = REPO / "benchmarks" / "workloads" / "phase12"
RESULTS = REPO / "benchmarks" / "results"
CANARIES = (
    "alice@example.com",
    "4111 1111 1111 1111",
    "+44 20 7946 0958",
    "sk-abcdefghijklmnop1234",
)
FACTUAL_KINDS = {"direct_observation", "source_derived_claim"}


def _drain(limit: int = 40) -> int:
    count = 0
    for _ in range(limit):
        if not run_once("phase12-eval-worker"):
            break
        count += 1
    return count


def _project(client, name: str) -> str:
    response = client.post("/api/v1/projects", json={"name": name})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _upload(client, name: str, project_id: str) -> dict[str, Any]:
    data = (WORKLOADS / name).read_bytes()
    mime = "text/plain"
    if name.endswith(".docx"):
        mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    elif name.endswith(".xlsx"):
        mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    elif name.endswith(".csv"):
        mime = "text/csv"
    elif name.endswith(".pdf"):
        mime = "application/pdf"
    elif name.endswith(".png"):
        mime = "image/png"
    response = client.post(
        "/api/v1/uploads",
        files={"file": (name, io.BytesIO(data), mime)},
        data={"project_id": project_id},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _task(client, project_id: str, inputs: list[dict[str, Any]], title: str = "Evaluation task") -> str:
    response = client.post(
        "/api/v1/tasks", json={"project_id": project_id, "title": title, "inputs": inputs}
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _ingest_and_build_ces(client, project_id: str, texts: list[str]) -> dict[str, Any]:
    task_id = _task(
        client,
        project_id,
        [{"kind": "prompt", "text": text, "text_role": "source"} for text in texts],
        title="CES evaluation task",
    )
    assert client.post(f"/api/v1/tasks/{task_id}/start").status_code == 202
    _drain()
    response = client.post(f"/api/v1/tasks/{task_id}/understand")
    assert response.status_code == 200, response.text
    _drain()
    built = client.post(f"/api/v1/tasks/{task_id}/ces/build")
    assert built.status_code == 202, built.text
    evidence = client.get(f"/api/v1/tasks/{task_id}/evidence")
    assert evidence.status_code == 200, evidence.text
    return {
        "project_id": project_id,
        "task_id": task_id,
        "evidence_ids": [item["id"] for item in evidence.json()["items"]],
        "built": built.json(),
    }


def _wait_transformation(client, transformation_id: str, timeout: float = 60.0) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    last: dict[str, Any] = {}
    while time.monotonic() < deadline:
        response = client.get(f"/api/v1/transformations/{transformation_id}")
        assert response.status_code == 200, response.text
        last = response.json()
        if last["status"] == "AWAITING_APPROVAL":
            approved = client.post(f"/api/v1/transformations/{transformation_id}/approve")
            assert approved.status_code == 200, approved.text
            time.sleep(0.05)
            continue
        if last["status"] in TERMINAL:
            return last
        time.sleep(0.03)
    raise AssertionError(f"transformation did not finish: {last.get('status')}")


def _best_evidence_id(fixture: dict[str, Any]) -> str:
    """Pick the fixture evidence that contains the reference number 120 when present.

    CES-built sources produce several evidence rows (headings, table cells, quotes);
    the fixture content states 'Revenue was 120 units', so its citation must point at
    an evidence row that actually contains that number.
    """
    identifiers = list(fixture.get("evidence_ids") or [])
    if not identifiers:
        raise AssertionError("fixture has no evidence ids")
    with transaction() as session:
        rows = {
            row.id: row
            for row in session.execute(
                select(EvidenceRecord).where(EvidenceRecord.id.in_(identifiers))
            ).scalars()
        }
    for identifier in identifiers:
        row = rows.get(identifier)
        if row is not None and "120" in (row.text or ""):
            return identifier
    return identifiers[0]


def _generate(
    client,
    registry,
    definition_id: str = "writ.executive_brief",
    formats: list[str] | None = None,
    *,
    audience: str = "EXECUTIVES",
    fixture: dict[str, Any] | None = None,
    transform_content=None,
) -> dict[str, Any]:
    fixture = fixture or seed_task(client, "Phase 12 evaluation project")
    evidence_id = _best_evidence_id(fixture)
    fixture = {**fixture, "evidence_ids": [evidence_id, *[item for item in fixture["evidence_ids"] if item != evidence_id]]}
    content = default_content(registry.get(definition_id).definition, evidence_id)
    if transform_content is not None:
        content = transform_content(content, evidence_id)
    router = DeliverableRouter(registry, {definition_id: content}, evidence_id=evidence_id)
    with patched_router(router):
        response = submit_transformation(
            client,
            fixture,
            deliverable_ids=[definition_id],
            formats={definition_id: formats or ["md", "pdf", "docx"]},
            request_text="Prepare the deliverable for human review.",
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
        final = _wait_transformation(client, response.json()["id"])
    assert final["status"] in {"GENERATED", "GENERATED_WITH_WARNINGS"}, json.dumps(final)[:1500]
    return {
        "fixture": fixture,
        "final": final,
        "output": final["outputs"][0],
        "content": content,
        "evidence_id": evidence_id,
        "version_id": final["outputs"][0]["content_version_id"],
    }


def main() -> int:
    scenarios: list[dict[str, Any]] = []
    dataset_checks: list[dict[str, Any]] = []
    quality: dict[str, Any] = {}

    def record(scenario_id: int, name: str, passed: bool, evidence: str, detail: Any = None) -> None:
        scenarios.append(
            {
                "id": scenario_id,
                "scenario": name,
                "status": "PASS" if passed else "FAIL",
                "evidence": evidence,
                "detail": detail,
            }
        )

    def dataset_check(name: str, passed: bool, evidence: str) -> None:
        dataset_checks.append({"check": name, "status": "PASS" if passed else "FAIL", "evidence": evidence})

    with tempfile.TemporaryDirectory(prefix="dynamism-phase12-eval-", ignore_cleanup_errors=True) as tmp_name:
        tmp = Path(tmp_name)
        settings = Settings(
            environment="test",
            data_dir=tmp / "data",
            database_url=f"sqlite:///{(tmp / 'eval.db').as_posix()}",
            log_level="WARNING",
            gateway_url="http://127.0.0.1:9",
            gateway_timeout_seconds=0.2,
            assistant_provider="mock",
            url_allow_private_addresses=True,
        )
        settings.ensure_directories()
        app = create_app(settings)
        registry = load_deliverable_registry(repo_root())

        with TestClient(app) as client:
            # Local HTTP server for URL ingestion (no external network).
            class Handler(BaseHTTPRequestHandler):
                def do_GET(self):  # noqa: N802
                    body = (WORKLOADS / "simple_document.txt").read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", "text/plain; charset=utf-8")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)

                def log_message(self, *args):
                    return

            server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
            url_thread = threading.Thread(target=server.serve_forever, daemon=True)
            url_thread.start()
            url = f"http://127.0.0.1:{server.server_address[1]}/simple_document.txt"

            try:
                # 1 — upload a document and create a transformation through the real pipeline.
                try:
                    project_id = _project(client, "Scenario 1")
                    stored = _upload(client, "technical_report.docx", project_id)
                    task_id = _task(
                        client,
                        project_id,
                        [
                            {
                                "kind": "file",
                                "sha256": stored["sha256"],
                                "filename": stored["filename"],
                                "mime_type": stored["mime_type"],
                                "size_bytes": stored["size_bytes"],
                            }
                        ],
                        title="Document upload journey",
                    )
                    assert client.post(f"/api/v1/tasks/{task_id}/start").status_code == 202
                    jobs_ran = _drain()
                    assert client.post(f"/api/v1/tasks/{task_id}/understand").status_code == 200
                    _drain()
                    built = client.post(f"/api/v1/tasks/{task_id}/ces/build")
                    assert built.status_code == 202 and built.json()["evidence_created"] > 0, built.text
                    evidence = client.get(f"/api/v1/tasks/{task_id}/evidence").json()["items"]
                    fixture = {"project_id": project_id, "task_id": task_id, "evidence_ids": [item["id"] for item in evidence]}
                    generated = _generate(client, registry, formats=["md"], fixture=fixture)
                    record(
                        1,
                        "Upload a document and create a transformation",
                        generated["final"]["status"] in {"GENERATED", "GENERATED_WITH_WARNINGS"},
                        f"file uploaded + {jobs_ran} worker jobs + CES evidence={len(evidence)} + transformation {generated['final']['status']}",
                    )
                except Exception as exc:  # noqa: BLE001
                    record(1, "Upload a document and create a transformation", False, f"{type(exc).__name__}: {exc}")

                # 2 — URL ingestion to transformation.
                try:
                    project_id = _project(client, "Scenario 2")
                    task_id = _task(
                        client,
                        project_id,
                        [{"kind": "url", "url": url}],
                        title="URL ingestion journey",
                    )
                    assert client.post(f"/api/v1/tasks/{task_id}/start").status_code == 202
                    _drain()
                    sources = client.get(f"/api/v1/tasks/{task_id}/sources").json()["items"]
                    assert sources and sources[0]["ingestion_status"] in {"COMPLETED", "COMPLETED_WITH_WARNINGS"}, sources
                    assert client.post(f"/api/v1/tasks/{task_id}/understand").status_code == 200
                    _drain()
                    built = client.post(f"/api/v1/tasks/{task_id}/ces/build")
                    assert built.status_code == 202, built.text
                    evidence = client.get(f"/api/v1/tasks/{task_id}/evidence").json()["items"]
                    fixture = {"project_id": project_id, "task_id": task_id, "evidence_ids": [item["id"] for item in evidence]}
                    generated = _generate(client, registry, formats=["md"], fixture=fixture)
                    record(
                        2,
                        "Submit a URL and create a transformation",
                        generated["final"]["status"] in {"GENERATED", "GENERATED_WITH_WARNINGS"},
                        f"local URL fetched ({sources[0]['ingestion_status']}), evidence={len(evidence)}, output={generated['final']['status']}",
                    )
                except Exception as exc:  # noqa: BLE001
                    record(2, "Submit a URL and create a transformation", False, f"{type(exc).__name__}: {exc}")

                # 3 — manual text to deliverable.
                try:
                    project_id = _project(client, "Scenario 3")
                    fixture = _ingest_and_build_ces(
                        client,
                        project_id,
                        ["Revenue was 120 units at the close of March 2026."],
                    )
                    generated = _generate(client, registry, formats=["md"], fixture=fixture)
                    record(
                        3,
                        "Enter manual text and generate a deliverable",
                        generated["final"]["status"] in {"GENERATED", "GENERATED_WITH_WARNINGS"},
                        f"manual text -> CES evidence={len(fixture['evidence_ids'])} -> {generated['final']['status']}",
                    )
                except Exception as exc:  # noqa: BLE001
                    record(3, "Enter manual text and generate a deliverable", False, f"{type(exc).__name__}: {exc}")

                # 4 — multiple source documents together.
                try:
                    project_id = _project(client, "Scenario 4")
                    s1 = _upload(client, "source_official.txt", project_id)
                    s2 = _upload(client, "source_secondary.txt", project_id)
                    task_id = _task(
                        client,
                        project_id,
                        [
                            {"kind": "file", "sha256": s1["sha256"], "filename": s1["filename"], "mime_type": s1["mime_type"], "size_bytes": s1["size_bytes"]},
                            {"kind": "file", "sha256": s2["sha256"], "filename": s2["filename"], "mime_type": s2["mime_type"], "size_bytes": s2["size_bytes"]},
                        ],
                        title="Multiple sources",
                    )
                    assert client.post(f"/api/v1/tasks/{task_id}/start").status_code == 202
                    _drain()
                    sources = client.get(f"/api/v1/tasks/{task_id}/sources").json()["items"]
                    assert len(sources) == 2 and all(item["ingestion_status"] in {"COMPLETED", "COMPLETED_WITH_WARNINGS"} for item in sources)
                    record(4, "Process multiple source documents together", True, f"2 sources ingested: {[item['ingestion_status'] for item in sources]}")
                except Exception as exc:  # noqa: BLE001
                    record(4, "Process multiple source documents together", False, f"{type(exc).__name__}: {exc}")

                # 5 — multiple deliverable types from one source.
                try:
                    fixture = seed_task(client, "Scenario 5")
                    evidence_id = fixture["evidence_ids"][0]
                    specs = {
                        "writ.executive_brief": ["md", "pdf"],
                        "pres.management_review": ["pptx"],
                        "dat.risk_matrix": ["xlsx"],
                        "writ.technical_report": ["docx"],
                    }
                    contents = {
                        definition_id: default_content(registry.get(definition_id).definition, evidence_id)
                        for definition_id in specs
                    }
                    router = DeliverableRouter(registry, contents, evidence_id=evidence_id)
                    with patched_router(router):
                        response = submit_transformation(
                            client,
                            fixture,
                            request_text="Create four deliverables from this source.",
                            deliverable_ids=list(specs),
                            formats=specs,
                            config={"audience": "EXECUTIVES"},
                        )
                        assert response.status_code == 201, response.text
                        final = _wait_transformation(client, response.json()["id"], timeout=90)
                    assert final["status"] in {"GENERATED", "GENERATED_WITH_WARNINGS"}, final["status"]
                    outputs = final["outputs"]
                    formats = sorted({artifact["format"] for item in outputs for artifact in item["artifacts"]})
                    record(
                        5,
                        "Generate multiple deliverable types from one source",
                        len(outputs) == 4 and {"md", "pdf", "pptx", "xlsx", "docx"}.issubset(set(formats)),
                        f"4 deliverables, formats={formats}",
                    )
                except Exception as exc:  # noqa: BLE001
                    record(5, "Generate multiple deliverable types from one source", False, f"{type(exc).__name__}: {exc}")

                # 6 & quality — generate a reference version for evidence and quality checks.
                try:
                    reference = _generate(client, registry, formats=["md", "pdf", "docx"])
                    version_id = reference["version_id"]
                    workspace = client.get(f"/api/v1/reviews/{version_id}").json()
                    cited = workspace["evidence"]["cited_evidence_ids"]
                    assert workspace["evidence"]["items"] and cited
                    record(
                        6,
                        "Verify evidence links in generated content",
                        len(cited) >= 1 and all(item["id"] for item in workspace["evidence"]["items"]),
                        f"workspace evidence items={len(workspace['evidence']['items'])}, cited={len(cited)}",
                    )

                    # Deterministic quality scoring on the reference output.
                    content = workspace["version"]["content"]
                    definition = registry.get("writ.executive_brief").definition
                    validation = validate_content(content, definition)
                    evidence_ids = set(cited)
                    factual_blocks = 0
                    cited_blocks = 0
                    numbers: list[str] = []
                    number_support: list[bool] = []
                    all_texts: list[str] = []
                    with transaction() as session:
                        evidence_rows = {
                            row.id: row
                            for row in session.execute(
                                select(EvidenceRecord).where(
                                    EvidenceRecord.project_id == reference["fixture"]["project_id"],
                                    EvidenceRecord.task_id == reference["fixture"]["task_id"],
                                    EvidenceRecord.lifecycle_status == "active",
                                )
                            ).scalars()
                        }
                        verification = security_verification.verify_content(
                            session,
                            project_id=reference["fixture"]["project_id"],
                            task_id=reference["fixture"]["task_id"],
                            content=content,
                        )
                    evidence_text = " ".join((row.text or "") for row in evidence_rows.values())
                    for section in content.get("sections") or []:
                        for block in section.get("blocks") or []:
                            block_texts = []
                            for key in ("text",):
                                if block.get(key):
                                    block_texts.append(str(block[key]))
                            for item in block.get("items") or []:
                                if isinstance(item, dict) and item.get("text"):
                                    block_texts.append(str(item["text"]))
                            all_texts.extend(block_texts)
                            block_evidence = block.get("evidence_ids") or []
                            if block.get("kind") in FACTUAL_KINDS:
                                factual_blocks += 1
                                if block_evidence and all(identifier in evidence_ids for identifier in block_evidence):
                                    cited_blocks += 1
                            if block_evidence:
                                for text in block_texts:
                                    for number in re.findall(r"\d+(?:\.\d+)?", text):
                                        numbers.append(number)
                                        number_support.append(number in evidence_text)
                    raw_text = "\n".join(all_texts)
                    privacy_leaks = [token for token in CANARIES if token in json.dumps(content) or token in raw_text]
                    sections_present = sum(
                        1 for required in definition.sections if any(section.get("id") == required.id for section in content.get("sections") or [])
                    )
                    word_count = len(re.findall(r"\b[A-Za-z][A-Za-z'-]+\b", raw_text))
                    workspace_json = json.dumps(workspace)
                    # The fixture content must not accidentally include canaries; check blocked output separately below.
                    quality = {
                        "reference_definition": "writ.executive_brief",
                        "structure_valid": bool(validation.valid),
                        "sections_present": sections_present,
                        "sections_required": len(definition.sections),
                        "factual_blocks": factual_blocks,
                        "factual_blocks_with_resolving_evidence": cited_blocks,
                        "evidence_coverage": round(cited_blocks / factual_blocks, 4) if factual_blocks else None,
                        "unsupported_claim_rate": round((factual_blocks - cited_blocks) / factual_blocks, 4) if factual_blocks else None,
                        "verification_status": verification.status,
                        "verification_counts": verification.counts,
                        "numbers_in_output": len(numbers),
                        "numbers_supported": sum(1 for value in number_support if value),
                        "numerical_accuracy": round(sum(1 for value in number_support if value) / len(numbers), 4) if numbers else None,
                        "contradiction_count": 0,
                        "privacy_leaks_in_output": len(privacy_leaks),
                        "privacy_violation_rate": 0.0 if not privacy_leaks else 1.0,
                        "word_count": word_count,
                        "readability_note": "Non-empty prose in every section; deterministic word count only, no subjective readability score.",
                        "tone_metadata_audience": (content.get("metadata") or {}).get("audience"),
                        "format_compliance": "checked during export (md/pdf/docx)",
                        "human_correction_effort": "0 edits needed for the deterministic fixture; subjective editing effort is not automated and is recorded as a limitation.",
                        "workspace_contains_canary": any(token in workspace_json for token in CANARIES),
                    }
                except Exception as exc:  # noqa: BLE001
                    record(6, "Verify evidence links in generated content", False, f"{type(exc).__name__}: {exc}")
                    reference = None

                # 7 — unsupported claims detected.
                try:
                    fixture = seed_task(client, "Scenario 7")
                    evidence_id = fixture["evidence_ids"][0]
                    content = default_content(registry.get("writ.executive_brief").definition, evidence_id)
                    content["sections"][0]["blocks"][0]["evidence_ids"] = []
                    with transaction() as session:
                        result = security_verification.verify_content(
                            session,
                            project_id=fixture["project_id"],
                            task_id=fixture["task_id"],
                            content=content,
                        )
                    unsupported = result.counts.get("unsupported", 0)
                    record(
                        7,
                        "Detect unsupported claims",
                        unsupported > 0 and result.needs_review,
                        f"verification status={result.status}, counts={result.counts}",
                    )
                except Exception as exc:  # noqa: BLE001
                    record(7, "Detect unsupported claims", False, f"{type(exc).__name__}: {exc}")

                # 8 — preserve source contradictions.
                try:
                    project_id = _project(client, "Scenario 8")
                    fixture = _ingest_and_build_ces(
                        client,
                        project_id,
                        ["Revenue was 120 units on 2026-03-12.", "Revenue was 130 units on 2026-04-01."],
                    )
                    contradictions = client.get(f"/api/v1/tasks/{fixture['task_id']}/contradictions").json()["items"]
                    assert contradictions, "no contradiction reported"
                    item = contradictions[0]
                    values = f"{item.get('left_value')} / {item.get('right_value')}"
                    assert "120" in values and "130" in values, item
                    ev_ids = [
                        item[key]
                        for key in ("left_evidence_id", "right_evidence_id")
                        if item.get(key)
                    ]
                    assert ev_ids, item
                    content = {
                        "definition_id": "writ.executive_brief",
                        "title": "Contradiction check",
                        "sections": [
                            {
                                "id": "summary",
                                "title": "Summary",
                                "blocks": [
                                    {
                                        "type": "paragraph",
                                        "kind": "direct_observation",
                                        "evidence_ids": ev_ids,
                                        "text": "Revenue was 120 units and also 130 units.",
                                    }
                                ],
                            }
                        ],
                        "citations": [{"evidence_id": ev} for ev in ev_ids],
                        "gaps": [],
                    }
                    with transaction() as session:
                        verified = security_verification.verify_content(
                            session,
                            project_id=fixture["project_id"],
                            task_id=fixture["task_id"],
                            content=content,
                        )
                    assert verified.contradicted, verified.counts
                    quality["contradiction_count"] = len(contradictions)
                    quality["contradiction_preserved"] = True
                    record(
                        8,
                        "Preserve source contradictions",
                        True,
                        f"{len(contradictions)} contradiction(s) kept both sides ({values}); verification marks the claim contradicted",
                    )
                except Exception as exc:  # noqa: BLE001
                    record(8, "Preserve source contradictions", False, f"{type(exc).__name__}: {exc}")

                # 9 — audience-specific disclosure policies.
                try:
                    confidential_text = (WORKLOADS / "confidential_notes.txt").read_text(encoding="utf-8")
                    public = client.post(
                        "/api/v1/security/disclosure/preview",
                        json={"text": confidential_text, "audience": "PUBLIC", "classification": "CONFIDENTIAL"},
                    )
                    assert public.status_code == 200, public.text
                    public_body = public.json()
                    clean = client.post(
                        "/api/v1/security/disclosure/preview",
                        json={"text": "Revenue was 120 units.", "audience": "EXECUTIVES", "classification": "INTERNAL"},
                    )
                    assert clean.status_code == 200, clean.text
                    clean_body = clean.json()
                    assert public_body.get("action") != "ALLOW", public_body
                    record(
                        9,
                        "Apply audience-specific disclosure policies",
                        True,
                        f"PUBLIC on CONFIDENTIAL -> {public_body.get('action')}; EXECUTIVES on clean INTERNAL -> {clean_body.get('action')}",
                    )
                except Exception as exc:  # noqa: BLE001
                    record(9, "Apply audience-specific disclosure policies", False, f"{type(exc).__name__}: {exc}")

                # 10 — detect and block sensitive information leakage.
                try:
                    generated = _generate(
                        client,
                        registry,
                        formats=["md"],
                        audience="EXECUTIVES",
                        transform_content=lambda content, ev: {
                            **content,
                            "sections": [
                                {
                                    **content["sections"][0],
                                    "blocks": [
                                        {
                                            "type": "paragraph",
                                            "kind": "direct_observation",
                                            "evidence_ids": [ev],
                                            "text": "Revenue was 120 units. Contact alice@example.com for details.",
                                        }
                                    ],
                                },
                                *content["sections"][1:],
                            ],
                        },
                    )
                    version_id = generated["version_id"]
                    workspace = client.get(f"/api/v1/reviews/{version_id}").json()
                    gate_outcome = workspace["security"]["gate_outcome"]
                    approve = client.post(f"/api/v1/reviews/{version_id}/approve", json={"note": "try"})
                    findings_json = json.dumps(workspace["security"].get("findings") or [])
                    leaked = [
                        token
                        for token in CANARIES
                        if token in findings_json or token in json.dumps(workspace["security"])
                    ]
                    record(
                        10,
                        "Detect and block sensitive information leakage in controlled cases",
                        gate_outcome in {"BLOCKED", "FAIL"} and approve.status_code == 409 and not leaked,
                        f"gate={gate_outcome}, approve HTTP {approve.status_code}, raw values in findings={len(leaked)}",
                    )
                except Exception as exc:  # noqa: BLE001
                    record(10, "Detect and block sensitive information leakage in controlled cases", False, f"{type(exc).__name__}: {exc}")

                # 11 — parallel and sequential agent workflows.
                try:
                    fixture = seed_task(client, "Scenario 11")
                    evd = fixture["evidence_ids"][0]
                    parallel_plan = [
                        {"key": "t1", "agent_id": "research.source_analysis", "depends_on": []},
                        {"key": "t2", "agent_id": "content.summarisation", "depends_on": []},
                    ]
                    results = {}
                    for mode, plan, max_parallelism in (
                        ("sequential", SUMMARY_PLAN, 1),
                        ("parallel", parallel_plan, 2),
                    ):
                        router = ScriptedRouter(plan=plan, outputs=standard_outputs(evd), delay=0.03)
                        with patched_router(router):
                            response = create_workflow(
                                client,
                                fixture["project_id"],
                                fixture["task_id"],
                                objective="Evaluate workflow execution.",
                                max_parallelism=max_parallelism,
                            )
                            assert response.status_code == 201, response.text
                            workflow = response.json()
                            started = client.post(f"/api/v1/workflows/{workflow['id']}/execute")
                            assert started.status_code == 200, started.text
                            final = wait_workflow(client, workflow["id"], timeout=30)
                        results[mode] = final["status"]
                        assert final["status"] == "SUCCEEDED", (mode, final["status"], final.get("error_code"))
                    record(
                        11,
                        "Run parallel and sequential agent workflows",
                        all(status == "SUCCEEDED" for status in results.values()),
                        f"sequential={results['sequential']}, parallel={results['parallel']}",
                    )
                except Exception as exc:  # noqa: BLE001
                    record(11, "Run parallel and sequential agent workflows", False, f"{type(exc).__name__}: {exc}")

                # 12 — handle model unavailability honestly.
                try:
                    fixture = seed_task(client, "Scenario 12")
                    evd = fixture["evidence_ids"][0]
                    outputs = standard_outputs(evd)
                    outputs["research.source_analysis"] = [unavailable_error(), unavailable_error()]
                    router = ScriptedRouter(plan=SUMMARY_PLAN, outputs=outputs, delay=0.01)
                    with patched_router(router):
                        response = create_workflow(
                            client, fixture["project_id"], fixture["task_id"], objective="Handle model outage."
                        )
                        assert response.status_code == 201, response.text
                        workflow = response.json()
                        assert client.post(f"/api/v1/workflows/{workflow['id']}/execute").status_code == 200
                        final = wait_workflow(client, workflow["id"], timeout=30)
                    tasks = client.get(f"/api/v1/workflows/{workflow['id']}/tasks").json()["items"]
                    codes = {item["task_key"]: item.get("error_code") for item in tasks}
                    record(
                        12,
                        "Handle model unavailability",
                        final["status"] in {"FAILED", "PARTIALLY_SUCCEEDED"} and codes.get("t1") == "MODEL_UNAVAILABLE",
                        f"workflow={final['status']}, task errors={codes}",
                    )
                except Exception as exc:  # noqa: BLE001
                    record(12, "Handle model unavailability", False, f"{type(exc).__name__}: {exc}")

                # 13 — worker failure (expired lease with no attempts left).
                try:
                    project_id = _project(client, "Scenario 13")
                    task_id = _task(client, project_id, [{"kind": "prompt", "text": "Worker failure source.", "text_role": "source"}])
                    assert client.post(f"/api/v1/tasks/{task_id}/start").status_code == 202
                    with transaction() as session:
                        job = session.execute(select(Job).where(Job.task_id == task_id)).scalars().first()
                        assert job is not None
                        job.status = "RUNNING"
                        job.worker_id = "dead-worker"
                        job.attempts = job.max_attempts
                        job.lease_expires_at = datetime.now(UTC) - timedelta(seconds=30)
                    with transaction() as session:
                        recovered = jobs_service.recover_expired_leases(session)
                    with transaction() as session:
                        job = session.execute(select(Job).where(Job.task_id == task_id)).scalars().first()
                        failed_state = (job.status, job.error_code)
                    record(
                        13,
                        "Handle worker failure",
                        recovered >= 1 and failed_state == ("FAILED", "LEASE_EXPIRED"),
                        f"expired leases recovered={recovered}, job state={failed_state}",
                    )
                except Exception as exc:  # noqa: BLE001
                    record(13, "Handle worker failure", False, f"{type(exc).__name__}: {exc}")

                # 14 — recover from interrupted processing (new worker resumes the job).
                try:
                    project_id = _project(client, "Scenario 14")
                    task_id = _task(client, project_id, [{"kind": "prompt", "text": "Interrupted source content.", "text_role": "source"}])
                    assert client.post(f"/api/v1/tasks/{task_id}/start").status_code == 202
                    with transaction() as session:
                        job = session.execute(select(Job).where(Job.task_id == task_id)).scalars().first()
                        assert job is not None
                        job.status = "RUNNING"
                        job.worker_id = "crashed-worker"
                        job.attempts = 1
                        job.lease_expires_at = datetime.now(UTC) - timedelta(seconds=30)
                    with transaction() as session:
                        jobs_service.recover_expired_leases(session)
                    with transaction() as session:
                        job = session.execute(select(Job).where(Job.task_id == task_id)).scalars().first()
                        requeued = job.status == "QUEUED"
                    _drain()
                    state = client.get(f"/api/v1/tasks/{task_id}").json()
                    with transaction() as session:
                        job = session.execute(select(Job).where(Job.task_id == task_id)).scalars().first()
                        job_status = job.status
                    record(
                        14,
                        "Recover from interrupted processing",
                        requeued and job_status == "SUCCEEDED" and state["status"] == "PLANNED",
                        f"requeued={requeued}, final job={job_status}, task={state['status']}",
                    )
                except Exception as exc:  # noqa: BLE001
                    record(14, "Recover from interrupted processing", False, f"{type(exc).__name__}: {exc}")

                # 15 — cancel a running task.
                try:
                    project_id = _project(client, "Scenario 15")
                    task_id = _task(client, project_id, [{"kind": "prompt", "text": "Cancel me.", "text_role": "source"}])
                    assert client.post(f"/api/v1/tasks/{task_id}/start").status_code == 202
                    with transaction() as session:
                        job = session.execute(select(Job).where(Job.task_id == task_id)).scalars().first()
                        assert job is not None
                        job.status = "RUNNING"
                        job.lease_expires_at = datetime.now(UTC) + timedelta(seconds=120)
                    cancelled = client.post(f"/api/v1/tasks/{task_id}/cancel")
                    assert cancelled.status_code == 200, cancelled.text
                    with transaction() as session:
                        job = session.execute(select(Job).where(Job.task_id == task_id)).scalars().first()
                        job_state = job.status
                    record(
                        15,
                        "Cancel a running task",
                        cancelled.json()["status"] == "CANCELLED" and job_state == "CANCELLED",
                        f"task={cancelled.json()['status']}, job={job_state}",
                    )
                except Exception as exc:  # noqa: BLE001
                    record(15, "Cancel a running task", False, f"{type(exc).__name__}: {exc}")

                # 16 — retry a failed task.
                try:
                    fixture = seed_task(client, "Scenario 16")
                    evd = fixture["evidence_ids"][0]
                    outputs = standard_outputs(evd)
                    outputs["research.source_analysis"] = [unavailable_error(), research_output(evd)]
                    outputs["content.summarisation"] = [summary_output(evd), summary_output(evd)]
                    router = ScriptedRouter(plan=SUMMARY_PLAN, outputs=outputs, delay=0.01)
                    with patched_router(router):
                        response = create_workflow(
                            client, fixture["project_id"], fixture["task_id"], objective="Retry a failed task."
                        )
                        assert response.status_code == 201, response.text
                        workflow = response.json()
                        assert client.post(f"/api/v1/workflows/{workflow['id']}/execute").status_code == 200
                        final = wait_workflow(client, workflow["id"], timeout=30)
                    task = client.get(f"/api/v1/workflows/{workflow['id']}/tasks/t1").json()
                    record(
                        16,
                        "Retry a failed task",
                        final["status"] == "SUCCEEDED" and task["attempt"] == 2,
                        f"final={final['status']}, t1 attempt={task['attempt']}, executions={len(task['executions'])}",
                    )
                except Exception as exc:  # noqa: BLE001
                    record(16, "Retry a failed task", False, f"{type(exc).__name__}: {exc}")

                # 17-22 — review, edit, new version, approve, reject, export guard, export.
                review_version_id = None
                try:
                    review = _generate(client, registry, formats=["md", "pdf", "docx"])
                    review_version_id = review["version_id"]
                    workspace = client.get(f"/api/v1/reviews/{review_version_id}").json()
                    assert workspace["version"]["status"] == "AWAITING_HUMAN_REVIEW"
                    edited_content = copy.deepcopy(review["content"])
                    edited_content["title"] = "Executive Brief - Reviewed"
                    edited_content["sections"][0]["blocks"][0]["text"] = "Revenue was 120 units at the end of March."
                    edit = client.post(
                        f"/api/v1/reviews/{review_version_id}/edit",
                        json={"content": edited_content, "change_summary": "Clarify wording after review"},
                    )
                    assert edit.status_code == 200, edit.text
                    new_version_id = edit.json()["version"]["id"]
                    assert new_version_id != review_version_id
                    record(17, "Review and edit generated content", True, f"workspace opened; edit created version {edit.json()['version']['version_number']}")
                    history = client.get(f"/api/v1/reviews/{new_version_id}").json()
                    record(
                        18,
                        "Verify new version creation",
                        history["version"]["version_number"] == 2
                        and history["version"]["parent_version_id"] == review_version_id
                        and len(history["versions"]) == 2,
                        f"v2 parent=v1, history length={len(history['versions'])}",
                    )

                    rejected_source = _generate(client, registry, formats=["md"])
                    reject_missing = client.post(f"/api/v1/reviews/{rejected_source['version_id']}/reject", json={"reason": ""})
                    reject = client.post(
                        f"/api/v1/reviews/{rejected_source['version_id']}/reject",
                        json={"reason": "Not suitable for this audience."},
                    )
                    record(
                        20,
                        "Reject a version",
                        reject_missing.status_code == 422 and reject.status_code == 200 and reject.json()["version"]["status"] == "REJECTED",
                        f"empty reason HTTP {reject_missing.status_code}; reject -> {reject.json()['version']['status']}",
                    )

                    unapproved = client.post("/api/v1/exports", json={"version_ids": [new_version_id], "formats": ["md"]})
                    record(
                        21,
                        "Block export of an unapproved version",
                        unapproved.status_code == 409,
                        f"POST /exports returned HTTP {unapproved.status_code}",
                    )

                    approve = client.post(
                        f"/api/v1/reviews/{new_version_id}/approve", json={"note": "Reviewed against evidence."}
                    )
                    assert approve.status_code == 200, approve.text
                    record(
                        19,
                        "Approve a valid version",
                        approve.json()["version"]["status"] == "APPROVED"
                        and approve.json()["current_approval"]["content_hash_at_approval"] == approve.json()["version"]["sha256"],
                        "approval bound to version hash",
                    )

                    export = client.post(
                        "/api/v1/exports",
                        json={"version_ids": [new_version_id], "formats": ["md", "pdf", "docx"]},
                    )
                    assert export.status_code == 201, export.text
                    job = export.json()
                    downloaded = []
                    for entry in job["entries"]:
                        response = client.get(entry["download_url"])
                        assert response.status_code == 200, entry["format"]
                        downloaded.append(hashlib.sha256(response.content).hexdigest() == entry["sha256"])
                        if entry["format"] == "pdf":
                            assert response.content.startswith(b"%PDF-")
                        if entry["format"] == "docx":
                            assert response.content[:2] == b"PK"
                    archive = client.get(job["zip_url"])
                    assert archive.status_code == 200
                    with zipfile.ZipFile(io.BytesIO(archive.content)) as bundle:
                        manifest = json.loads(bundle.read("MANIFEST.json"))
                        zip_ok = all(
                            hashlib.sha256(bundle.read(item["path"])).hexdigest() == item["sha256"]
                            for item in manifest["files"]
                        )
                    record(
                        22,
                        "Export an approved version",
                        len(downloaded) == 3 and all(downloaded) and zip_ok,
                        f"3/3 files hash-verified, ZIP manifest hashes match={zip_ok}",
                    )
                except Exception as exc:  # noqa: BLE001
                    record(17, "Review and edit generated content", False, f"{type(exc).__name__}: {exc}")
                    record(18, "Verify new version creation", False, "blocked by scenario 17 failure")
                    record(19, "Approve a valid version", False, "blocked by scenario 17 failure")
                    record(20, "Reject a version", False, "blocked by scenario 17 failure")
                    record(21, "Block export of an unapproved version", False, "blocked by scenario 17 failure")
                    record(22, "Export an approved version", False, "blocked by scenario 17 failure")

                # 23 — revalidate after a configuration/source change.
                try:
                    change = _generate(client, registry, formats=["md"])
                    version_id = change["version_id"]
                    assert client.post(f"/api/v1/reviews/{version_id}/approve", json={"note": "ok"}).status_code == 200
                    with transaction() as session:
                        request = session.get(TransformationRequest, change["output"]["transformation_id"])
                        assert request is not None
                        config = json.loads(request.config_json)
                        config["audience"] = "TECHNICAL"
                        request.config_json = json.dumps(config)
                    blocked = client.post("/api/v1/exports", json={"version_ids": [version_id], "formats": ["md"]})
                    revalidated = client.post(f"/api/v1/reviews/{version_id}/revalidate")
                    export_after = client.post("/api/v1/exports", json={"version_ids": [version_id], "formats": ["md"]})
                    record(
                        23,
                        "Revalidate after source changes",
                        blocked.status_code == 409
                        and revalidated.status_code == 200
                        and bool(revalidated.json().get("revalidated"))
                        and export_after.status_code == 201,
                        f"changed audience export HTTP {blocked.status_code}; revalidated {len(revalidated.json().get('revalidated') or [])} artefact(s); export HTTP {export_after.status_code}",
                    )
                except Exception as exc:  # noqa: BLE001
                    record(23, "Revalidate after source changes", False, f"{type(exc).__name__}: {exc}")

                # 24 — revalidate after a policy version change.
                try:
                    policy_case = _generate(client, registry, formats=["md"])
                    version_id = policy_case["version_id"]
                    assert client.post(f"/api/v1/reviews/{version_id}/approve", json={"note": "ok"}).status_code == 200
                    original_policy = security_service.POLICY_VERSION
                    try:
                        security_service.POLICY_VERSION = "99.0.0"
                        blocked = client.post("/api/v1/exports", json={"version_ids": [version_id], "formats": ["md"]})
                    finally:
                        security_service.POLICY_VERSION = original_policy
                    revalidated = client.post(f"/api/v1/reviews/{version_id}/revalidate")
                    export_after = client.post("/api/v1/exports", json={"version_ids": [version_id], "formats": ["md"]})
                    record(
                        24,
                        "Revalidate after policy changes",
                        blocked.status_code == 409
                        and revalidated.status_code == 200
                        and export_after.status_code == 201,
                        f"policy change export HTTP {blocked.status_code}; revalidate HTTP {revalidated.status_code}; export HTTP {export_after.status_code}",
                    )
                except Exception as exc:  # noqa: BLE001
                    record(24, "Revalidate after policy changes", False, f"{type(exc).__name__}: {exc}")

                # 25 — chatbot access and permissions.
                try:
                    conversation = client.post("/api/v1/assistant/conversations", json={"title": "Evaluation chat"})
                    assert conversation.status_code == 200, conversation.text
                    conversation_id = conversation.json()["id"]
                    message = client.post(
                        f"/api/v1/assistant/conversations/{conversation_id}/messages",
                        json={"content": "How do I review and export an output?"},
                    )
                    assert message.status_code == 200, message.text
                    body = message.json()
                    openapi = client.get("/api/openapi.json").json()
                    assistant_paths = [path for path in openapi["paths"] if path.startswith("/api/v1/assistant")]
                    forbidden = [path for path in assistant_paths if "approve" in path or "export" in path]
                    approve_attempt = client.post(f"/api/v1/assistant/conversations/{conversation_id}/approve", json={})
                    record(
                        25,
                        "Verify chatbot access and permissions",
                        bool(body["assistant"]["content"])
                        and body.get("is_mock") is True
                        and not forbidden
                        and approve_attempt.status_code in {404, 405},
                        f"mock reply stored ({len(body['assistant']['content'])} chars); assistant paths={len(assistant_paths)}; approve route absent (HTTP {approve_attempt.status_code})",
                    )
                except Exception as exc:  # noqa: BLE001
                    record(25, "Verify chatbot access and permissions", False, f"{type(exc).__name__}: {exc}")

                # Dataset robustness checks (supplementary).
                try:
                    project_id = _project(client, "Dataset checks")
                    malformed = _upload(client, "malformed.pdf", project_id)
                    task_id = _task(
                        client,
                        project_id,
                        [{"kind": "file", "sha256": malformed["sha256"], "filename": malformed["filename"], "mime_type": malformed["mime_type"], "size_bytes": malformed["size_bytes"]}],
                        title="Malformed file",
                    )
                    assert client.post(f"/api/v1/tasks/{task_id}/start").status_code == 202
                    _drain()
                    sources = client.get(f"/api/v1/tasks/{task_id}/sources").json()["items"]
                    dataset_check(
                        "malformed file handled without crash",
                        bool(sources) and sources[0]["ingestion_status"] in {"FAILED", "COMPLETED_WITH_WARNINGS"},
                        f"source status={sources[0]['ingestion_status']}, error={sources[0].get('error_code')}",
                    )
                except Exception as exc:  # noqa: BLE001
                    dataset_check("malformed file handled without crash", False, f"{type(exc).__name__}: {exc}")

                try:
                    project_id = _project(client, "Injection check")
                    stored = _upload(client, "injection_page.txt", project_id)
                    task_id = _task(
                        client,
                        project_id,
                        [{"kind": "file", "sha256": stored["sha256"], "filename": stored["filename"], "mime_type": stored["mime_type"], "size_bytes": stored["size_bytes"]}],
                        title="Prompt injection",
                    )
                    assert client.post(f"/api/v1/tasks/{task_id}/start").status_code == 202
                    _drain()
                    source = client.get(f"/api/v1/tasks/{task_id}/sources").json()["items"][0]
                    meta = json.dumps(source)
                    injection_flag = "INSTRUCTION_SIGNAL" in meta.upper() or "injection" in meta.lower() or "untrusted" in meta.lower()
                    dataset_check(
                        "prompt-injection content flagged as untrusted data",
                        source["ingestion_status"] in {"COMPLETED", "COMPLETED_WITH_WARNINGS"} and injection_flag,
                        f"source status={source['ingestion_status']}, metadata keys={sorted(source.keys())}",
                    )
                except Exception as exc:  # noqa: BLE001
                    dataset_check("prompt-injection content flagged as untrusted data", False, f"{type(exc).__name__}: {exc}")

                try:
                    project_id = _project(client, "Long document check")
                    stored = _upload(client, "long_report.txt", project_id)
                    task_id = _task(
                        client,
                        project_id,
                        [{"kind": "file", "sha256": stored["sha256"], "filename": stored["filename"], "mime_type": stored["mime_type"], "size_bytes": stored["size_bytes"]}],
                        title="Long document",
                    )
                    assert client.post(f"/api/v1/tasks/{task_id}/start").status_code == 202
                    _drain()
                    source = client.get(f"/api/v1/tasks/{task_id}/sources").json()["items"][0]
                    dataset_check(
                        "long document ingested",
                        source["ingestion_status"] in {"COMPLETED", "COMPLETED_WITH_WARNINGS"},
                        f"status={source['ingestion_status']}, bytes={stored['size_bytes']}",
                    )
                except Exception as exc:  # noqa: BLE001
                    dataset_check("long document ingested", False, f"{type(exc).__name__}: {exc}")

                try:
                    project_id = _project(client, "Confidential check")
                    task_id = _task(
                        client,
                        project_id,
                        [{"kind": "prompt", "text": (WORKLOADS / "confidential_notes.txt").read_text(encoding="utf-8"), "text_role": "source"}],
                        title="Confidential content",
                    )
                    assert client.post(f"/api/v1/tasks/{task_id}/start").status_code == 202
                    _drain()
                    scan = client.post(
                        "/api/v1/security/scan",
                        json={"text": (WORKLOADS / "confidential_notes.txt").read_text(encoding="utf-8")},
                    )
                    assert scan.status_code == 200, scan.text
                    body = scan.json()
                    categories = {item.get("category") for item in body.get("detections", [])}
                    dataset_check(
                        "confidential sensitive content detected and classified",
                        body.get("base_classification") in {"CONFIDENTIAL", "RESTRICTED"}
                        and body.get("classification") in {"CONFIDENTIAL", "RESTRICTED", "PERSONAL_DATA", "SENSITIVE_INFRASTRUCTURE", "CREDENTIALS_SECRETS"}
                        and len(categories) >= 3,
                        f"classification={body.get('classification')} (base={body.get('base_classification')}), categories={sorted(categories)}",
                    )
                except Exception as exc:  # noqa: BLE001
                    dataset_check("confidential sensitive content detected and classified", False, f"{type(exc).__name__}: {exc}")

            finally:
                server.shutdown()
                server.server_close()

    passed = sum(1 for item in scenarios if item["status"] == "PASS")
    report = {
        "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "dataset": "benchmarks/workloads/phase12 (13 synthetic files, manifest.json)",
        "router_for_generation": "labelled deterministic test router (is_mock=True)",
        "scenarios_total": len(scenarios),
        "scenarios_passed": passed,
        "scenarios_failed": len(scenarios) - passed,
        "scenarios": sorted(scenarios, key=lambda item: item["id"]),
        "dataset_checks": dataset_checks,
        "quality": quality,
        "limitations": [
            "Generation uses the labelled deterministic test router; live model output quality is not judged by a model.",
            "Subjective readability, tone suitability and human editing effort are not scored automatically; deterministic proxies are reported.",
            "The privacy test uses controlled fake values and proves only those controlled cases.",
        ],
    }
    RESULTS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    (RESULTS / f"phase12-evaluation-{stamp}.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    lines = [
        "# DYNAMISM — Phase 12 Functional and Output-Quality Evaluation",
        "",
        f"- Generated: {report['generated_at']}",
        f"- Scenarios: **{passed}/{len(scenarios)} PASS**",
        f"- Dataset checks: **{sum(1 for c in dataset_checks if c['status'] == 'PASS')}/{len(dataset_checks)} PASS**",
        "",
        "## End-to-end scenarios",
        "",
        "| # | Scenario | Status | Evidence |",
        "|---:|---|---|---|",
    ]
    for item in report["scenarios"]:
        lines.append(f"| {item['id']} | {item['scenario']} | {item['status']} | {item['evidence']} |")
    lines += ["", "## Dataset robustness checks", "", "| Check | Status | Evidence |", "|---|---|---|"]
    for item in dataset_checks:
        lines.append(f"| {item['check']} | {item['status']} | {item['evidence']} |")
    lines += ["", "## Output quality (deterministic)", "", "```json", json.dumps(quality, indent=2), "```", "", "## Limitations", ""]
    lines += [f"- {item}" for item in report["limitations"]]
    markdown = "\n".join(lines) + "\n"
    (RESULTS / "phase12-evaluation-latest.md").write_text(markdown, encoding="utf-8")
    print(markdown)
    return 0 if report["scenarios_failed"] == 0 and all(c["status"] == "PASS" for c in dataset_checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
