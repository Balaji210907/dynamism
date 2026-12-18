from __future__ import annotations

import io


def setup_task(client, *, kind: str = "prompt") -> str:
    project_id = client.post("/api/v1/projects", json={"name": "Jobs"}).json()["id"]
    payload: dict[str, object] = {"kind": "prompt", "text": "Summarise this"}
    if kind == "file":
        upload = client.post(
            "/api/v1/uploads",
            files={"file": ("source.md", io.BytesIO(b"# Source\n\nSome text.\n"), "text/markdown")},
        )
        assert upload.status_code == 201, upload.text
        payload = {
            "kind": "file",
            "sha256": upload.json()["sha256"],
            "filename": upload.json()["filename"],
            "mime_type": upload.json()["mime_type"],
            "size_bytes": upload.json()["size_bytes"],
        }
    task = client.post(
        "/api/v1/tasks",
        json={"project_id": project_id, "title": "Job task", "inputs": [payload]},
    )
    assert task.status_code == 201, task.text
    return task.json()["id"]


def test_task_start_and_worker_prepares(client) -> None:
    from dynamism.worker import run_once

    task_id = setup_task(client)
    start = client.post(f"/api/v1/tasks/{task_id}/start")
    assert start.status_code == 202
    assert start.json()["status"] == "QUEUED"

    assert run_once("worker-test") is True
    task = client.get(f"/api/v1/tasks/{task_id}").json()
    assert task["status"] == "PLANNED"
    assert task["latest_job"]["status"] == "SUCCEEDED"
    assert task["latest_job"]["progress"] == 100


def test_worker_reports_missing_blob_and_fails_job(client) -> None:
    from dynamism.context import get_store
    from dynamism.worker import run_once

    task_id = setup_task(client, kind="file")
    task = client.get(f"/api/v1/tasks/{task_id}").json()
    sha256 = task["inputs"][0]["sha256"]
    # Simulate a blob that vanished after the task was created.
    get_store().blob_path(sha256).unlink()

    client.post(f"/api/v1/tasks/{task_id}/start")
    run_once("worker-test")
    task = client.get(f"/api/v1/tasks/{task_id}").json()
    assert task["status"] == "FAILED"
    assert task["latest_job"]["status"] == "FAILED"
    assert task["latest_job"]["error_code"] == "STORAGE_UNAVAILABLE"
    source = client.get(f"/api/v1/tasks/{task_id}/sources").json()["items"][0]
    assert source["ingestion_status"] == "FAILED"
    assert source["error_code"] == "STORAGE_UNAVAILABLE"


def test_cancellation(client) -> None:
    from dynamism.worker import run_once

    task_id = setup_task(client)
    client.post(f"/api/v1/tasks/{task_id}/start")
    cancel = client.post(f"/api/v1/tasks/{task_id}/cancel")
    assert cancel.json()["status"] == "CANCELLED"
    # The worker must not resurrect a cancelled task.
    run_once("worker-test")
    assert client.get(f"/api/v1/tasks/{task_id}").json()["status"] == "CANCELLED"


def test_event_stream_replays_from_after(client) -> None:
    from dynamism.worker import run_once

    task_id = setup_task(client)
    client.post(f"/api/v1/tasks/{task_id}/start")
    run_once("worker-test")

    stream = client.get(f"/api/v1/tasks/{task_id}/events?after=0", timeout=30)
    assert stream.status_code == 200
    assert stream.headers["content-type"].startswith("text/event-stream")
    body = stream.text
    for event_type in ("task.created", "task.queued", "task.started", "task.planned"):
        assert f"event: {event_type}" in body

    # Last-Event-ID replay: take the last id and ask for events after it.
    ids = [line.split(": ", 1)[1] for line in body.splitlines() if line.startswith("id: ")]
    last_id = ids[-1]
    replay = client.get(
        f"/api/v1/tasks/{task_id}/events", headers={"Last-Event-ID": last_id}, timeout=30
    )
    assert f"id: {last_id}\n" not in replay.text


def test_job_states_persist_across_requests(client) -> None:
    from dynamism.worker import run_once

    task_id = setup_task(client)
    client.post(f"/api/v1/tasks/{task_id}/start")
    run_once("worker-test")
    job = client.get(f"/api/v1/tasks/{task_id}").json()["latest_job"]
    assert job["attempts"] == 1
    assert job["finished_at"] is not None
