"""Runtime adapter contract.

Every runtime sits behind this interface, so the router never learns a vendor request
shape. An adapter reports what it supports truthfully: it raises ``unsupported`` rather
than pretending. Adapter errors carry a stable code that the router maps to an HTTP
response.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Any, Protocol


class AdapterError(Exception):
    """A runtime failure with a stable code."""

    def __init__(self, code: str, detail: str, *, retryable: bool = False) -> None:
        super().__init__(detail)
        self.code = code
        self.detail = detail
        self.retryable = retryable


@dataclass(frozen=True)
class Message:
    role: str
    content: str

    def to_dict(self) -> dict[str, str]:
        return {"role": self.role, "content": self.content}


@dataclass
class Generation:
    content: str
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    model_digest: str | None = None
    finish_reason: str | None = None
    first_token_ms: float | None = None
    extra: dict[str, Any] = field(default_factory=dict)


class RuntimeAdapter(Protocol):
    name: str

    def health(self) -> dict[str, Any]:
        """Reachability plus installed model names. Never raises for a missing runtime."""

    def installed(self) -> list[str]:
        ...

    def describe(self, model_name: str) -> dict[str, Any]:
        """Runtime metadata for one model: digest, quantisation, context, licence."""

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
        ...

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
        """Yield ``{"delta": str}`` per chunk and one final ``{"usage": {...}}``."""

    def embed(self, model: str, texts: list[str], *, timeout: float) -> list[list[float]]:
        ...

    def unload(self, model_name: str) -> bool:
        ...


def require_supported(adapter: RuntimeAdapter, operation: str) -> None:
    if not getattr(adapter, "supports_" + operation, False):
        raise AdapterError(
            "UNSUPPORTED_OPERATION",
            f"Runtime {adapter.name!r} does not support {operation} for this model.",
        )
