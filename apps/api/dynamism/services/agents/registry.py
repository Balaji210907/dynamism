"""Agent and skill registries, lifecycle states and deterministic skill resolution.

The YAML files are authoritative. Enable/disable choices are kept in a small state file
beside the workspace data, so the reviewed manifests are never rewritten by the UI.
No file becomes executable just because it exists: an external skill is quarantined,
and a built-in skill needs provenance, licence review, declared tests and an in-process
implementation before it can be active.
"""

from __future__ import annotations

import json
import re
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ...errors import DynamismError, ErrorCode
from .schemas import (
    AgentManifest,
    ManifestError,
    SkillManifest,
    load_agent_manifest,
    load_skill_manifest,
    schema_key,
)
from .tools import ToolRegistry

# Skills with code in this process. A manifest naming any other id cannot be executed.
KNOWN_BUILTIN_SKILLS = {
    "evidence.retrieval",
    "claims.retrieval",
    "source.analysis",
    "content.summarisation",
    "evidence.claim_review",
    "governance.quality_review",
    "citation.attach",
    "deliverable.composition",
}

SKILL_STATES = (
    "DISCOVERED",
    "QUARANTINED",
    "VALIDATING",
    "REGISTERED",
    "ACTIVE",
    "DISABLED",
    "DEPRECATED",
    "REJECTED",
)
SKILL_TRANSITIONS: dict[str, set[str]] = {
    "DISCOVERED": {"VALIDATING", "QUARANTINED", "REJECTED"},
    "VALIDATING": {"REGISTERED", "QUARANTINED", "REJECTED"},
    "QUARANTINED": {"VALIDATING", "REJECTED"},
    "REGISTERED": {"ACTIVE", "DISABLED", "REJECTED"},
    "ACTIVE": {"DISABLED", "DEPRECATED"},
    "DISABLED": {"ACTIVE", "DEPRECATED"},
    "DEPRECATED": {"DISABLED"},
    "REJECTED": set(),
}
EXECUTION_STATES = (
    "VALIDATING",
    "QUEUED",
    "RUNNING",
    "SUCCEEDED",
    "PARTIAL",
    "FAILED",
    "CANCELLED",
    "BLOCKED",
)
EXECUTION_TRANSITIONS: dict[str, set[str]] = {
    "VALIDATING": {"QUEUED", "RUNNING", "BLOCKED", "FAILED", "CANCELLED"},
    "QUEUED": {"RUNNING", "BLOCKED", "CANCELLED"},
    "RUNNING": {"SUCCEEDED", "PARTIAL", "FAILED", "BLOCKED", "CANCELLED"},
    "SUCCEEDED": set(),
    "PARTIAL": set(),
    "FAILED": set(),
    "CANCELLED": set(),
    "BLOCKED": set(),
}
AGENT_STATES = ("REGISTERED", "DISABLED", "READY", "DEPRECATED")


class RegistryError(ValueError):
    pass


def _compatibility(manifest: AgentManifest, skill: SkillManifest) -> tuple[bool, str]:
    if "*" not in skill.compatible_agents and manifest.id not in skill.compatible_agents:
        return False, f"Skill {skill.id} does not list agent {manifest.id} as compatible."
    missing_tools = sorted(set(skill.permissions.tool_allowlist) - set(manifest.tools))
    if missing_tools:
        return False, f"Skill {skill.id} needs tools the agent does not allow: {', '.join(missing_tools)}."
    if (
        skill.implementation == "model_assisted"
        and skill.requires.capabilities[0] != manifest.model_requirements.capability
    ):
        return False, (
            f"Skill {skill.id} needs {skill.requires.capabilities[0]}, "
            f"but the agent requests {manifest.model_requirements.capability}."
        )
    return True, "Compatible."


def allowed_skill_transition(current: str, target: str) -> bool:
    return target in SKILL_TRANSITIONS.get(current, set())


