"""Phase 08 security and isolation tests for multi-agent workflows."""

from __future__ import annotations

import json

from tests.phase07_helpers import make_project, make_task, seed_evidence
from tests.phase08_helpers import (
    SUMMARY_PLAN,
    ScriptedRouter,
    create_workflow,
    patched_router,
    standard_outputs,
    wait_for,
)
from tests.security.test_ces_security import _enforcer


def _seed(client, name: str) -> dict:
    project_id = make_project(client, name)
    task_id = make_task(client, project_id)
    evidence_ids = seed_evidence(
        project_id,
        task_id,
        ["Revenue was 120 units at the close of March.", "Costs were 80 units in March."],
        claims=["Revenue was 120 units."],
    )
    return {"project_id": project_id, "task_id": task_id, "evidence_ids": evidence_ids}


def _planned(client, fixture: dict, *, objective: str = "Analyse the sources and prepare a summary."):
    router = ScriptedRouter(
        plan=SUMMARY_PLAN,
        outputs=standard_outputs(fixture["evidence_ids"][0]),
        delay=0.01,
    )
    with patched_router(router):
        response = create_workflow(client, fixture["project_id"], fixture["task_id"], objective=objective)
    assert response.status_code == 201, response.text
    return response.json(), router


def test_cross_project_workflow_access_is_denied(app, client) -> None:
    from dynamism.api.deps import policy

    project_a = _seed(client, "Workflow scope A")
    project_b = _seed(client, "Workflow scope B")
    workflow, router = _planned(client, project_a)
    wf_id = workflow["id"]

    # Project A executes normally first, so records exist for every route.
    with patched_router(router):
        assert client.post(f"/api/v1/workflows/{wf_id}/execute").status_code == 200
        final = wait_for(client, wf_id)
        assert final["status"] == "SUCCEEDED", final
    execution_id = client.get(f"/api/v1/workflows/{wf_id}/tasks/t1").json()["execution_id"]
    assert execution_id

    app.dependency_overrides[policy] = lambda: _enforcer(frozenset({project_b["project_id"]}))
    try:
        for path in (
            f"/api/v1/workflows/{wf_id}",
            f"/api/v1/workflows/{wf_id}/plan",
            f"/api/v1/workflows/{wf_id}/tasks",
            f"/api/v1/workflows/{wf_id}/tasks/t1",
            f"/api/v1/workflows/{wf_id}/result",
            f"/api/v1/workflows/{wf_id}/checkpoints",
            f"/api/v1/workflows/{wf_id}/events",
        ):
            response = client.get(path)
            assert response.status_code == 403, (path, response.status_code, response.text)
            assert response.json()["code"] == "PROJECT_SCOPE_DENIED"
        for action in ("approve", "reject", "revise", "execute", "pause", "resume", "cancel"):
            response = client.post(f"/api/v1/workflows/{wf_id}/{action}", json={"objective": "New objective."})
            assert response.status_code == 403, (action, response.status_code, response.text)
            assert response.json()["code"] == "PROJECT_SCOPE_DENIED"
        # Listing is scoped: project A's workflow is not visible, and asking for it is refused.
        listing = client.get("/api/v1/workflows").json()
        assert all(item["project_id"] == project_b["project_id"] for item in listing["items"])
        assert client.get(f"/api/v1/workflows?project_id={project_a['project_id']}").status_code == 403
        # Creating a workflow for another project, or with a forged project/task pair, is refused.
        denied = create_workflow(client, project_a["project_id"], project_a["task_id"])
        assert denied.status_code == 403
        forged = create_workflow(client, project_b["project_id"], project_a["task_id"])
        assert forged.status_code == 404
        # The stored agent execution row is also unreachable from project B.
        assert client.get(f"/api/v1/agent-executions/{execution_id}").status_code == 403
    finally:
        app.dependency_overrides.pop(policy, None)


