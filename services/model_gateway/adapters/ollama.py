"""Ollama adapter.

Ollama is the approved primary runtime (ADR-011): it runs on Windows, manages model
downloads, and exposes a small HTTP API on loopback. This adapter only talks to a
loopback endpoint. A non-loopback endpoint is refused, so no request can be sent to a
network inference service.

No prompt or output text is written here. Only calls, tokens and timings travel back.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable, Iterator
from typing import Any
from urllib.parse import urlparse

import httpx

from .base import AdapterError, Generation, Message

LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


def require_loopback(endpoint: str) -> str:
    parsed = urlparse(endpoint)
    if parsed.scheme not in {"http", "https"} or parsed.hostname not in LOOPBACK_HOSTS:
        raise AdapterError(
            "ENDPOINT_NOT_ALLOWED",
            "The inference endpoint must be a loopback address. Remote inference is refused.",
        )
    return endpoint.rstrip("/")


class OllamaAdapter:
    name = "ollama"
    supports_generate = True
    supports_stream = True
    supports_embed = True
    supports_unload = True

    def __init__(self, endpoint: str, *, probe_timeout: float = 2.0) -> None:
        self.endpoint = require_loopback(endpoint)
        self.probe_timeout = probe_timeout

    def _client(self, timeout: float | None = None) -> httpx.Client:
        return httpx.Client(base_url=self.endpoint, timeout=timeout or self.probe_timeout)

    def health(self) -> dict[str, Any]:
        try:
            with self._client() as client:
                response = client.get("/api/tags")
        except httpx.HTTPError as exc:
            return {
                "status": "unavailable",
                "detail": f"Ollama is not reachable at {self.endpoint} ({type(exc).__name__}).",
                "installed": [],
            }
        if response.status_code != 200:
            return {
                "status": "unavailable",
                "detail": f"Ollama returned HTTP {response.status_code}.",
                "installed": [],
            }
        try:
            models = [item.get("name", "") for item in response.json().get("models", [])]
        except ValueError:
            return {"status": "degraded", "detail": "Ollama returned an unreadable model list.", "installed": []}
        return {
            "status": "ok",
            "detail": f"Ollama reachable with {len([m for m in models if m])} model(s).",
            "installed": [name for name in models if name],
        }

    def installed(self) -> list[str]:
        return list(self.health().get("installed") or [])

    def loaded(self) -> list[str]:
        """Models the runtime currently holds in memory (``/api/ps``)."""
        try:
            with self._client() as client:
                response = client.get("/api/ps")
        except httpx.HTTPError:
            return []
        if response.status_code != 200:
            return []
        try:
            return [str(item.get("name") or item.get("model") or "") for item in response.json().get("models", [])]
        except ValueError:
            return []

    def describe(self, model_name: str) -> dict[str, Any]:
        try:
            with self._client(timeout=max(5.0, self.probe_timeout)) as client:
                response = client.post("/api/show", json={"model": model_name})
        except httpx.HTTPError as exc:
            raise AdapterError("RUNTIME_ERROR", f"Ollama show failed: {type(exc).__name__}.") from exc
        if response.status_code == 404:
            raise AdapterError("MODEL_NOT_INSTALLED", f"Model {model_name!r} is not installed in Ollama.")
        if response.status_code != 200:
            raise AdapterError("RUNTIME_ERROR", f"Ollama show returned HTTP {response.status_code}.")
        body = response.json()
        info = body.get("model_info") or {}
        context = None
        for key, value in info.items():
            if key.endswith("context_length") and isinstance(value, int):
                context = value
                break
        details = body.get("details") or {}
        return {
            "digest": body.get("digest") or info.get("general.basename"),
            "family": details.get("family"),
            "quantization": details.get("quantization_level"),
            "parameter_size": details.get("parameter_size"),
            "context_window": context,
            "licence": body.get("license"),
            "capabilities": body.get("capabilities") or [],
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
        payload: dict[str, Any] = {
            "model": model,
            "messages": [message.to_dict() for message in messages],
            "stream": False,
            # Hybrid reasoning models spend the token budget on thinking and return an
            # empty answer. The router does not need a chain of thought, so it is off.
            "think": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
                "num_ctx": context_tokens,
            },
        }
        if seed is not None:
            payload["options"]["seed"] = seed
        if response_format and response_format.get("type") == "json":
            schema = response_format.get("schema")
            # Ollama accepts a full JSON schema in `format` and constrains decoding to it.
            payload["format"] = schema if isinstance(schema, dict) else "json"
        started = time.perf_counter()
        try:
            with self._client(timeout=timeout) as client:
                response = client.post("/api/chat", json=payload)
        except httpx.TimeoutException as exc:
            raise AdapterError("TIMEOUT", f"Inference exceeded {int(timeout)} s.", retryable=False) from exc
        except httpx.HTTPError as exc:
            raise AdapterError("RUNTIME_ERROR", f"Ollama request failed: {type(exc).__name__}.", retryable=True) from exc
        if response.status_code == 404:
            raise AdapterError("MODEL_NOT_INSTALLED", f"Model {model!r} is not installed.")
        if response.status_code >= 500:
            raise AdapterError("RUNTIME_ERROR", f"Ollama returned HTTP {response.status_code}.", retryable=True)
        if response.status_code != 200:
            raise AdapterError("RUNTIME_ERROR", f"Ollama returned HTTP {response.status_code}.")
        try:
            body = response.json()
        except ValueError as exc:
            raise AdapterError("RUNTIME_ERROR", "Ollama returned unreadable JSON.", retryable=True) from exc
        message = body.get("message") or {}
        content = str(message.get("content") or "")
        return Generation(
            content=content,
            prompt_tokens=body.get("prompt_eval_count"),
            completion_tokens=body.get("eval_count"),
            model_digest=body.get("model"),
            finish_reason=body.get("done_reason"),
            extra={"duration_ms": int((time.perf_counter() - started) * 1000)},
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
        payload: dict[str, Any] = {
            "model": model,
            "messages": [message.to_dict() for message in messages],
            "stream": True,
            "think": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
                "num_ctx": context_tokens,
            },
        }
        if seed is not None:
            payload["options"]["seed"] = seed
        usage: dict[str, Any] = {}
        try:
            with (
                self._client(timeout=timeout) as client,
                client.stream("POST", "/api/chat", json=payload) as response,
            ):
                if response.status_code == 404:
                    raise AdapterError("MODEL_NOT_INSTALLED", f"Model {model!r} is not installed.")
                if response.status_code != 200:
                    raise AdapterError(
                        "RUNTIME_ERROR", f"Ollama stream returned HTTP {response.status_code}."
                    )
                for line in response.iter_lines():
                    if cancel is not None and cancel():
                        raise AdapterError("CANCELLED", "The request was cancelled.")
                    if not line:
                        continue
                    try:
                        chunk = json.loads(line)
                    except ValueError as exc:
                        raise AdapterError("RUNTIME_ERROR", "Ollama stream returned unreadable JSON.") from exc
                    delta = str((chunk.get("message") or {}).get("content") or "")
                    if delta:
                        yield {"delta": delta}
                    if chunk.get("done"):
                        usage = {
                            "prompt_tokens": chunk.get("prompt_eval_count"),
                            "completion_tokens": chunk.get("eval_count"),
                            "model": chunk.get("model"),
                            "finish_reason": chunk.get("done_reason"),
                        }
        except httpx.TimeoutException as exc:
            raise AdapterError("TIMEOUT", f"Inference exceeded {int(timeout)} s.") from exc
        except httpx.HTTPError as exc:
            raise AdapterError("RUNTIME_ERROR", f"Ollama stream failed: {type(exc).__name__}.") from exc
        yield {"usage": usage}

    def embed(self, model: str, texts: list[str], *, timeout: float) -> list[list[float]]:
        try:
            with self._client(timeout=timeout) as client:
                response = client.post("/api/embed", json={"model": model, "input": texts})
        except httpx.HTTPError as exc:
            raise AdapterError("RUNTIME_ERROR", f"Ollama embed failed: {type(exc).__name__}.") from exc
        if response.status_code == 404:
            raise AdapterError("MODEL_NOT_INSTALLED", f"Embedding model {model!r} is not installed.")
        if response.status_code != 200:
            raise AdapterError("RUNTIME_ERROR", f"Ollama embed returned HTTP {response.status_code}.")
        vectors = response.json().get("embeddings") or []
        if len(vectors) != len(texts):
            raise AdapterError("RUNTIME_ERROR", "Ollama returned the wrong number of embeddings.")
        return [list(map(float, vector)) for vector in vectors]

    def unload(self, model_name: str) -> bool:
        try:
            with self._client(timeout=max(5.0, self.probe_timeout)) as client:
                client.post("/api/generate", json={"model": model_name, "keep_alive": 0})
        except httpx.HTTPError:
            return False
        return True
