"""Model registry: one declarative list of approved local models.

``models/registry.yaml`` is the source of truth. An entry is routable only when it is
registered, enabled, licence-reviewed and installed in its runtime. The registry never
downloads anything: a model listed here but absent from the runtime is reported as
``unavailable``.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

CAPABILITIES = {
    "chat",
    "text_generation",
    "reasoning",
    "summarisation",
    "classification",
    "information_extraction",
    "embeddings",
    "vision",
    "asr",
    "ocr",
    "reranking",
    "ocr_text",
    "translation",
    "long_context",
}

STATES = {
    "DISCOVERED",
    "REGISTERED",
    "AVAILABLE",
    "LOADING",
    "READY",
    "BUSY",
    "DEGRADED",
    "UNAVAILABLE",
    "DISABLED",
    "FAILED",
}

LICENCE_REVIEW = {"done", "pending", "rejected"}
MAX_ENABLED_MODELS = 40


class RegistryError(ValueError):
    """The registry file is invalid. The gateway refuses to start with a broken registry."""


@dataclass
class ModelEntry:
    id: str
    name: str
    runtime: str
    capabilities: list[str]
    context_window: int
    licence: str
    licence_review: str
    runtime_ref: str | None = None
    family: str | None = None
    quantization: str | None = None
    modalities: dict[str, list[str]] = field(default_factory=lambda: {"in": ["text"], "out": ["text"]})
    max_output_default: int = 1024
    resources: dict[str, Any] = field(default_factory=dict)
    enabled: bool = True
    model_path: str | None = None
    notes: str = ""
    source: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "runtime": self.runtime,
            "runtime_ref": self.runtime_ref or self.name,
            "family": self.family,
            "capabilities": list(self.capabilities),
            "modalities": dict(self.modalities),
            "context_window": self.context_window,
            "max_output_default": self.max_output_default,
            "quantization": self.quantization,
            "licence": self.licence,
            "licence_review": self.licence_review,
            "resources": dict(self.resources),
            "enabled": self.enabled,
            "notes": self.notes,
            "source": self.source,
        }


def _require(data: dict[str, Any], key: str, where: str) -> Any:
    if key not in data or data[key] in (None, "", []):
        raise RegistryError(f"{where}: missing required field {key!r}")
    return data[key]


def _entry(raw: dict[str, Any], index: int) -> ModelEntry:
    where = f"models[{index}]"
    model_id = str(_require(raw, "id", where))
    if not model_id.startswith("mdl_"):
        raise RegistryError(f"{where}: id must start with 'mdl_'")
    caps = [str(item) for item in _require(raw, "capabilities", where)]
    unknown = [cap for cap in caps if cap not in CAPABILITIES]
    if unknown:
        raise RegistryError(f"{where}: unknown capabilities {unknown}")
    review = str(raw.get("licence_review", "pending"))
    if review not in LICENCE_REVIEW:
        raise RegistryError(f"{where}: licence_review must be one of {sorted(LICENCE_REVIEW)}")
    context = int(raw.get("context_window") or 0)
    if context < 512:
        raise RegistryError(f"{where}: context_window must be at least 512 tokens")
    runtime = str(_require(raw, "runtime", where))
    return ModelEntry(
        id=model_id,
        name=str(_require(raw, "name", where)),
        runtime=runtime,
        runtime_ref=str(raw.get("runtime_ref") or raw["name"]),
        capabilities=caps,
        context_window=context,
        licence=str(raw.get("licence") or "unreviewed"),
        licence_review=review,
        family=raw.get("family"),
        quantization=raw.get("quantization"),
        modalities=raw.get("modalities") or {"in": ["text"], "out": ["text"]},
        max_output_default=int(raw.get("max_output_default") or 1024),
        resources=raw.get("resources") or {},
        enabled=bool(raw.get("enabled", True)),
        model_path=raw.get("model_path"),
        notes=str(raw.get("notes") or ""),
        source=raw.get("source"),
    )


class Registry:
    def __init__(self, path: Path, state_path: Path | None = None) -> None:
        self.path = path
        self.state_path = state_path
        self.models: list[ModelEntry] = []
        self.runtime: dict[str, Any] = {}
        self.limits: dict[str, Any] = {}
        self.version = 0
        self.load()

    def load(self) -> None:
        try:
            document = yaml.safe_load(self.path.read_text(encoding="utf-8")) or {}
        except FileNotFoundError as exc:
            raise RegistryError(f"registry file not found: {self.path}") from exc
        except yaml.YAMLError as exc:
            raise RegistryError(f"registry YAML is invalid: {exc}") from exc

        raw_models = document.get("models") or []
        if not isinstance(raw_models, list):
            raise RegistryError("registry: 'models' must be a list")
        entries = [_entry(raw, index) for index, raw in enumerate(raw_models)]
        seen: set[str] = set()
        for entry in entries:
            if entry.id in seen:
                raise RegistryError(f"duplicate model id {entry.id}")
            seen.add(entry.id)
        approved = list((document.get("runtime") or {}).get("approved_adapters") or ["ollama"])
        for entry in entries:
            if entry.runtime not in approved:
                raise RegistryError(
                    f"{entry.id}: runtime {entry.runtime!r} is not in approved_adapters {approved}"
                )

        self.models = entries
        self.runtime = document.get("runtime") or {}
        self.limits = document.get("limits") or {}
        self.version = int(document.get("registry_version") or 1)
        self._apply_state()

    def _apply_state(self) -> None:
        """Persist operator enable/disable without editing the reviewed YAML."""
        if self.state_path is None or not self.state_path.is_file():
            return
        try:
            state = json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        overrides = state.get("enabled") or {}
        for entry in self.models:
            if entry.id in overrides:
                entry.enabled = bool(overrides[entry.id])

    def _write_state(self) -> None:
        if self.state_path is None:
            return
        state = {"enabled": {entry.id: entry.enabled for entry in self.models}}
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        self.state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")

    def get(self, model_id: str) -> ModelEntry | None:
        for entry in self.models:
            if entry.id == model_id:
                return entry
        return None

    def set_enabled(self, model_id: str, enabled: bool) -> ModelEntry:
        entry = self.get(model_id)
        if entry is None:
            raise KeyError(model_id)
        if enabled and sum(1 for item in self.models if item.enabled and item.id != model_id) >= MAX_ENABLED_MODELS:
            raise RegistryError(f"cannot enable more than {MAX_ENABLED_MODELS} models")
        entry.enabled = enabled
        self._write_state()
        return entry

    def endpoint(self) -> str:
        return str(self.runtime.get("endpoint") or "http://127.0.0.1:11434")

    def probe_timeout(self) -> float:
        return float(self.runtime.get("probe_timeout_seconds") or 2.0)

    def limit(self, key: str, default: Any) -> Any:
        value = self.limits.get(key)
        return default if value is None else value