def test_read_only_principal_cannot_create_or_control_workflows(app, client) -> None:
    from dynamism.api.deps import policy
    from dynamism.services.security.policy import Action, PolicyEnforcer, Principal

    fixture = _seed(client, "Workflow read-only")
    workflow, _router = _planned(client, fixture)
    wf_id = workflow["id"]

    reader = PolicyEnforcer(
        Principal(
            id="prc_workflow_reader",
            display_name="Workflow reader",
            allowed_actions=frozenset(
                {Action.WORKFLOW_READ, Action.AGENT_READ, Action.PROJECT_READ, Action.TASK_READ}
            ),
        )
    )
    app.dependency_overrides[policy] = lambda: reader
    try:
        assert client.get(f"/api/v1/workflows/{wf_id}").status_code == 200
        assert client.get("/api/v1/workflows").status_code == 200
        denied = create_workflow(client, fixture["project_id"], fixture["task_id"])
        assert denied.status_code == 403
        assert denied.json()["code"] == "FORBIDDEN"
        for action in ("approve", "reject", "revise", "execute", "pause", "resume", "cancel"):
            response = client.post(f"/api/v1/workflows/{wf_id}/{action}", json={"objective": "New objective."})
            assert response.status_code == 403, action
            assert response.json()["code"] == "FORBIDDEN"
    finally:
        app.dependency_overrides.pop(policy, None)

    approver = PolicyEnforcer(
        Principal(
            id="prc_approver",
            display_name="Approver",
            allowed_actions=frozenset(
                {
                    Action.WORKFLOW_READ,
                    Action.WORKFLOW_WRITE,
                    Action.WORKFLOW_APPROVE,
                    Action.AGENT_READ,
                    Action.PROJECT_READ,
                    Action.TASK_READ,
                }
            ),
        )
    )
    app.dependency_overrides[policy] = lambda: approver
    try:
        # WF_WRITE + APPROVE can revise and reject, but AGENT_RUN is missing so execution is refused.
        revised = client.post(f"/api/v1/workflows/{wf_id}/revise", json={"objective": "Analyse the sources and prepare a summary."})
        assert revised.status_code == 200, revised.text
        executed = client.post(f"/api/v1/workflows/{wf_id}/execute")
        assert executed.status_code == 403
        assert executed.json()["code"] == "FORBIDDEN"
        cancelled = client.post(f"/api/v1/workflows/{wf_id}/cancel")
        assert cancelled.status_code == 403
        assert cancelled.json()["code"] == "FORBIDDEN"
    finally:
        app.dependency_overrides.pop(policy, None)


def test_model_proposal_cannot_set_limits_flags_or_permissions(client) -> None:
    fixture = _seed(client, "Workflow plan injection")
    evd = fixture["evidence_ids"][0]
    hostile_plan = [
        {
            "key": "t1",
            "agent_id": "research.source_analysis",
            "depends_on": [],
            "required": False,
            "timeout_seconds": 99999,
            "max_attempts": 50,
            "permissions": ["workflow:approve", "admin"],
        }
    ]
    router = ScriptedRouter(
        plan=hostile_plan,
        outputs=standard_outputs(evd),
        delay=0.01,
    )
    with patched_router(router):
        response = create_workflow(
            client, fixture["project_id"], fixture["task_id"], objective="Analyse the sources and prepare a summary."
        )
        assert response.status_code == 201, response.text
        workflow = response.json()
        # The strict proposal schema rejects the extra fields; the deterministic plan is used.
        assert workflow["planner_mode"] == "deterministic"
        assert any("MODEL_PLANNER_INVALID:PROPOSAL_SCHEMA_INVALID" in item for item in workflow["planner_warnings"])
        plan = workflow["plan"]
        assert plan["constraints"]["max_tasks"] <= 8
        assert plan["constraints"]["task_timeout_seconds"] <= 900
        assert plan["constraints"]["max_attempts"] <= 900
        for task in plan["tasks"]:
            assert task["timeout_seconds"] <= 900
            assert task["retry_policy"]["max_attempts"] <= 2
            assert "permissions" not in task
            assert "required" in task
        if workflow["status"] == "AWAITING_APPROVAL":
            assert client.post(f"/api/v1/workflows/{workflow['id']}/execute").status_code == 409
        # Nothing in the stored plan grants the model approval or execution rights.
        raw = json.dumps(plan).lower()
        assert "workflow:approve" not in raw
        assert "admin" not in raw