def allowed_execution_transition(current: str, target: str) -> bool:
    return target in EXECUTION_TRANSITIONS.get(current, set())


def _normalise_key(value: str) -> str:
    return re.sub(r"\s+", ".", value.strip().casefold())


@dataclass(frozen=True)
class LoadedSkill:
    manifest: SkillManifest
    instructions: str
    base_state: str
    path: str


@dataclass(frozen=True)
class LoadedAgent:
    manifest: AgentManifest
    instructions: str
    integrity: str
    path: str


def _read_state(path: Path) -> dict[str, dict[str, str]]:
    if not path.is_file():
        return {"skills": {}, "agents": {}}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RegistryError(f"agent state file is unreadable: {exc}") from exc
    return {
        "skills": dict(raw.get("skills") or {}),
        "agents": dict(raw.get("agents") or {}),
    }


def _write_state(path: Path, state: dict[str, dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(state, indent=2, sort_keys=True), encoding="utf-8")
    temporary.replace(path)


def _base_skill_state(manifest: SkillManifest) -> str:
    if manifest.status == "deprecated":
        return "DEPRECATED"
    if manifest.provenance.approval_status == "rejected" or manifest.provenance.licence_review == "rejected":
        return "REJECTED"
    # No external package can be sandboxed here, so an external skill never activates.
    if manifest.origin != "builtin":
        return "QUARANTINED"
    if manifest.provenance.approval_status != "approved" or manifest.provenance.licence_review != "done":
        return "QUARANTINED"
    if manifest.id not in KNOWN_BUILTIN_SKILLS:
        return "QUARANTINED"
    if not manifest.tests:
        return "REGISTERED"
    return "ACTIVE"


class SkillRegistry:
    def __init__(
        self,
        skills: dict[str, LoadedSkill],
        *,
        lookup: dict[str, str],
        state_path: Path,
    ) -> None:
        self._skills = skills
        self._lookup = lookup
        self._state_path = state_path
        self._lock = threading.RLock()
        self._state = _read_state(state_path)

    def all(self) -> list[LoadedSkill]:
        return [self._skills[key] for key in sorted(self._skills)]

    def get(self, skill_id: str) -> LoadedSkill | None:
        return self._skills.get(skill_id)

    def lookup_mention(self, token: str) -> LoadedSkill | None:
        skill_id = self._lookup.get(_normalise_key(token))
        return self._skills.get(skill_id) if skill_id else None

    def state(self, skill_id: str) -> str:
        loaded = self._skills.get(skill_id)
        if loaded is None:
            return "REJECTED"
        base = loaded.base_state
        if base == "ACTIVE" and self._state["skills"].get(skill_id) == "disabled":
            return "DISABLED"
        if base == "DISABLED" and self._state["skills"].get(skill_id) == "enabled":
            return "ACTIVE"
        return base

    def state_reason(self, skill_id: str) -> str:
        loaded = self._skills.get(skill_id)
        if loaded is None:
            return "The skill is not registered."
        base = loaded.base_state
        if base == "QUARANTINED":
            if loaded.manifest.origin != "builtin":
                return "Quarantined: external skills need review and a sandbox before activation."
            return "Quarantined: provenance, licence review or implementation is missing."
        if base == "REJECTED":
            return "Rejected: approval or licence review was refused."
        if base == "REGISTERED":
            return "Registered: no validation tests are declared, so it cannot become active."
        if base == "DEPRECATED":
            return "Deprecated: it can no longer be enabled."
        if self.state(skill_id) == "DISABLED":
            return "Disabled by the user."
        return "Active and validated."

    def set_enabled(self, skill_id: str, enabled: bool) -> str:
        loaded = self._skills.get(skill_id)
        if loaded is None:
            raise DynamismError(ErrorCode.NOT_FOUND, 404, "Skill not found", "No such skill.")
        with self._lock:
            current = self.state(skill_id)
            target = "ACTIVE" if enabled else "DISABLED"
            if current == target:
                return current
            if current == "DISABLED" and enabled or current == "ACTIVE" and not enabled:
                pass
            else:
                raise DynamismError(
                    ErrorCode.SKILL_DISABLED,
                    409,
                    "Skill state cannot change",
                    self.state_reason(skill_id),
                )
            self._state["skills"][skill_id] = "enabled" if enabled else "disabled"
            _write_state(self._state_path, self._state)
            return self.state(skill_id)

    def to_dict(self, loaded: LoadedSkill, *, usage: dict[str, Any] | None = None) -> dict[str, Any]:
        manifest = loaded.manifest
        state = self.state(manifest.id)
        return {
            "id": manifest.id,
            "name": manifest.name,
            "version": manifest.version,
            "description": manifest.description,
            "category": manifest.category,
            "origin": manifest.origin,
            "maintainer": manifest.maintainer,
            "licence": manifest.licence,
            "implementation": manifest.implementation,
            "status": state,
            "state_reason": self.state_reason(manifest.id),
            "enabled": state == "ACTIVE",
            "purpose": manifest.purpose,
            "operations": manifest.operations,
            "capabilities": manifest.capabilities,
            "compatible_agents": manifest.compatible_agents,
            "aliases": manifest.aliases,
            "input_schema": manifest.input_schema,
            "output_schema": manifest.output_schema,
            "requires": manifest.requires.model_dump(),
            "permissions": manifest.permissions.model_dump(),
            "limits": manifest.limits.model_dump(),
            "behaviour": manifest.behaviour,
            "failure_behaviour": manifest.failure_behaviour,
            "activation": manifest.activation.model_dump(),
            "skills_conflicts": manifest.skills_conflicts,
            "provenance": manifest.provenance.model_dump(),
            "tests": manifest.tests,
            "validation": {
                "manifest": "valid",
                "lifecycle": state,
                "declared_tests": len(manifest.tests),
                "test_status": "declared" if manifest.tests else "none",
                "implementation_available": manifest.id in KNOWN_BUILTIN_SKILLS,
            },
            "usage": usage or {"executions": 0},
        }


class AgentRegistry:
    def __init__(
        self,
        agents: dict[str, LoadedAgent],
        skills: SkillRegistry,
        tools: ToolRegistry,
        *,
        state_path: Path,
    ) -> None:
        self._agents = agents
        self.skills = skills
        self.tools = tools
        self._state_path = state_path
        self._lock = threading.RLock()
        self._state = _read_state(state_path)

    def all(self) -> list[LoadedAgent]:
        return [self._agents[key] for key in sorted(self._agents)]

    def get(self, agent_id: str) -> LoadedAgent | None:
        return self._agents.get(agent_id)

    def state(self, agent_id: str) -> str:
        loaded = self._agents.get(agent_id)
        if loaded is None:
            return "REGISTERED"
        if self._state["agents"].get(agent_id) == "disabled" or loaded.manifest.status == "disabled":
            return "DISABLED"
        if loaded.manifest.status == "deprecated":
            return "DEPRECATED"
        required = loaded.manifest.skills.required
        if all(self.skills.state(skill_id) == "ACTIVE" for skill_id in required):
            return "READY"
        return "REGISTERED"

    def set_enabled(self, agent_id: str, enabled: bool) -> str:
        loaded = self._agents.get(agent_id)
        if loaded is None:
            raise DynamismError(ErrorCode.NOT_FOUND, 404, "Agent not found", "No such agent.")
        if loaded.manifest.status == "deprecated":
            raise DynamismError(
                ErrorCode.CONFLICT, 409, "Agent cannot change state", "A deprecated agent stays deprecated."
            )
        with self._lock:
            if not enabled:
                self._state["agents"][agent_id] = "disabled"
            else:
                self._state["agents"].pop(agent_id, None)
            _write_state(self._state_path, self._state)
        return self.state(agent_id)

    def can_execute(self, agent_id: str) -> bool:
        return self.state(agent_id) == "READY"

    def compatible(self, manifest: AgentManifest, skill: SkillManifest) -> tuple[bool, str]:
        return _compatibility(manifest, skill)

    # -- resolution -------------------------------------------------------------
    def parse_mentions(self, instruction: str) -> list[str]:
        tokens: list[str] = []
        for match in re.finditer(r"(?<![\w])@([A-Za-z0-9_.-]+)(\([^)]*\))?", instruction or ""):
            token = match.group(1).rstrip(".-")
            if match.group(2):
                raise DynamismError(
                    ErrorCode.VALIDATION_FAILED,
                    422,
                    "Skill arguments are not supported",
                    f"Skill mention @{token} uses arguments. Version 1 binds skills without arguments.",
                )
            if token and token.casefold() not in {item.casefold() for item in tokens}:
                tokens.append(token)
        if len(tokens) > 8:
            raise DynamismError(
                ErrorCode.VALIDATION_FAILED,
                422,
                "Too many explicit skills",
                "At most 8 @skill mentions are allowed in one request.",
            )
        return tokens

    def _resolve_one(self, token: str, manifest: AgentManifest) -> LoadedSkill:
        loaded = self.skills.lookup_mention(token)
        if loaded is None:
            raise DynamismError(
                ErrorCode.SKILL_NOT_FOUND,
                422,
                "Skill not found",
                f"Unknown skill mention @{token}. Open the Skills Library for registered skills.",
            )
        state = self.skills.state(loaded.manifest.id)
        if state != "ACTIVE":
            raise self._skill_state_error(loaded, state)
        ok, reason = self.compatible(manifest, loaded.manifest)
        if not ok:
            raise DynamismError(ErrorCode.SKILL_INCOMPATIBLE, 422, "Skill is not compatible", reason)
        return loaded

    @staticmethod
    def _skill_state_error(loaded: LoadedSkill, state: str) -> DynamismError:
        manifest = loaded.manifest
        if state == "DISABLED":
            detail = f"{manifest.name} is disabled. Enable it in the Skills Library."
        elif state == "DEPRECATED":
            detail = f"{manifest.name} is deprecated and cannot execute."
        elif state == "QUARANTINED":
            detail = f"{manifest.name} is quarantined and cannot execute."
        else:
            detail = f"{manifest.name} is {state.lower()} and cannot execute."
        return DynamismError(ErrorCode.SKILL_DISABLED, 409, "Skill cannot execute", detail)

    def suggest_skills(
        self,
        manifest: AgentManifest,
        instruction: str,
        *,
        exclude: set[str] | None = None,
        selected: set[str] | None = None,
    ) -> list[dict[str, Any]]:
        """Deterministic keyword suggestions with one reason each. Never model-based."""
        text = (instruction or "").casefold()
        excluded = exclude or set()
        already = selected or set()
        suggestions: list[dict[str, Any]] = []
        for skill_id in manifest.skills.optional:
            loaded = self.skills.get(skill_id)
            if loaded is None or skill_id in excluded or skill_id in already:
                continue
            if self.skills.state(skill_id) != "ACTIVE":
                continue
            ok, _ = self.compatible(manifest, loaded.manifest)
            if not ok or not loaded.manifest.activation.auto_detect:
                continue
            hits = [kw for kw in loaded.manifest.activation.keywords if kw.casefold() in text]
            if not hits:
                continue
            suggestions.append(
                {
                    "skill_id": skill_id,
                    "name": loaded.manifest.name,
                    "version": loaded.manifest.version,
                    "reason": f"Matches the instruction keyword '{hits[0]}'.",
                    "matched_keywords": hits[:5],
                    "confidence": "strong" if len(hits) >= 2 else "possible",
                    "state": "suggested",
                }
            )
        order = {skill_id: index for index, skill_id in enumerate(manifest.skills.optional)}
        suggestions.sort(key=lambda item: (-len(item["matched_keywords"]), order.get(item["skill_id"], 99)))
        return suggestions[:5]

    def resolve_skills(
        self,
        manifest: AgentManifest,
        instruction: str,
        *,
        manual_skills: list[str] | None = None,
        auto_add: bool = False,
        exclude_skills: list[str] | None = None,
    ) -> dict[str, Any]:
        warnings: list[str] = []
        explicit_tokens = self.parse_mentions(instruction)
        excluded = {item for item in (exclude_skills or []) if item}
        selected: dict[str, dict[str, Any]] = {}
        explicit_ids: list[str] = []

        for token in explicit_tokens:
            loaded = self._resolve_one(token, manifest)
            if loaded.manifest.id not in selected:
                selected[loaded.manifest.id] = {
                    "id": loaded.manifest.id,
                    "version": loaded.manifest.version,
                    "activation": "EXPLICIT",
                    "reason": f"Explicit mention @{token}.",
                }
                explicit_ids.append(loaded.manifest.id)

        # Skills required by the agent contract are always part of the run. If the user
        # named one explicitly, the EXPLICIT activation is kept.
        for skill_id in manifest.skills.required:
            if skill_id in selected:
                continue
            loaded = self.skills.get(skill_id)
            if loaded is None:  # pragma: no cover - registry load guarantees it
                raise DynamismError(ErrorCode.SKILL_NOT_FOUND, 422, "Skill not found", skill_id)
            state = self.skills.state(skill_id)
            if state != "ACTIVE":
                raise self._skill_state_error(loaded, state)
            ok, reason = self.compatible(manifest, loaded.manifest)
            if not ok:
                raise DynamismError(ErrorCode.SKILL_INCOMPATIBLE, 422, "Skill is not compatible", reason)
            selected[skill_id] = {
                "id": skill_id,
                "version": loaded.manifest.version,
                "activation": "REQUIRED",
                "reason": "Required by the agent contract.",
            }

        # Two explicit choices that conflict are an error, never a silent pick.
        for skill_id in explicit_ids:
            loaded = self.skills.get(skill_id)
            assert loaded is not None
            for other in loaded.manifest.skills_conflicts:
                if other in explicit_ids and other != skill_id:
                    raise DynamismError(
                        ErrorCode.SKILL_CONFLICT,
                        409,
                        "Conflicting explicit skills",
                        f"Skills {skill_id} and {other} conflict. Choose one explicitly.",
                    )

        manual_ids: list[str] = []
        for skill_id in manual_skills or []:
            loaded = self.skills.get(skill_id)
            if loaded is None:
                raise DynamismError(
                    ErrorCode.SKILL_NOT_FOUND, 422, "Skill not found", f"Unknown skill {skill_id!r}."
                )
            if skill_id in selected:
                continue
            state = self.skills.state(skill_id)
            if state != "ACTIVE":
                raise self._skill_state_error(loaded, state)
            ok, reason = self.compatible(manifest, loaded.manifest)
            if not ok:
                raise DynamismError(ErrorCode.SKILL_INCOMPATIBLE, 422, "Skill is not compatible", reason)
            conflicts_with_selected = [
                item
                for item in loaded.manifest.skills_conflicts
                if item in selected or item in manual_ids
            ]
            if any(item in explicit_ids for item in conflicts_with_selected):
                warnings.append(f"SKILL_SUPPRESSED_BY_EXPLICIT:{skill_id}")
                continue
            if conflicts_with_selected:
                raise DynamismError(
                    ErrorCode.SKILL_CONFLICT,
                    409,
                    "Conflicting skills",
                    f"Skills {skill_id} and {conflicts_with_selected[0]} conflict. Choose one.",
                )
            selected[skill_id] = {
                "id": skill_id,
                "version": loaded.manifest.version,
                "activation": "MANUAL",
                "reason": "Selected by the user.",
            }
            manual_ids.append(skill_id)

        suggestions = self.suggest_skills(
            manifest, instruction, exclude=excluded | set(selected), selected=set(selected)
        )
        activated_auto: set[str] = set()
        if auto_add:
            for suggestion in suggestions:
                skill_id = suggestion["skill_id"]
                if skill_id in excluded or skill_id in selected:
                    continue
                loaded = self.skills.get(skill_id)
                if loaded is None or self.skills.state(skill_id) != "ACTIVE":
                    continue
                ok, _ = self.compatible(manifest, loaded.manifest)
                if not ok:
                    continue
                conflicts = [item for item in loaded.manifest.skills_conflicts if item in selected]
                if conflicts:
                    warnings.append(f"AUTO_SKILL_SKIPPED_CONFLICT:{skill_id}")
                    continue
                selected[skill_id] = {
                    "id": skill_id,
                    "version": loaded.manifest.version,
                    "activation": "AUTO",
                    "reason": suggestion["reason"],
                }
                activated_auto.add(skill_id)

        # Required skill dependencies are added as a deterministic closure.
        changed = True
        while changed:
            changed = False
            for skill_id in list(selected):
                loaded = self.skills.get(skill_id)
                assert loaded is not None
                for dependency_id in loaded.manifest.requires.skills:
                    if dependency_id in selected:
                        continue
                    dependency = self.skills.get(dependency_id)
                    if dependency is None:
                        raise DynamismError(
                            ErrorCode.SKILL_INCOMPATIBLE,
                            422,
                            "Skill dependency missing",
                            f"Skill {skill_id} requires unregistered skill {dependency_id}.",
                        )
                    state = self.skills.state(dependency_id)
                    if state != "ACTIVE":
                        raise self._skill_state_error(dependency, state)
                    ok, reason = self.compatible(manifest, dependency.manifest)
                    if not ok:
                        raise DynamismError(ErrorCode.SKILL_INCOMPATIBLE, 422, "Skill is not compatible", reason)
                    selected[dependency_id] = {
                        "id": dependency_id,
                        "version": dependency.manifest.version,
                        "activation": "REQUIRED",
                        "reason": f"Required by {skill_id}.",
                        "required_by": skill_id,
                    }
                    changed = True

        # Required skills cannot be absent or disabled.
        for skill_id in manifest.skills.required:
            if skill_id not in selected:
                loaded = self.skills.get(skill_id)
                if loaded is None:  # pragma: no cover - registry load guarantees it
                    raise DynamismError(ErrorCode.SKILL_NOT_FOUND, 422, "Skill not found", skill_id)
                raise self._skill_state_error(loaded, self.skills.state(skill_id))
            loaded = self.skills.get(skill_id)
            assert loaded is not None
            ok, reason = self.compatible(manifest, loaded.manifest)
            if not ok:
                raise DynamismError(ErrorCode.SKILL_INCOMPATIBLE, 422, "Skill is not compatible", reason)

        # Skill limits are clamped to the agent budget; a request above it is warned.
        for item in selected.values():
            loaded = self.skills.get(item["id"])
            assert loaded is not None
            limits = loaded.manifest.limits
            if limits.max_total_tokens > manifest.limits.max_total_tokens:
                warnings.append(f"SKILL_LIMIT_CLAMPED:{item['id']}:max_total_tokens")
            if limits.max_wall_clock_s > manifest.limits.max_wall_clock_s:
                warnings.append(f"SKILL_LIMIT_CLAMPED:{item['id']}:max_wall_clock_s")
            if limits.max_tool_calls > manifest.limits.max_tool_calls:
                warnings.append(f"SKILL_LIMIT_CLAMPED:{item['id']}:max_tool_calls")

        unavailable_optional = []
        for skill_id in manifest.skills.optional:
            loaded = self.skills.get(skill_id)
            state = self.skills.state(skill_id)
            if loaded is None or state != "ACTIVE":
                unavailable_optional.append({"skill_id": skill_id, "state": state})

        return {
            "skills": list(selected.values()),
            "suggestions": suggestions,
            "auto_added": sorted(activated_auto),
            "suppressed": sorted(excluded & set(manifest.skills.optional)),
            "unavailable_optional": unavailable_optional,
            "warnings": warnings,
        }

    def to_dict(self, loaded: LoadedAgent) -> dict[str, Any]:
        manifest = loaded.manifest
        state = self.state(manifest.id)
        return {
            "id": manifest.id,
            "name": manifest.name,
            "version": manifest.version,
            "family": manifest.family,
            "status": manifest.status,
            "state": state,
            "can_execute": state == "READY",
            "maintainer": manifest.maintainer,
            "purpose": manifest.purpose,
            "use_cases": manifest.use_cases,
            "task_categories": manifest.task_categories,
            "limitations": manifest.limitations,
            "expected_outputs": manifest.expected_outputs,
            "model_requirements": manifest.model_requirements.model_dump(),
            "input_schema": manifest.input_schema,
            "output_schema": manifest.output_schema,
            "skills": manifest.skills.model_dump(),
            "tools": manifest.tools,
            "context_permissions": manifest.context_permissions.model_dump(),
            "limits": manifest.limits.model_dump(),
            "governance": manifest.governance.model_dump(),
            "quality": manifest.quality.model_dump(),
            "error_handling": manifest.error_handling.model_dump(),
            "tests": manifest.tests,
            "evaluation": manifest.evaluation,
            "integrity": loaded.integrity,
        }


def _load_skill_folder(skills_dir: Path) -> tuple[dict[str, LoadedSkill], dict[str, str]]:
    if not skills_dir.is_dir():
        raise RegistryError(f"skills directory is missing: {skills_dir}")
    paths = sorted(skills_dir.glob("*/skill.yaml")) + sorted(skills_dir.glob("*.yaml"))
    if not paths:
        raise RegistryError(f"no skill manifests found in {skills_dir}")
    skills: dict[str, LoadedSkill] = {}
    lookup: dict[str, str] = {}

    def add_key(key: str, skill_id: str) -> None:
        normalised = _normalise_key(key)
        if not normalised:
            return
        existing = lookup.get(normalised)
        if existing is not None and existing != skill_id:
            raise RegistryError(f"duplicate skill alias or id {key!r}: {existing} and {skill_id}")
        lookup[normalised] = skill_id

    for path in paths:
        try:
            manifest, instructions = load_skill_manifest(path)
        except ManifestError as exc:
            raise RegistryError(f"{path}: {exc.field}: {exc.message}") from exc
        if manifest.id in skills:
            raise RegistryError(f"duplicate skill id {manifest.id}")
        skills[manifest.id] = LoadedSkill(
            manifest=manifest,
            instructions=instructions,
            base_state=_base_skill_state(manifest),
            path=str(path.relative_to(skills_dir.parent)),
        )
        add_key(manifest.id, manifest.id)
        add_key(manifest.name, manifest.id)
        add_key(manifest.name.replace("-", " "), manifest.id)
        for alias in manifest.aliases:
            add_key(alias, manifest.id)

    # Skill dependency references and cycles are checked at registry load.
    for skill in skills.values():
        for dependency in skill.manifest.requires.skills:
            if dependency not in skills:
                raise RegistryError(f"{skill.manifest.id}: required skill {dependency} is not registered")
        for conflict in skill.manifest.skills_conflicts:
            if conflict not in skills:
                raise RegistryError(f"{skill.manifest.id}: conflicting skill {conflict} is not registered")

    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(skill_id: str, trail: list[str]) -> None:
        if skill_id in visiting:
            cycle = " -> ".join([*trail, skill_id])
            raise RegistryError(f"skill dependency cycle: {cycle}")
        if skill_id in visited:
            return
        visiting.add(skill_id)
        for dependency in skills[skill_id].manifest.requires.skills:
            visit(dependency, [*trail, skill_id])
        visiting.remove(skill_id)
        visited.add(skill_id)

    for skill_id in sorted(skills):
        visit(skill_id, [])
    return skills, lookup


def _load_agents_folder(agents_dir: Path) -> dict[str, LoadedAgent]:
    if not agents_dir.is_dir():
        raise RegistryError(f"agents directory is missing: {agents_dir}")
    paths = sorted(agents_dir.glob("*.yaml"))
    if not paths:
        raise RegistryError(f"no agent manifests found in {agents_dir}")
    agents: dict[str, LoadedAgent] = {}
    for path in paths:
        try:
            manifest, instructions, integrity = load_agent_manifest(path)
        except ManifestError as exc:
            raise RegistryError(f"{path}: {exc.field}: {exc.message}") from exc
        if manifest.id in agents:
            raise RegistryError(f"duplicate agent id {manifest.id}")
        agents[manifest.id] = LoadedAgent(
            manifest=manifest,
            instructions=instructions,
            integrity=integrity,
            path=str(path.relative_to(agents_dir.parent)),
        )
    return agents


def _bind_agents(
    agents: dict[str, LoadedAgent],
    skills: SkillRegistry,
    tools: ToolRegistry,
) -> None:
    for loaded in agents.values():
        manifest = loaded.manifest
        missing_tools = [tool_id for tool_id in manifest.tools if tools.get(tool_id) is None]
        if missing_tools:
            raise RegistryError(f"{manifest.id}: unknown tools {missing_tools}")
        all_skills = {*manifest.skills.required, *manifest.skills.optional}
        for skill_id in sorted(all_skills):
            if skills.get(skill_id) is None:
                raise RegistryError(f"{manifest.id}: skill {skill_id} is not registered")
        model_skills: list[LoadedSkill] = []
        for skill_id in manifest.skills.required:
            loaded_skill = skills.get(skill_id)
            assert loaded_skill is not None
            ok, reason = _compatibility(manifest, loaded_skill.manifest)
            if not ok:
                raise RegistryError(f"{manifest.id}: {reason}")
            skill = loaded_skill.manifest
            missing_tool = [tool_id for tool_id in skill.permissions.tool_allowlist if tool_id not in manifest.tools]
            if missing_tool:
                raise RegistryError(
                    f"{manifest.id}: required skill {skill.id} needs tools outside the agent allowlist"
                )
            if skill.implementation == "model_assisted":
                model_skills.append(loaded_skill)
                if skill.requires.capabilities[0] != manifest.model_requirements.capability:
                    raise RegistryError(
                        f"{manifest.id}: model skill capability does not match the agent contract"
                    )
        if len(model_skills) != 1:
            raise RegistryError(
                f"{manifest.id}: an agent declares exactly one required model-assisted skill"
            )
        model_skill = model_skills[0].manifest
        if schema_key(model_skill.output_schema) != schema_key(manifest.output_schema):
            raise RegistryError(
                f"{manifest.id}: output schema must match the model skill output schema"
            )
        # Optional skills must also be structurally usable if selected later.
        for skill_id in manifest.skills.optional:
            loaded_skill = skills.get(skill_id)
            assert loaded_skill is not None
            if loaded_skill.manifest.implementation == "model_assisted":
                raise RegistryError(
                    f"{manifest.id}: optional model-assisted skill {skill_id} is not supported in Phase 07"
                )




def load_agent_registry(
    agents_dir: Path,
    skills_dir: Path,
    *,
    state_path: Path,
    tools: ToolRegistry | None = None,
) -> AgentRegistry:
    tool_registry = tools or ToolRegistry()
    skills, lookup = _load_skill_folder(skills_dir)
    skill_registry = SkillRegistry(skills, lookup=lookup, state_path=state_path)
    agents = _load_agents_folder(agents_dir)
    _bind_agents(agents, skill_registry, tool_registry)
    return AgentRegistry(agents, skill_registry, tool_registry, state_path=state_path)
