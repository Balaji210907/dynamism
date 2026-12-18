from __future__ import annotations


def make_project(client, name: str = "Demo") -> str:
    response = client.post("/api/v1/projects", json={"name": name, "description": "test"})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_project_crud_and_list(client) -> None:
    project_id = make_project(client)
    listing = client.get("/api/v1/projects")
    assert listing.status_code == 200
    assert listing.json()["items"][0]["id"] == project_id

    updated = client.patch(f"/api/v1/projects/{project_id}", json={"name": "Renamed"})
    assert updated.status_code == 200
    assert updated.json()["name"] == "Renamed"

    removed = client.delete(f"/api/v1/projects/{project_id}")
    assert removed.status_code == 200
    assert client.get(f"/api/v1/projects/{project_id}").status_code == 404


def test_project_name_required(client) -> None:
    response = client.post("/api/v1/projects", json={"name": "   "})
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_FAILED"


def test_project_idempotency_key(client) -> None:
    first = client.post(
        "/api/v1/projects", json={"name": "Once"}, headers={"Idempotency-Key": "key-1"}
    )
    second = client.post(
        "/api/v1/projects", json={"name": "Twice"}, headers={"Idempotency-Key": "key-1"}
    )
    assert first.json()["id"] == second.json()["id"]
    assert len(client.get("/api/v1/projects").json()["items"]) == 1


def test_task_create_with_inputs_and_plan(client) -> None:
    project_id = make_project(client)
    response = client.post(
        "/api/v1/tasks",
        json={
            "project_id": project_id,
            "title": "Board update",
            "objective": "Summarise the quarter",
            "audience": "Board",
            "inputs": [
                {"kind": "prompt", "text": "Summarise this quarter"},
                {"kind": "url", "url": "https://example.com/report"},
            ],
        },
    )
    assert response.status_code == 201, response.text
    task = response.json()
    assert task["status"] == "DRAFT"
    assert len(task["inputs"]) == 2
    stages = [stage["stage"] for stage in task["plan"]]
    assert stages[0] == "validate_inputs"
    assert all(stage["status"] == "planned" for stage in task["plan"]), "plan must not claim progress"

    fetched = client.get(f"/api/v1/tasks/{task['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["title"] == "Board update"

    plan = client.get(f"/api/v1/tasks/{task['id']}/plan")
    assert plan.json()["stages"] == task["plan"]


def test_task_requires_an_input(client) -> None:
    project_id = make_project(client)
    response = client.post("/api/v1/tasks", json={"project_id": project_id, "title": "Empty", "inputs": []})
    assert response.status_code == 422


def test_task_rejects_bad_url_and_unknown_project(client) -> None:
    project_id = make_project(client)
    bad_url = client.post(
        "/api/v1/tasks",
        json={"project_id": project_id, "title": "x", "inputs": [{"kind": "url", "url": "file:///etc/passwd"}]},
    )
    assert bad_url.status_code == 422
    unknown = client.post(
        "/api/v1/tasks",
        json={"project_id": "prj_00000000000000000000000000", "title": "x", "inputs": [{"kind": "prompt", "text": "a"}]},
    )
    assert unknown.status_code == 404


def test_task_requires_uploaded_file(client) -> None:
    project_id = make_project(client)
    response = client.post(
        "/api/v1/tasks",
        json={"project_id": project_id, "title": "File", "inputs": [{"kind": "file", "sha256": "0" * 64}]},
    )
    assert response.status_code == 422