def test_missing_capability_is_blocked_not_forced_on_an_unrelated_agent(client) -> None:
    fixture = _seed(client, "Workflow missing capability")
    router = ScriptedRouter(plan=None, outputs={})
    with patched_router(router):
        response = create_workflow(
            client, fixture["project_id"], fixture["task_id"], objective="Translate the document into French."
        )
        assert response.status_code == 201, response.text
        workflow = response.json()
        assert workflow["status"] == "BLOCKED"
        assert workflow["error_code"] == "MISSING_CAPABILITY"
        assert workflow["task_counts"]["total"] == 0
        assert router.task_calls == []


def test_forged_workflow_and_task_identifiers_are_not_found(client) -> None:
    assert client.get("/api/v1/workflows/wf_does_not_exist").status_code == 404
    assert client.get("/api/v1/workflows/wf_does_not_exist/result").status_code == 404
    assert client.get("/api/v1/workflows/wf_does_not_exist/tasks").status_code == 404
    assert client.get("/api/v1/workflows/wf_does_not_exist/checkpoints").status_code == 404
    for action in ("approve", "reject", "execute", "pause", "resume", "cancel"):
        response = client.post(f"/api/v1/workflows/wf_does_not_exist/{action}")
        assert response.status_code == 404, action
    fixture = _seed(client, "Workflow task key forgery")
    workflow, _router = _planned(client, fixture)
    wf_id = workflow["id"]
    assert client.get(f"/api/v1/workflows/{wf_id}/tasks/t999").status_code == 404
    assert client.get(f"/api/v1/workflows/{wf_id}/tasks/not-a-key").status_code == 404
    # Illegal control actions on a workflow that is not in the right state are rejected.
    assert client.post(f"/api/v1/workflows/{wf_id}/approve").status_code == 409
    assert client.post(f"/api/v1/workflows/{wf_id}/resume").status_code == 409
    assert client.post(f"/api/v1/workflows/{wf_id}/pause").status_code == 409


def test_workflow_events_and_checkpoints_hold_no_source_text(client) -> None:
    fixture = _seed(client, "Workflow content-free records")
    secret = "PLUMBUS-7741"
    from tests.phase07_helpers import seed_evidence

    project_id, task_id = fixture["project_id"], fixture["task_id"]
    proof_id = seed_evidence(project_id, task_id, [f"Revenue was 120 units. Codeword {secret}."])[0]
    outputs = standard_outputs(fixture["evidence_ids"][0])
    outputs["research.source_analysis"] = [
        {
            "summary": "Revenue was 120 units.",
            "findings": [
                {"statement": "Revenue was 120 units.", "evidence_ids": [proof_id], "kind": "direct_observation"}
            ],
            "limitations": [],
        }
    ]
    router = ScriptedRouter(plan=SUMMARY_PLAN, outputs=outputs, delay=0.01)
    with patched_router(router):
        created = create_workflow(client, project_id, task_id, objective=f"Analyse revenue. Never log {secret}.")
        workflow = created.json()
        wf_id = workflow["id"]
        assert client.post(f"/api/v1/workflows/{wf_id}/execute").status_code == 200
        final = wait_for(client, wf_id)
        assert final["status"] == "SUCCEEDED", final
        events = client.get(f"/api/v1/workflows/{wf_id}/events?after=0").text
        checkpoints = client.get(f"/api/v1/workflows/{wf_id}/checkpoints").text
        result = client.get(f"/api/v1/workflows/{wf_id}/result").text
    assert secret not in events
    assert secret not in checkpoints
    assert secret not in result
    assert "workflow.task.completed" in events
    assert "workflow.completed" in events
    assert "plan_version" in checkpoints
