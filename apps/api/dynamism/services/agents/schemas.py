"""Phase 07 manifest contracts and strict schema checks.

Agent and skill manifests are declarative YAML. They are validated before registration:
unknown fields are rejected, versions are semver, unsafe permissions are refused, and
input/output schemas must use the small JSON Schema subset the runtime enforces.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from services.model_gateway.schemas import SchemaError, validate_against_schema

SEMVER = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-[0-9A-Za-z.-]+)?$")
IDENTIFIER = re.compile(r"^[a-z][a-z0-9_]*(?:\.[a-z0-9_]+)+$")
MAX_INSTRUCTIONS_CHARS = 100_000
MAX_INSTRUCTIONS_FILE_CHARS = 40_000
CLASSIFICATIONS = ("PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED")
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
}
SKILL_IMPLEMENTATIONS = ("deterministic", "model_assisted", "declarative")
FACTUAL_KINDS = {"direct_observation", "source_derived_claim"}

_SCHEMA_KEYS = {
    "type",
    "properties",
    "required",
    "additionalProperties",
    "items",
    "enum",
    "description",
    "title",
    "maxLength",
    "minLength",
    "maxItems",
    "minItems",
    "minimum",
    "maximum",
}
_SCHEMA_TYPES = {"object", "array", "string", "number", "integer", "boolean", "null"}


class ManifestError(ValueError):
    """A manifest failed validation. `field` names the offending part."""

    def __init__(self, message: str, *, field: str = "manifest") -> None:
        super().__init__(message)
        self.field = field
        self.message = message


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _id(value: str, field: str) -> str:
    if not IDENTIFIER.fullmatch(value):
        raise ValueError(f"{field} must be a lowercase dotted identifier")
    return value


def _semver(value: str, field: str = "version") -> str:
    if not SEMVER.fullmatch(value):
        raise ValueError(f"{field} must be semver, for example 1.0.0")
    return value


def check_schema(schema: Any, *, path: str = "$") -> None:
    """Refuse malformed or unsupported JSON Schema before a manifest is registered."""
    if not isinstance(schema, dict):
        raise ManifestError(f"{path}: schema must be an object", field=path)
    unknown = set(schema) - _SCHEMA_KEYS
    if unknown:
        raise ManifestError(f"{path}: unsupported schema keywords {sorted(unknown)}", field=path)
    expected = schema.get("type")
    if expected is not None:
        values = expected if isinstance(expected, list) else [expected]
        if not values or any(item not in _SCHEMA_TYPES for item in values):
            raise ManifestError(f"{path}: invalid schema type {expected!r}", field=path)
    properties = schema.get("properties")
    if properties is not None:
        if not isinstance(properties, dict):
            raise ManifestError(f"{path}.properties must be an object", field=f"{path}.properties")
        for key, child in properties.items():
            check_schema(child, path=f"{path}.{key}")
    required = schema.get("required")
    if required is not None and (
        not isinstance(required, list) or any(not isinstance(item, str) for item in required)
    ):
        raise ManifestError(f"{path}.required must be a list of names", field=f"{path}.required")
    if "additionalProperties" in schema and not isinstance(schema["additionalProperties"], bool):
        raise ManifestError(
            f"{path}.additionalProperties must be true or false", field=f"{path}.additionalProperties"
        )
    if "items" in schema:
        check_schema(schema["items"], path=f"{path}.items")
    if "enum" in schema and (not isinstance(schema["enum"], list) or not schema["enum"]):
        raise ManifestError(f"{path}.enum must be a non-empty list", field=f"{path}.enum")


def strict_validate(payload: Any, schema: dict[str, Any]) -> None:
    """Validate a value with the shared gateway validator and convert its error."""
    try:
        validate_against_schema(payload, schema)
    except SchemaError as exc:
        raise ManifestError(str(exc), field="value") from exc


class ModelRequirements(StrictModel):
    capability: str
    min_context_tokens: int = Field(default=2048, ge=256, le=131_072)
    temperature: float = Field(default=0.1, ge=0.0, le=1.0)
    max_output_tokens: int = Field(default=768, ge=64, le=8192)


class AgentSkillRefs(StrictModel):
    required: list[str] = Field(min_length=1, max_length=12)
    optional: list[str] = Field(default_factory=list, max_length=12)
    failure_policy: Literal["fail", "skip_optional"] = "fail"


class ContextPermissions(StrictModel):
    allowed_classifications: list[Literal["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"]] = Field(
        min_length=1, max_length=4
    )
    max_evidence_items: int = Field(default=10, ge=1, le=200)
    max_context_chars: int = Field(default=12000, ge=1000, le=100_000)
    include_claims: bool = False
    allow_full_source_text: Literal[False] = False


class AgentLimits(StrictModel):
    max_steps: int = Field(default=4, ge=1, le=20)
    max_model_calls: int = Field(default=2, ge=1, le=8)
    max_total_tokens: int = Field(default=12000, ge=512, le=131_072)
    max_wall_clock_s: int = Field(default=120, ge=1, le=900)
    max_tool_calls: int = Field(default=4, ge=1, le=50)


class AgentGovernance(StrictModel):
    required_permissions: list[str] = Field(default_factory=lambda: ["agent:run"], min_length=1, max_length=8)
    project_access: Literal["current_project"] = "current_project"
    sensitive_data: Literal["no_external_transfer"] = "no_external_transfer"
    human_approval_required: bool = False


class AgentQuality(StrictModel):
    output_validation: Literal["json_schema_strict"] = "json_schema_strict"
    require_citations: bool = True
    criteria: list[str] = Field(min_length=1, max_length=20)


class AgentErrorHandling(StrictModel):
    on_model_error: Literal["retry_once_then_fail"] = "retry_once_then_fail"
    on_schema_error: Literal["repair_once_then_fail"] = "repair_once_then_fail"
    on_missing_evidence: Literal["return_with_gaps", "fail"] = "return_with_gaps"


class AgentManifest(StrictModel):
    schema_version: Literal[1] = 1
    id: str
    name: str = Field(min_length=2, max_length=120)
    version: str
    family: Literal["intelligence", "content", "governance"]
    status: Literal["active", "disabled", "deprecated"] = "active"
    maintainer: str = Field(min_length=2, max_length=120)
    purpose: str = Field(min_length=10, max_length=2000)
    use_cases: list[str] = Field(min_length=1, max_length=12)
    task_categories: list[str] = Field(min_length=1, max_length=12)
    limitations: list[str] = Field(min_length=1, max_length=12)
    expected_outputs: list[str] = Field(min_length=1, max_length=12)
    instructions_file: str
    model_requirements: ModelRequirements
    input_schema: dict[str, Any]
    output_schema: dict[str, Any]
    skills: AgentSkillRefs
    tools: list[str] = Field(min_length=1, max_length=12)
    context_permissions: ContextPermissions
    limits: AgentLimits
    governance: AgentGovernance
    quality: AgentQuality
    error_handling: AgentErrorHandling = AgentErrorHandling()
    tests: list[str] = Field(min_length=1, max_length=20)
    evaluation: list[str] = Field(min_length=1, max_length=12)

    # Loaded by the registry; excluded from the manifest model itself.
    model_config = ConfigDict(extra="forbid")

    def validate_manifest(self, base_dir: Path) -> AgentManifest:
        try:
            _id(self.id, "id")
            _semver(self.version)
        except ValueError as exc:
            raise ManifestError(str(exc), field="id" if "id" in str(exc) else "version") from exc
        if len(set(self.skills.required)) != len(self.skills.required):
            raise ManifestError("required skills must not repeat", field="skills.required")
        if set(self.skills.required) & set(self.skills.optional):
            raise ManifestError("a skill cannot be both required and optional", field="skills")
        if self.model_requirements.capability not in CAPABILITIES:
            raise ManifestError(
                f"unknown router capability {self.model_requirements.capability!r}",
                field="model_requirements.capability",
            )
        if self.model_requirements.capability in {"embeddings", "vision", "asr", "ocr", "reranking"}:
            raise ManifestError(
                "this agent contract needs a text generation capability", field="model_requirements.capability"
            )
        if len(set(self.tools)) != len(self.tools):
            raise ManifestError("tools must not repeat", field="tools")
        check_schema(self.input_schema, path="input_schema")
        check_schema(self.output_schema, path="output_schema")
        if self.output_schema.get("type") != "object":
            raise ManifestError("output_schema must describe an object", field="output_schema")
        if self.output_schema.get("additionalProperties") is not False:
            raise ManifestError(
                "output_schema must set additionalProperties: false", field="output_schema"
            )
        if not self.context_permissions.include_claims and any(item.endswith("claims.list") for item in self.tools):
            raise ManifestError("include_claims is required for the claims tool", field="context_permissions")
        _validate_relative_file(base_dir, self.instructions_file, field="instructions_file")
        return self


def _validate_relative_file(base_dir: Path, name: str, *, field: str) -> Path:
    if not name or Path(name).is_absolute() or ".." in Path(name).parts:
        raise ManifestError("file path must be relative and stay inside the manifest folder", field=field)
    path = (base_dir / name).resolve()
    try:
        path.relative_to(base_dir.resolve())
    except ValueError as exc:
        raise ManifestError("file path escapes the manifest folder", field=field) from exc
    if not path.is_file():
        raise ManifestError(f"referenced file does not exist: {name}", field=field)
    return path


class SkillRequires(StrictModel):
    capabilities: list[str] = Field(default_factory=list, max_length=4)
    tools: list[str] = Field(default_factory=list, max_length=8)
    skills: list[str] = Field(default_factory=list, max_length=8)


class SkillPermissions(StrictModel):
    data_access: list[Literal["evidence", "claims", "source_metadata"]] = Field(min_length=1, max_length=3)
    tool_allowlist: list[str] = Field(default_factory=list, max_length=8)
    write_access: Literal[False] = False
    external_network_access: Literal[False] = False
    filesystem_access: Literal[False] = False
    execution: Literal["in_process"] = "in_process"


class SkillLimits(StrictModel):
    max_calls: int = Field(default=4, ge=1, le=20)
    max_wall_clock_s: int = Field(default=120, ge=1, le=900)
    max_tool_calls: int = Field(default=4, ge=0, le=50)
    max_total_tokens: int = Field(default=12000, ge=512, le=131_072)


class SkillActivation(StrictModel):
    auto_detect: bool = False
    keywords: list[str] = Field(default_factory=list, max_length=30)


class SkillProvenance(StrictModel):
    source: str = Field(min_length=2, max_length=300)
    approval_status: Literal["pending", "approved", "rejected"] = "pending"
    licence_review: Literal["pending", "done", "rejected"] = "pending"


class SkillManifest(StrictModel):
    schema_version: Literal[1] = 1
    id: str
    name: str = Field(min_length=2, max_length=120)
    version: str
    description: str = Field(min_length=10, max_length=2000)
    category: str = Field(min_length=2, max_length=60)
    origin: Literal["builtin", "external"]
    status: Literal["active", "deprecated"] = "active"
    maintainer: str = Field(min_length=2, max_length=120)
    licence: str = Field(min_length=2, max_length=80)
    implementation: Literal["deterministic", "model_assisted", "declarative"]
    purpose: str = Field(min_length=10, max_length=2000)
    operations: list[str] = Field(min_length=1, max_length=12)
    capabilities: list[str] = Field(min_length=1, max_length=12)
    instructions_file: str | None = None
    compatible_agents: list[str] = Field(min_length=1, max_length=20)
    aliases: list[str] = Field(default_factory=list, max_length=12)
    input_schema: dict[str, Any]
    output_schema: dict[str, Any]
    requires: SkillRequires = SkillRequires()
    permissions: SkillPermissions
    limits: SkillLimits = SkillLimits()
    behaviour: str = Field(min_length=10, max_length=2000)
    failure_behaviour: str = Field(min_length=10, max_length=2000)
    activation: SkillActivation = SkillActivation()
    skills_conflicts: list[str] = Field(default_factory=list, max_length=8)
    provenance: SkillProvenance
    tests: list[str] = Field(default_factory=list, max_length=20)

    def validate_manifest(self, base_dir: Path) -> SkillManifest:
        try:
            _id(self.id, "id")
            _semver(self.version)
        except ValueError as exc:
            raise ManifestError(str(exc), field="id" if "id" in str(exc) else "version") from exc
        if not (set(self.requires.tools) <= set(self.permissions.tool_allowlist)):
            raise ManifestError(
                "every required tool must be in permissions.tool_allowlist", field="requires.tools"
            )
        unknown_caps = [cap for cap in self.requires.capabilities if cap not in CAPABILITIES]
        if unknown_caps:
            raise ManifestError(f"unknown capability {unknown_caps[0]!r}", field="requires.capabilities")
        if self.implementation == "model_assisted" and len(self.requires.capabilities) != 1:
            raise ManifestError(
                "a model-assisted skill declares exactly one model capability",
                field="requires.capabilities",
            )
        if self.implementation != "model_assisted" and self.requires.capabilities:
            raise ManifestError(
                "only a model-assisted skill may require model capabilities",
                field="requires.capabilities",
            )
        if self.implementation == "model_assisted" and not self.instructions_file:
            raise ManifestError(
                "a model-assisted skill needs instructions_file", field="instructions_file"
            )
        if self.instructions_file:
            path = _validate_relative_file(base_dir, self.instructions_file, field="instructions_file")
            if path.stat().st_size > MAX_INSTRUCTIONS_FILE_CHARS:
                raise ManifestError("instructions file is too large", field="instructions_file")
        check_schema(self.input_schema, path="input_schema")
        check_schema(self.output_schema, path="output_schema")
        if self.output_schema.get("additionalProperties") is not False:
            raise ManifestError(
                "output_schema must set additionalProperties: false", field="output_schema"
            )
        aliases = [item.lower() for item in self.aliases]
        if len(set(aliases)) != len(aliases):
            raise ManifestError("aliases must not repeat", field="aliases")
        if self.id in self.requires.skills:
            raise ManifestError("a skill cannot require itself", field="requires.skills")
        return self


def read_instructions(base_dir: Path, name: str | None) -> str:
    if not name:
        return ""
    text = (base_dir / name).read_text(encoding="utf-8")
    if len(text) > MAX_INSTRUCTIONS_FILE_CHARS:
        raise ManifestError("instructions file is too large", field="instructions_file")
    return text


def load_yaml(path: Path) -> dict[str, Any]:
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ManifestError(f"manifest file missing: {path.name}", field="file") from exc
    except yaml.YAMLError as exc:
        raise ManifestError(f"invalid YAML: {exc}", field="file") from exc
    if not isinstance(raw, dict):
        raise ManifestError("manifest must be a YAML mapping", field="file")
    return raw


def load_agent_manifest(path: Path) -> tuple[AgentManifest, str, str]:
    raw = load_yaml(path)
    try:
        manifest = AgentManifest.model_validate(raw).validate_manifest(path.parent)
    except ValidationError as exc:
        first = exc.errors()[0]
        field = ".".join(str(part) for part in first.get("loc", ())) or "manifest"
        raise ManifestError(str(first.get("msg")), field=field) from exc
    instructions = read_instructions(path.parent, manifest.instructions_file)
    manifest_hash = hashlib.sha256(
        json.dumps(raw, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()
    instructions_hash = hashlib.sha256(instructions.encode("utf-8")).hexdigest()
    return manifest, instructions, f"{manifest_hash}:{instructions_hash}"


def load_skill_manifest(path: Path) -> tuple[SkillManifest, str]:
    raw = load_yaml(path)
    try:
        manifest = SkillManifest.model_validate(raw).validate_manifest(path.parent)
    except ValidationError as exc:
        first = exc.errors()[0]
        field = ".".join(str(part) for part in first.get("loc", ())) or "manifest"
        raise ManifestError(str(first.get("msg")), field=field) from exc
    instructions = read_instructions(path.parent, manifest.instructions_file)
    return manifest, instructions


def schema_key(schema: dict[str, Any]) -> str:
    return json.dumps(schema, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
