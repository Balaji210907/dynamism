"""End-to-end journey over the HTTP API with a real local database, storage and worker.

This is a backend end-to-end test. It does not drive a browser; the frontend has its own
component tests and the manual check is documented in the implementation report.
"""

from __future__ import annotations

import io


def test_full_foundation_journey(client) -> None:
    from dynamism.worker import run_once

    # 1. Create a project.
    project = client.post("/api/v1/projects", json={"name": "Quarterly board pack"})
    assert project.status_code == 201
    project_id = project.json()["id"]

    # 2. Stage a file safely.
    upload = client.post(
        "/api/v1/uploads",
        files={"file": ("notes.md", io.BytesIO(b"# Notes\n\nRevenue grew 12%.\n"), "text/markdown")},
        data={"project_id": project_id},
    )
    assert upload.status_code == 201, upload.text
    stored = upload.json()

    # 3. Compose a mixed task.
    task = client.post(
        "/api/v1/tasks",
        json={
            "project_id": project_id,
            "title": "Board summary",
            "objective": "Summarise the quarter for the board",
            "audience": "Board of directors",
            "tone": "formal",
            "inputs": [
                {"kind": "prompt", "text": "Summarise the quarter"},
                {"kind": "prompt", "text": "Revenue grew 12% and costs fell 3%.", "text_role": "source"},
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

    # 4. Start it and run one worker turn per source.
    assert client.post(f"/api/v1/tasks/{task_id}/start").status_code == 202
    for _ in range(5):
        if not run_once("e2e-worker"):
            break

    # 5. Observe the result and the events.
    final = client.get(f"/api/v1/tasks/{task_id}").json()
    assert final["status"] == "PLANNED"
    assert final["latest_job"]["status"] == "SUCCEEDED"
    sources = client.get(f"/api/v1/tasks/{task_id}/sources").json()
    assert sources["summary"]["sources"]["completed"] == 3
    assert sources["summary"]["ready_for_phase_04"] is True

    events = client.get(f"/api/v1/tasks/{task_id}/events?after=0", timeout=30).text
    assert "task.started" in events and "task.planned" in events

    # 6. Metrics exist for the stages that ran.
    summary = client.get("/api/v1/metrics/summary").json()
    assert "job.run" in summary["stages"]
    assert summary["requests"]["request_count"] > 0

    # 7. Assistant shell works and is labelled as a mock.
    conversation = client.post("/api/v1/assistant/conversations", json={}).json()
    message = client.post(
        f"/api/v1/assistant/conversations/{conversation['id']}/messages",
        json={"content": "What can I do here?"},
    ).json()
    assert message["is_mock"] is True

    # 8. Honest model state: no model is registered.
    models = client.get("/api/v1/models").json()
    assert models["available"] is False
    assert models["registered_count"] == 0

    # 9. Health distinguishes app availability from subsystem availability.
    health = client.get("/api/v1/health").json()
    assert health["application"] == "available"
    assert health["components"]["models"]["status"] == "unavailable"
