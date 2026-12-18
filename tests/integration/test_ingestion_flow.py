"""Phase 03 ingestion through the real API, database, storage and worker."""

from __future__ import annotations

import io


def _project(client, name: str = "Ingestion") -> str:
    response = client.post("/api/v1/projects", json={"name": name})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _upload(client, name: str, data: bytes, mime: str, project_id: str | None = None):
    response = client.post(
        "/api/v1/uploads",
        files={"file": (name, io.BytesIO(data), mime)},
        data={"project_id": project_id} if project_id else None,
    )
    assert response.status_code == 201, response.text
    return response.json()


def _file_input(stored: dict) -> dict:
    return {
        "kind": "file",
        "sha256": stored["sha256"],
        "filename": stored["filename"],
        "mime_type": stored["mime_type"],
        "size_bytes": stored["size_bytes"],
    }


def _task(client, project_id: str, inputs: list[dict]) -> str:
    response = client.post(
        "/api/v1/tasks",
        json={"project_id": project_id, "title": "Ingestion task", "inputs": inputs},
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _drain(limit: int = 20) -> int:
    from dynamism.worker import run_once

    count = 0
    for _ in range(limit):
        if not run_once("ingestion-test-worker"):
            break
        count += 1
    return count


def _sources(client, task_id: str) -> dict:
    response = client.get(f"/api/v1/tasks/{task_id}/sources")
    assert response.status_code == 200, response.text
    return response.json()


def test_mixed_file_url_text_ingestion(client, file_builders) -> None:
    project_id = _project(client)
    docx = _upload(client, "report.docx", file_builders.docx(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document", project_id)
    xlsx = _upload(client, "revenue.xlsx", file_builders.xlsx(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", project_id)
    task_id = _task(
        client,
        project_id,
        [
            {"kind": "prompt", "text": "Summarise the quarter.", "text_role": "instruction"},
            {"kind": "prompt", "text": "North region revenue was 120.", "text_role": "source"},
            _file_input(docx),
            _file_input(xlsx),
        ],
    )

    assert client.post(f"/api/v1/tasks/{task_id}/start").status_code == 202
    _drain()

    task = client.get(f"/api/v1/tasks/{task_id}").json()
    payload = _sources(client, task_id)
    assert task["status"] == "PLANNED", [
        (item["source_name"], item["ingestion_status"], item["error_code"], item["error_detail"])
        for item in payload["items"]
    ]
    assert payload["summary"]["sources"] == {
        "total": 4,
        "completed": 4,
        "failed": 0,
        "cancelled": 0,
        "pending": 0,
    }
    assert payload["summary"]["ready_for_phase_04"] is True

    by_name = {item["source_name"]: item for item in payload["items"]}
    docx_source = by_name["report.docx"]
    assert docx_source["detected_format"] == "docx"
    assert docx_source["extraction_status"] == "PARTIAL"  # DOCX reports known layout limits
    assert len(docx_source["content_hash"]) == 64
    assert docx_source["storage_reference"].endswith(docx_source["content_hash"])

    content = client.get(f"/api/v1/sources/{docx_source['id']}/content").json()
    assert "Methodology" in content["text"]
    assert any(segment["location_type"] == "heading" for segment in content["segments"])
    assert any(segment["location_type"] == "table" for segment in content["segments"])

    xlsx_source = by_name["revenue.xlsx"]
    xlsx_content = client.get(f"/api/v1/sources/{xlsx_source['id']}/content").json()
    assert any(segment["sheet_name"] == "Revenue" for segment in xlsx_content["segments"])
    assert any(segment["cell_reference"] for segment in xlsx_content["segments"])

    instruction = next(item for item in payload["items"] if item["text_role"] == "instruction")
    assert instruction["source_type"] == "text"
    instruction_content = client.get(f"/api/v1/sources/{instruction['id']}/content").json()
    assert instruction_content["text"] == "Summarise the quarter."


def test_partial_success_and_retry_success(client, file_builders) -> None:
    project_id = _project(client, "Partial")
    broken = _upload(
        client,
        "locked.pdf",
        file_builders.encrypted_pdf(),
        "application/pdf",
        project_id,
    )
    task_id = _task(
        client,
        project_id,
        [
            {"kind": "prompt", "text": "Keep this successful source.", "text_role": "source"},
            _file_input(broken),
        ],
    )
    client.post(f"/api/v1/tasks/{task_id}/start")
    _drain()

    task = client.get(f"/api/v1/tasks/{task_id}").json()
    assert task["status"] == "PARTIAL"
    payload = _sources(client, task_id)
    failed = next(item for item in payload["items"] if item["source_name"] == "locked.pdf")
    assert failed["ingestion_status"] == "FAILED"
    assert failed["error_code"] == "PASSWORD_PROTECTED"
    assert failed["error_detail"]
    successful = next(item for item in payload["items"] if item["source_type"] == "text")
    assert successful["ingestion_status"] == "COMPLETED"

    # Retry of the encrypted file fails again, but stays isolated.
    retry = client.post(f"/api/v1/sources/{failed['id']}/retry")
    assert retry.status_code == 200, retry.text
    _drain()
    assert client.get(f"/api/v1/tasks/{task_id}").json()["status"] == "PARTIAL"
    assert client.get(f"/api/v1/tasks?project_id={project_id}").status_code == 200


def test_retry_recovers_after_missing_blob(client, file_builders) -> None:
    from dynamism.context import get_store

    project_id = _project(client, "Retry")
    pdf_bytes = file_builders.pdf("Revenue grew twelve percent.")
    stored = _upload(client, "report.pdf", pdf_bytes, "application/pdf", project_id)
    blob = get_store().blob_path(stored["sha256"])
    original = blob.read_bytes()

    task_id = _task(client, project_id, [_file_input(stored)])
    blob.unlink()
    client.post(f"/api/v1/tasks/{task_id}/start")
    _drain()
    failed = _sources(client, task_id)["items"][0]
    assert failed["ingestion_status"] == "FAILED"
    assert failed["error_code"] == "STORAGE_UNAVAILABLE"
    assert client.get(f"/api/v1/tasks/{task_id}").json()["status"] == "FAILED"

    blob.parent.mkdir(parents=True, exist_ok=True)
    blob.write_bytes(original)
    assert client.post(f"/api/v1/sources/{failed['id']}/retry").status_code == 200
    _drain()

    retried = _sources(client, task_id)["items"][0]
    assert retried["ingestion_status"] == "COMPLETED_WITH_WARNINGS"
    assert retried["error_code"] is None
    assert client.get(f"/api/v1/tasks/{task_id}").json()["status"] == "PLANNED"


def test_duplicate_file_is_flagged_not_discarded(client, file_builders) -> None:
    project_id = _project(client, "Duplicates")
    data = file_builders.pdf("Same bytes twice.")
    first = _upload(client, "one.pdf", data, "application/pdf", project_id)
    second = _upload(client, "two.pdf", data, "application/pdf", project_id)
    assert first["sha256"] == second["sha256"]

    task_id = _task(client, project_id, [_file_input(first), _file_input(second)])
    client.post(f"/api/v1/tasks/{task_id}/start")
    _drain()
    items = _sources(client, task_id)["items"]
    assert len(items) == 2
    duplicates = [item for item in items if item["metadata"].get("duplicate_of")]
    assert len(duplicates) == 1
    assert all(item["ingestion_status"] in {"COMPLETED", "COMPLETED_WITH_WARNINGS"} for item in items)


def test_archive_children_ingest_and_entries_are_bounded(client, file_builders) -> None:
    project_id = _project(client, "Archive")
    archive = file_builders.zip(
        {"notes.txt": b"Archive note with useful detail.", "payload.exe": b"MZ not allowed"}
    )
    stored = _upload(client, "bundle.zip", archive, "application/zip", project_id)
    task_id = _task(client, project_id, [_file_input(stored)])
    client.post(f"/api/v1/tasks/{task_id}/start")
    _drain(limit=8)

    payload = _sources(client, task_id)
    parent = next(item for item in payload["items"] if item["source_name"] == "bundle.zip")
    children = [item for item in payload["items"] if item["parent_source_id"] == parent["id"]]
    assert parent["ingestion_status"] == "COMPLETED_WITH_WARNINGS"
    assert parent["detected_format"] == "zip"
    assert len(children) == 1
    assert children[0]["source_name"] == "notes.txt"
    assert children[0]["ingestion_status"] in {"COMPLETED", "COMPLETED_WITH_WARNINGS"}
    content = client.get(f"/api/v1/sources/{children[0]['id']}/content").json()
    assert "Archive note" in content["text"]
    assert client.get(f"/api/v1/tasks/{task_id}").json()["status"] == "PLANNED"


def test_archive_traversal_is_rejected(client, file_builders) -> None:
    project_id = _project(client, "Archive security")
    archive = file_builders.zip({"../escape.txt": b"must not be written"})
    stored = _upload(client, "evil.zip", archive, "application/zip", project_id)
    task_id = _task(
        client,
        project_id,
        [
            {"kind": "prompt", "text": "Valid source.", "text_role": "source"},
            _file_input(stored),
        ],
    )
    client.post(f"/api/v1/tasks/{task_id}/start")
    _drain()
    payload = _sources(client, task_id)
    rejected = next(item for item in payload["items"] if item["source_name"] == "evil.zip")
    assert rejected["ingestion_status"] == "FAILED"
    assert rejected["error_code"] == "ARCHIVE_SECURITY_REJECTION"
    assert rejected["security_status"] == "REJECTED"
    assert not [item for item in payload["items"] if item["parent_source_id"] == rejected["id"]]
    assert client.get(f"/api/v1/tasks/{task_id}").json()["status"] == "PARTIAL"


def test_delete_source_removes_blob_and_children(client, file_builders) -> None:
    from dynamism.context import get_store

    project_id = _project(client, "Deletion")
    archive = file_builders.zip({"note.txt": b"Delete me with the parent."})
    stored = _upload(client, "delete.zip", archive, "application/zip", project_id)
    task_id = _task(client, project_id, [_file_input(stored)])
    client.post(f"/api/v1/tasks/{task_id}/start")
    _drain(limit=8)
    parent = _sources(client, task_id)["items"][0]
    child_blob = get_store().blob_path(
        next(item["content_hash"] for item in _sources(client, task_id)["items"] if item["id"] != parent["id"])
    )
    assert child_blob.exists()

    deleted = client.delete(f"/api/v1/sources/{parent['id']}")
    assert deleted.status_code == 200, deleted.text
    assert deleted.json()["blobs_removed"] >= 1
    assert _sources(client, task_id)["items"] == []
    assert client.get(f"/api/v1/sources/{parent['id']}").status_code == 404
    assert not get_store().blob_path(stored["sha256"]).exists()


def test_extraction_formats_endpoint_matches_reality(client) -> None:
    payload = client.get("/api/v1/ingestion/formats").json()
    ids = {item["id"]: item for item in payload["items"]}
    for supported in ("pdf", "docx", "xlsx", "pptx", "csv", "json", "html", "png", "mp3", "mp4", "zip"):
        assert ids[supported]["support"] in {"full", "metadata"}
    for unsupported in ("doc", "xls", "ppt"):
        assert ids[unsupported]["support"] == "unsupported"
    assert payload["supported_count"] >= 15

    limits = client.get("/api/v1/uploads/limits").json()
    assert limits["max_files_per_task"] >= 1
    assert ".pdf" in limits["allowed_extensions"]
