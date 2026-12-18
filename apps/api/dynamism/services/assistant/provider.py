"""Chat providers.

Two providers exist:

* ``router`` — real local inference through the Model Gateway. The provider is a thin
  prompt builder; it never talks to a runtime and never chooses a model.
* ``mock`` — a deterministic, clearly labelled test provider. It is never presented as AI.

A provider returns the reply text plus its provenance. ``is_mock`` is always explicit so
the UI and the API can label every answer.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Protocol

from ..assistant.registries import Registries


@dataclass(frozen=True)
class ChatReply:
    content: str
    provider: str
    is_mock: bool
    suggested_actions: list[dict[str, str]] = field(default_factory=list)
    model: dict[str, object] | None = None


class ChatProvider(Protocol):
    name: str
    is_mock: bool
    supports_stream: bool

    def reply(self, *, user_message: str, history: list[tuple[str, str]], registries: Registries) -> ChatReply:
        ...


MOCK_BANNER = (
    "[MOCK PROVIDER] This reply comes from a deterministic test provider. "
    "No AI model is running. Answers are limited to the registered product facts below."
)

SYSTEM_PROMPT = (
    "You are the DYNAMISM assistant. DYNAMISM is a local-first, evidence-controlled "
    "AI transformation workspace. Answer from the product facts below. If a fact is not "
    "listed, say that you do not know; do not invent routes, features or results. "
    "You can explain which registered specialist agent fits a task, and that multi-agent "
    "workflows are planned, approved and run only by explicit user action from the Workflows "
    "page or the chat workflow panel. You cannot run an agent, start tasks or workflows, "
    "approve work or export deliverables yourself. Say so if asked. Never claim to have read "
    "a document or that an agent or workflow ran. Keep answers under 120 words."
)

HISTORY_TURNS = 8
HISTORY_CHARS = 1200


class RouterChatProvider:
    """Local chat through the Model Router. No cloud path exists."""

    name = "router"
    is_mock = False
    supports_stream = True

    def _inference_facts(self) -> list[str]:
        """Name the runtime and models the router reports right now.

        This asks the router, never a runtime, and it is best effort: with no gateway the
        assistant is told that no model is reachable instead of guessing.
        """
        from ...context import get_settings
        from ..models.client import ModelGatewayClient

        try:
            models = ModelGatewayClient(get_settings()).list_models()
        except Exception:  # noqa: BLE001 - facts are best effort
            models = []
        usable = [item for item in models if str(item.get("state")) in {"AVAILABLE", "BUSY"}]
        if not usable:
            return ["- Local inference: no model is reachable right now. Say so if asked."]
        lines = ["- Inference runs on this machine only, through the Model Router."]
        for item in usable:
            capabilities = ", ".join(str(cap) for cap in (item.get("capabilities") or [])[:4])
            lines.append(
                f"- Installed model {item.get('name')} ({item.get('runtime')}) is available "
                f"locally for: {capabilities}."
            )
        return lines

    def _agent_facts(self) -> list[str]:
        from ...context import get_agent_registry

        try:
            registry = get_agent_registry()
        except Exception:  # noqa: BLE001 - facts are best effort
            return []
        lines = ["- Specialist agents are run only by explicit user choice from the Agents page or the chat agent panel."]
        for loaded in registry.all():
            manifest = loaded.manifest
            state = registry.state(manifest.id)
            lines.append(
                f"- Agent {manifest.name} (id {manifest.id}, family {manifest.family}, {state}): "
                f"{manifest.purpose} Use when: {'; '.join(manifest.use_cases[:2])}"
            )
        return lines

    def _facts(self, registries: Registries) -> str:
        lines = ["Product facts:"]
        for route in registries.routes.values():
            state = "available" if route.status == "available" else f"planned (Phase {route.phase})"
            lines.append(f"- {route.label} at {route.path}: {state}. {route.description}")
        for feature in registries.features.values():
            state = "available" if feature.status == "available" else f"planned (Phase {feature.phase})"
            lines.append(f"- {feature.label}: {state}. {feature.description}")
        lines.extend(self._inference_facts())
        lines.extend(self._agent_facts())
        lines.append(
            "- Multi-agent workflows: the user explicitly submits an objective from the Workflows "
            "page or the chat workflow panel. Plans are validated, may need human approval, run "
            "bounded parallel tasks and produce internal validated analysis only (no deliverable file)."
        )
        lines.append(
            "- Deliverable transformations: the user explicitly submits a transformation request from "
            "the Deliverables page or the chat transformation panel. The request resolves approved "
            "deliverable definitions, runs the same workflow orchestrator and renders real local files. "
            "Generation is not human approval or export. Blocked formats such as audio and video are "
            "reported as unavailable, never as generated."
        )
        lines.append(
            "- Human review and export: every generated version starts as Awaiting human review. "
            "The user opens Review & Approve at /review to inspect content, cited evidence, verification "
            "and security results, edit content (which creates a new version), comment, request full or "
            "section regeneration, approve or reject. Approval binds to one exact version and content hash. "
            "Only the latest approved version whose security gate passes can be exported as files or a ZIP. "
            "The assistant can explain this workflow and navigate to /review, but it cannot approve, reject or export."
        )
        return "\n".join(lines)[:6000]

    def _messages(
        self, *, user_message: str, history: list[tuple[str, str]], registries: Registries
    ) -> list[dict[str, str]]:
        messages = [{"role": "system", "content": f"{SYSTEM_PROMPT}\n\n{self._facts(registries)}"}]
        for role, content in history[-HISTORY_TURNS * 2 :]:
            if role in {"user", "assistant"} and content.strip():
                messages.append({"role": role, "content": content.strip()[:HISTORY_CHARS]})
        messages.append({"role": "user", "content": user_message.strip()[:4000]})
        return messages

    def reply(self, *, user_message: str, history: list[tuple[str, str]], registries: Registries) -> ChatReply:
        from ...context import get_settings
        from ..models.router import InferenceRouter

        router = InferenceRouter(get_settings())
        result = router.generate(
            self._messages(user_message=user_message, history=history, registries=registries),
            capability="chat",
            priority="interactive",
            deadline_ms=int(get_settings().inference_timeout_seconds * 1000) - 1000,
        )
        model = result.get("model") or {}
        return ChatReply(
            content=str((result.get("output") or {}).get("content") or "").strip(),
            provider=self.name,
            is_mock=bool(model.get("is_mock")),
            model={
                "id": model.get("id"),
                "name": model.get("name"),
                "runtime": model.get("runtime"),
                "digest": model.get("version_digest"),
            },
        )

    def stream(
        self, *, user_message: str, history: list[tuple[str, str]], registries: Registries
    ) -> Iterator[dict[str, object]]:
        """Yield ``{"delta": str}`` then ``{"done": {...provenance}}``."""
        from ...context import get_settings
        from ..models.router import InferenceRouter

        settings = get_settings()
        router = InferenceRouter(settings)
        collected: list[str] = []
        done: dict[str, object] = {}
        for frame in router.stream(
            self._messages(user_message=user_message, history=history, registries=registries),
            capability="chat",
            deadline_ms=int(settings.inference_timeout_seconds * 1000) - 1000,
        ):
            if frame["event"] == "token":
                delta = str(frame["data"].get("delta") or "")
                if delta:
                    collected.append(delta)
                    yield {"delta": delta}
            elif frame["event"] == "done":
                done = dict(frame["data"])
            elif frame["event"] == "error":
                detail = frame["data"]
                raise RuntimeError(str(detail.get("detail") or detail.get("code") or "stream failed"))
        yield {"done": {"content": "".join(collected), "model": (done.get("model") or {})}}


class MockChatProvider:
    """Deterministic, offline, honest. Useful for testing the transport and the shell."""

    name = "mock"
    is_mock = True
    supports_stream = False

    def reply(
        self, *, user_message: str, history: list[tuple[str, str]], registries: Registries
    ) -> ChatReply:
        text = user_message.lower()
        actions: list[dict[str, str]] = []

        def route_reply(route_id: str, extra: str = "") -> ChatReply:
            route = registries.routes.get(route_id)
            if route is None:
                raise KeyError(route_id)
            actions.append({"type": "navigate", "route_id": route.id, "path": route.path})
            availability = (
                f"It is available at `{route.path}`."
                if route.status == "available"
                else f"It is planned for Phase {route.phase} and is not available yet."
            )
            return ChatReply(
                content=f"{MOCK_BANNER}\n\n{route.label}: {route.description} {availability} {extra}".strip(),
                provider=self.name,
                is_mock=True,
                suggested_actions=actions,
            )

        if re.search(r"\b(new task|create a task|start a task|compose)\b", text):
            return route_reply(
                "tasks.new",
                "Starting a transformation runs through the task composer, not the chat.",
            )
        if re.search(r"\b(project|projects)\b", text):
            return route_reply("projects.list")
        if re.search(r"\b(review|approval|approve|reject|export|download)\b", text):
            return route_reply(
                "review.queue",
                "Every generated version starts as Awaiting human review. Reviewers inspect content, "
                "evidence, verification and security, edit, comment, request full or section regeneration, "
                "approve or reject. Approval binds to the exact version and content hash; only the latest "
                "approved version that passes the security gate can be exported. Approval and export are "
                "human actions, and the assistant cannot approve, reject or export.",
            )
        if re.search(r"\b(deliverable|deliverables|transform|generation)\b", text):
            return route_reply(
                "deliverables.list",
                "Choose an approved deliverable definition, provide sources and settings, and follow real "
                "processing events. Generated versions then appear in Review & Approve.",
            )
        if re.search(r"\b(library|output|outputs)\b", text):
            return route_reply(
                "library.outputs",
                "Open the review workspace for a version to approve it and export approved files.",
            )
        if re.search(r"\b(workflow|workflows|orchestrat|multi-agent|multi agent)\b", text):
            return route_reply(
                "workflows.list",
                "Workflows are submitted only by explicit user action from the Workflows page or the chat workflow panel. "
                "Every plan is validated and may need human approval. The assistant cannot approve or run a workflow on its own.",
            )
        if re.search(r"\b(agent|agents|skill|skills|specialist)\b", text):
            try:
                from ...context import get_agent_registry

                registry = get_agent_registry()
                names = "; ".join(
                    f"{item.manifest.name} ({item.manifest.id}, {registry.state(item.manifest.id)})"
                    for item in registry.all()
                )
            except Exception:  # noqa: BLE001 - facts are best effort
                names = ""
            return ChatReply(
                content=(
                    f"{MOCK_BANNER}\n\nRegistered specialist agents: {names or 'none'}. "
                    "The assistant cannot run an agent. Open the Agents page or the chat agent panel and choose one explicitly."
                ),
                provider=self.name,
                is_mock=True,
                suggested_actions=[{"type": "navigate", "route_id": "agents.list", "path": "/agents"}],
            )
        if re.search(r"\b(model|models|ollama|inference)\b", text):
            return ChatReply(
                content=(
                    f"{MOCK_BANNER}\n\nLocal models are registered in the Model Router. "
                    "This test provider does not run one, so it cannot answer from a model."
                ),
                provider=self.name,
                is_mock=True,
                suggested_actions=[{"type": "navigate", "route_id": "models.list", "path": "/models"}],
            )
        if re.search(r"\b(help|how do i|what can you do|capabilit)\b", text):
            routes = ", ".join(f"{r.label} ({r.path})" for r in registries.routes.values())
            return ChatReply(
                content=(
                    f"{MOCK_BANNER}\n\nRegistered routes: {routes}. "
                    "This build has no language model, so the assistant will not invent an answer."
                ),
                provider=self.name,
                is_mock=True,
            )
        return ChatReply(
            content=(
                f"{MOCK_BANNER}\n\nI received: \"{user_message.strip()[:300]}\". "
                "This build has no language model, so I will not invent an answer. "
                "Ask about routes, projects, models, or export, or open the task composer."
            ),
            provider=self.name,
            is_mock=True,
            suggested_actions=[{"type": "navigate", "route_id": "tasks.new", "path": "/tasks/new"}],
        )


_PROVIDERS: dict[str, ChatProvider] = {
    "router": RouterChatProvider(),
    MockChatProvider.name: MockChatProvider(),
}


def get_provider(name: str) -> ChatProvider:
    if name not in _PROVIDERS:
        raise KeyError(f"unknown chat provider {name!r}")
    return _PROVIDERS[name]


def provider_names() -> list[str]:
    return sorted(_PROVIDERS)
