"""Deterministic mock runtime. Tests only.

It answers with a fixed, clearly labelled string, so a wiring test cannot be mistaken for
real inference. The router refuses this adapter unless ``DYNAMISM_ALLOW_MOCK_ADAPTER=1``
is set, and every response carries ``is_mock: true``, which the API passes to the client.
"""

from __future__ import annotations

import hashlib
import os
from collections.abc import Callable, Iterator
from typing import Any

from .base import AdapterError, Generation, Message

BANNER = "[MOCK RUNTIME] No model was executed."


class MockAdapter:
    name = "mock"
    supports_generate = True
    supports_stream = True
    supports_embed = True
    supports_unload = False

    def __init__(self) -> None:
        self._installed = ["mock-instruct"]

    def _gate(self) -> None:
        if os.environ.get("DYNAMISM_ALLOW_MOCK_ADAPTER") != "1":
            raise AdapterError(
                "MOCK_REFUSED",
                "The mock runtime is disabled. Set DYNAMISM_ALLOW_MOCK_ADAPTER=1 only for tests.",
            )

    def health(self) -> dict[str, Any]:
        enabled = os.environ.get("DYNAMISM_ALLOW_MOCK_ADAPTER") == "1"
        return {
            "status": "ok" if enabled else "unavailable",
            "detail": "Mock runtime (test only)." if enabled else "Mock runtime is disabled.",
            "installed": list(self._installed) if enabled else [],
        }

    def installed(self) -> list[str]:
        return list(self._installed) if os.environ.get("DYNAMISM_ALLOW_MOCK_ADAPTER") == "1" else []

    def describe(self, model_name: str) -> dict[str, Any]:
        self._gate()
        return {
            "digest": "mock-digest",
            "family": "mock",
            "quantization": "none",
            "context_window": 8192,
            "licence": "test-only",
            "capabilities": ["text_generation", "chat", "embeddings", "vision"],
        }

    def generate(
        self,
        model: str,
        messages: list[Message],
        *,
        max_tokens: int,
        temperature: float,
        seed: int | None,
        context_tokens: int,
        response_format: dict[str, Any] | None,
        timeout: float,
        cancel: Callable[[], bool] | None = None,
    ) -> Generation:
        self._gate()
        last = messages[-1].content if messages else ""
        if response_format and response_format.get("type") == "json":
            content = '{"ok": true, "echo": "' + hashlib.sha256(last.encode("utf-8")).hexdigest()[:12] + '"}'
        else:
            content = f"{BANNER} You said: {last[:200]}"
        return Generation(
            content=content,
            prompt_tokens=len(last) // 4,
            completion_tokens=len(content) // 4,
            model_digest="mock-digest",
            finish_reason="stop",
        )

    def stream(
        self,
        model: str,
        messages: list[Message],
        *,
        max_tokens: int,
        temperature: float,
        seed: int | None,
        context_tokens: int,
        timeout: float,
        cancel: Callable[[], bool] | None = None,
    ) -> Iterator[dict[str, Any]]:
        self._gate()
        generated = self.generate(
            model,
            messages,
            max_tokens=max_tokens,
            temperature=temperature,
            seed=seed,
            context_tokens=context_tokens,
            response_format=None,
            timeout=timeout,
        )
        for index in range(0, len(generated.content), 8):
            if cancel is not None and cancel():
                raise AdapterError("CANCELLED", "The request was cancelled.")
            yield {"delta": generated.content[index : index + 8]}
        yield {"usage": {"completion_tokens": generated.completion_tokens}}

    def embed(self, model: str, texts: list[str], *, timeout: float) -> list[list[float]]:
        self._gate()
        vectors: list[list[float]] = []
        for text in texts:
            digest = hashlib.sha256(text.encode("utf-8")).digest()
            vectors.append([round(byte / 255.0, 4) for byte in digest[:8]])
        return vectors

    def unload(self, model_name: str) -> bool:
        return False
