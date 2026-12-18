from __future__ import annotations


def test_conversation_persists_messages(client) -> None:
    created = client.post("/api/v1/assistant/conversations", json={})
    assert created.status_code == 200
    conversation_id = created.json()["id"]

    reply = client.post(
        f"/api/v1/assistant/conversations/{conversation_id}/messages",
        json={"content": "How do I create a project?"},
    )
    assert reply.status_code == 200, reply.text
    body = reply.json()
    assert body["is_mock"] is True
    assert "MOCK PROVIDER" in body["assistant"]["content"]
    assert body["assistant"]["role"] == "assistant"

    detail = client.get(f"/api/v1/assistant/conversations/{conversation_id}").json()
    assert [message["role"] for message in detail["messages"]] == ["user", "assistant"]
    assert detail["messages"][0]["seq"] == 1

    listing = client.get("/api/v1/assistant/conversations").json()
    assert listing["items"][0]["message_count"] == 2


def test_empty_message_rejected(client) -> None:
    conversation_id = client.post("/api/v1/assistant/conversations", json={}).json()["id"]
    response = client.post(
        f"/api/v1/assistant/conversations/{conversation_id}/messages", json={"content": "   "}
    )
    assert response.status_code == 422


def test_unknown_conversation_returns_404(client) -> None:
    response = client.post(
        "/api/v1/assistant/conversations/cnv_00000000000000000000000000/messages",
        json={"content": "hello"},
    )
    assert response.status_code == 404


def test_streaming_transport(client) -> None:
    conversation_id = client.post("/api/v1/assistant/conversations", json={}).json()["id"]
    response = client.post(
        f"/api/v1/assistant/conversations/{conversation_id}/messages/stream",
        json={"content": "What models are available?"},
    )
    assert response.status_code == 200
    assert "event: message.start" in response.text
    assert "event: message.delta" in response.text
    assert "event: message.done" in response.text
    assert '"is_mock": true' in response.text


def test_assistant_cannot_export(client) -> None:
    """There is no assistant route that can approve or export (ADR-031)."""
    conversation_id = client.post("/api/v1/assistant/conversations", json={}).json()["id"]
    for path in (
        f"/api/v1/assistant/conversations/{conversation_id}/approve",
        f"/api/v1/assistant/conversations/{conversation_id}/export",
    ):
        assert client.post(path, json={}).status_code in {404, 405}


def test_registries_are_closed_and_valid(app) -> None:
    import pytest

    from dynamism.paths import catalog_dir
    from dynamism.services.assistant.registries import RegistryError, load_registries

    registries = load_registries(catalog_dir())
    assert "projects.list" in registries.routes
    for action in registries.actions.values():
        if action.effect_class != "navigate":
            assert action.requires_confirmation, f"{action.id} must require confirmation"
    with pytest.raises(RegistryError):
        load_registries(catalog_dir() / "does-not-exist")


def test_mock_reply_is_deterministic(client) -> None:
    conversation_id = client.post("/api/v1/assistant/conversations", json={}).json()["id"]
    payload = {"content": "Tell me about export"}
    first = client.post(f"/api/v1/assistant/conversations/{conversation_id}/messages", json=payload).json()
    second = client.post(f"/api/v1/assistant/conversations/{conversation_id}/messages", json=payload).json()
    assert first["assistant"]["content"] == second["assistant"]["content"]


def test_mock_reply_explains_real_review_and_export_workflow(client) -> None:
    conversation_id = client.post("/api/v1/assistant/conversations", json={}).json()["id"]
    reply = client.post(
        f"/api/v1/assistant/conversations/{conversation_id}/messages",
        json={"content": "How do I review and export a deliverable?"},
    )
    assert reply.status_code == 200, reply.text
    body = reply.json()
    content = body["assistant"]["content"]
    assert "not available" not in content.lower()
    assert "Awaiting human review" in content
    assert "cannot approve, reject or export" in content
    from dynamism.paths import catalog_dir
    from dynamism.services.assistant.provider import MockChatProvider
    from dynamism.services.assistant.registries import load_registries

    reply_obj = MockChatProvider().reply(
        user_message="How do I review and export a deliverable?",
        history=[],
        registries=load_registries(catalog_dir()),
    )
    assert any(action.get("path") == "/review" for action in reply_obj.suggested_actions)


def test_registry_marks_review_available() -> None:
    from dynamism.paths import catalog_dir
    from dynamism.services.assistant.registries import load_registries

    registries = load_registries(catalog_dir())
    assert registries.routes["review.queue"].path == "/review"
    assert registries.routes["review.queue"].status == "available"
    assert registries.features["review"].status == "available"
    assert registries.actions["export.download"].requires_confirmation is True
