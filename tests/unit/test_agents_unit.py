"""Phase 07 unit tests: manifest validation, registries, lifecycle, tools, resolution."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from dynamism.errors import DynamismError, ErrorCode
from dynamism.paths import agents_dir, skills_dir
from dynamism.services.agents.registry import (
    EXECUTION_TRANSITIONS,
    RegistryError,
    allowed_execution_transition,
    allowed_skill_transition,
    load_agent_registry,
)
from dynamism.services.agents.schemas import (
    ManifestError,
    SkillManifest,
    strict_validate,
)
from dynamism.services.agents.tools import ToolDenied


def _write_yaml(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")


def _copy_skills(tmp_path: Path) -> Path:
    target = tmp_path / "skills"
    shutil.copytree(skills_dir(), target)
    return target


def _manifest_payload(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _agent_payload() -> dict:
    return _manifest_payload(agents_dir() / "research.source_analysis.yaml")


def test_agent_manifest_rejects_unknown_field_and_bad_schema(tmp_path: Path) -> None:
    source = agents_dir() / "research.source_analysis.yaml"
    instructions = tmp_path / "instructions"
    shutil.copytree(agents_dir() / "instructions", instructions)
    from dynamism.services.agents.schemas import load_agent_manifest

    payload = _agent_payload()
    payload["network_access"] = "internet"
    bad = tmp_path / "bad.yaml"
    _write_yaml(bad, payload)
    with pytest.raises(ManifestError) as exc:
        load_agent_manifest(bad)
    assert "Extra inputs are not permitted" in exc.value.message

    payload = _agent_payload()
    payload["output_schema"]["additionalProperties"] = True
    bad.write_text(yaml.safe_dump(payload), encoding="utf-8")
    with pytest.raises(ManifestError) as exc2:
        load_agent_manifest(bad)
    assert exc2.value.field == "output_schema"

    payload = _agent_payload()
    payload["model_requirements"]["capability"] = "cloud_chat"
    bad.write_text(yaml.safe_dump(payload), encoding="utf-8")
    with pytest.raises(ManifestError):
        load_agent_manifest(bad)

    payload = _agent_payload()
    payload["instructions_file"] = "../outside.md"
    bad.write_text(yaml.safe_dump(payload), encoding="utf-8")
    with pytest.raises(ManifestError):
        load_agent_manifest(bad)
    assert source.is_file()


def test_skill_manifest_rejects_network_or_filesystem_permission(tmp_path: Path) -> None:
    source = skills_dir() / "citation-attach" / "skill.yaml"
    payload = _manifest_payload(source)
    for field in ("external_network_access", "filesystem_access", "write_access"):
        broken = _manifest_payload(source)
        broken["permissions"][field] = True
        path = tmp_path / "skill.yaml"
        _write_yaml(path, broken)
        with pytest.raises(ValidationError):
            SkillManifest.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    assert payload["permissions"]["external_network_access"] is False


def test_strict_schema_validator_and_schema_equality() -> None:
    schema = {
        "type": "object",
        "properties": {"a": {"type": "integer"}, "b": {"type": "array", "items": {"type": "string"}}},
        "required": ["a"],
        "additionalProperties": False,
    }
    strict_validate({"a": 1, "b": ["x"]}, schema)
    with pytest.raises(ManifestError):
        strict_validate({"a": "not an integer"}, schema)
    with pytest.raises(ManifestError):
        strict_validate({"a": 1, "extra": 2}, schema)
    with pytest.raises(ManifestError):
        strict_validate({}, schema)
    from dynamism.services.agents.schemas import schema_key

    assert schema_key(schema) == schema_key({**schema, "required": ["a"]})


def test_registry_loads_all_baseline_agents_and_skills(tmp_path: Path) -> None:
    registry = load_agent_registry(agents_dir(), skills_dir(), state_path=tmp_path / "state.json")
    assert [agent.manifest.id for agent in registry.all()] == [
        "content.deliverable_generation",
        "content.summarisation",
        "evidence.analysis",
        "governance.evidence_review",
        "research.source_analysis",
    ]
    assert all(registry.state(agent.manifest.id) == "READY" for agent in registry.all())
    assert len(registry.skills.all()) == 8
    for loaded in registry.skills.all():
        assert registry.skills.state(loaded.manifest.id) == "ACTIVE"
    research = registry.get("research.source_analysis").manifest
    assert registry.compatible(research, registry.skills.get("content.summarisation").manifest)[0] is False
    assert registry.compatible(research, registry.skills.get("evidence.retrieval").manifest)[0] is True


def test_duplicate_alias_is_rejected_at_load(tmp_path: Path) -> None:
    skills = _copy_skills(tmp_path)
    path = skills / "claims-retrieval" / "skill.yaml"
    payload = _manifest_payload(path)
    payload["aliases"] = ["citation-attach"]
    _write_yaml(path, payload)
    with pytest.raises(RegistryError, match="duplicate skill alias"):
        load_agent_registry(agents_dir(), skills, state_path=tmp_path / "state.json")


def test_dependency_cycle_is_rejected_at_load(tmp_path: Path) -> None:
    skills = _copy_skills(tmp_path)
    claims = skills / "claims-retrieval" / "skill.yaml"
    payload = _manifest_payload(claims)
    payload["requires"]["skills"] = ["evidence.retrieval"]
    _write_yaml(claims, payload)
    evidence = skills / "evidence-retrieval" / "skill.yaml"
    epayload = _manifest_payload(evidence)
    epayload["requires"]["skills"] = ["claims.retrieval"]
    _write_yaml(evidence, epayload)
    with pytest.raises(RegistryError, match="dependency cycle"):
        load_agent_registry(agents_dir(), skills, state_path=tmp_path / "state.json")


def test_external_skill_is_quarantined_and_never_active(tmp_path: Path) -> None:
    skills = _copy_skills(tmp_path)
    path = skills / "citation-attach" / "skill.yaml"
    payload = _manifest_payload(path)
    payload["origin"] = "external"
    _write_yaml(path, payload)
    registry = load_agent_registry(agents_dir(), skills, state_path=tmp_path / "state.json")
    assert registry.skills.state("citation.attach") == "QUARANTINED"
    with pytest.raises(DynamismError) as exc:
        registry.skills.set_enabled("citation.attach", True)
    assert exc.value.code == ErrorCode.SKILL_DISABLED
    # A required quarantined skill makes its agents not ready.
    assert registry.state("research.source_analysis") == "REGISTERED"
    assert registry.can_execute("research.source_analysis") is False


def test_skill_without_declared_tests_stays_registered(tmp_path: Path) -> None:
    skills = _copy_skills(tmp_path)
    path = skills / "source-analysis" / "skill.yaml"
    payload = _manifest_payload(path)
    payload["tests"] = []
    _write_yaml(path, payload)
    registry = load_agent_registry(agents_dir(), skills, state_path=tmp_path / "state.json")
    assert registry.skills.state("source.analysis") == "REGISTERED"
    with pytest.raises(DynamismError):
        registry.skills.set_enabled("source.analysis", True)


def test_skill_lifecycle_and_enable_state_persists(tmp_path: Path) -> None:
    state = tmp_path / "state.json"
    registry = load_agent_registry(agents_dir(), skills_dir(), state_path=state)
    assert allowed_skill_transition("DISCOVERED", "VALIDATING")
    assert allowed_skill_transition("VALIDATING", "REGISTERED")
    assert allowed_skill_transition("REGISTERED", "ACTIVE")
    assert allowed_skill_transition("ACTIVE", "DISABLED")
    assert not allowed_skill_transition("DISCOVERED", "ACTIVE")
    assert not allowed_skill_transition("REJECTED", "ACTIVE")
    assert registry.skills.set_enabled("claims.retrieval", False) == "DISABLED"
    reloaded = load_agent_registry(agents_dir(), skills_dir(), state_path=state)
    assert reloaded.skills.state("claims.retrieval") == "DISABLED"
    # Optional disabled skill does not stop the agent.
    assert reloaded.state("research.source_analysis") == "READY"
    assert reloaded.skills.set_enabled("claims.retrieval", True) == "ACTIVE"
    assert reloaded.skills.set_enabled("evidence.retrieval", True) == "ACTIVE"  # idempotent
    assert reloaded.skills.set_enabled("evidence.retrieval", False) == "DISABLED"
    assert reloaded.state("research.source_analysis") == "REGISTERED"
    assert reloaded.can_execute("research.source_analysis") is False
    assert reloaded.skills.set_enabled("evidence.retrieval", True) == "ACTIVE"
    assert reloaded.state("research.source_analysis") == "READY"


def test_execution_lifecycle_transitions_are_explicit() -> None:
    assert set(EXECUTION_TRANSITIONS) == {
        "VALIDATING", "QUEUED", "RUNNING", "SUCCEEDED", "PARTIAL", "FAILED", "CANCELLED", "BLOCKED"
    }
    assert allowed_execution_transition("VALIDATING", "RUNNING")
    assert allowed_execution_transition("RUNNING", "SUCCEEDED")
    assert allowed_execution_transition("RUNNING", "CANCELLED")
    assert not allowed_execution_transition("SUCCEEDED", "RUNNING")
    assert not allowed_execution_transition("CANCELLED", "SUCCEEDED")
    assert not allowed_execution_transition("BLOCKED", "RUNNING")
    assert not allowed_execution_transition("PARTIAL", "FAILED")


def test_skill_resolution_precedence_auto_manual_explicit(tmp_path: Path) -> None:
    registry = load_agent_registry(agents_dir(), skills_dir(), state_path=tmp_path / "state.json")
    research = registry.get("research.source_analysis").manifest

    bare = registry.resolve_skills(research, "Analyse the revenue evidence.")
    assert [item["id"] for item in bare["skills"]] == [
        "evidence.retrieval", "source.analysis", "citation.attach"
    ]
    assert all(item["activation"] == "REQUIRED" for item in bare["skills"])
    assert bare["suggestions"] == []

    suggested = registry.resolve_skills(research, "Check the existing claims too.")
    assert [item["skill_id"] for item in suggested["suggestions"]] == ["claims.retrieval"]
    assert "claims" in suggested["suggestions"][0]["reason"]
    assert all(item["id"] != "claims.retrieval" for item in suggested["skills"])

    auto = registry.resolve_skills(research, "Check the existing claims too.", auto_add=True)
    auto_item = next(item for item in auto["skills"] if item["id"] == "claims.retrieval")
    assert auto_item["activation"] == "AUTO"
    assert auto["auto_added"] == ["claims.retrieval"]

    manual = registry.resolve_skills(
        research, "Analyse the revenue evidence.", manual_skills=["claims.retrieval"]
    )
    manual_item = next(item for item in manual["skills"] if item["id"] == "claims.retrieval")
    assert manual_item["activation"] == "MANUAL"

    explicit = registry.resolve_skills(research, "Use @claims.retrieval for this analysis.")
    explicit_item = next(item for item in explicit["skills"] if item["id"] == "claims.retrieval")
    assert explicit_item["activation"] == "EXPLICIT"
    # Explicit mention is not replaced by AUTO or MANUAL.
    both = registry.resolve_skills(
        research,
        "Use @claims.retrieval on the existing claims.",
        manual_skills=["claims.retrieval"],
        auto_add=True,
    )
    kept = next(item for item in both["skills"] if item["id"] == "claims.retrieval")
    assert kept["activation"] == "EXPLICIT"

    excluded = registry.resolve_skills(
        research, "Check the existing claims.", auto_add=True, exclude_skills=["claims.retrieval"]
    )
    assert all(item["id"] != "claims.retrieval" for item in excluded["skills"])
    assert excluded["suppressed"] == ["claims.retrieval"]


def test_resolution_rejects_unknown_incompatible_and_bad_mentions(tmp_path: Path) -> None:
    registry = load_agent_registry(agents_dir(), skills_dir(), state_path=tmp_path / "state.json")
    research = registry.get("research.source_analysis").manifest
    with pytest.raises(DynamismError) as unknown:
        registry.resolve_skills(research, "Use @not.a.skill please.")
    assert unknown.value.code == ErrorCode.SKILL_NOT_FOUND
    with pytest.raises(DynamismError) as incompatible:
        registry.resolve_skills(research, "Analyse.", manual_skills=["content.summarisation"])
    assert incompatible.value.code == ErrorCode.SKILL_INCOMPATIBLE
    with pytest.raises(DynamismError) as args:
        registry.resolve_skills(research, "Use @claims.retrieval(limit=2).")
    assert args.value.code == ErrorCode.VALIDATION_FAILED
    governance = registry.get("governance.evidence_review").manifest
    with pytest.raises(DynamismError) as gov_incompatible:
        registry.resolve_skills(governance, "Review.", manual_skills=["claims.retrieval"])
    assert gov_incompatible.value.code == ErrorCode.SKILL_INCOMPATIBLE


def test_evidence_aliases_are_restored_in_nested_citations() -> None:
    from dynamism.services.agents.runtime import _restore_evidence_aliases

    aliases = {"E1": "evd_real1", "E2": "evd_real2"}
    parsed = {
        "sections": [
            {
                "blocks": [
                    {
                        "evidence_ids": ["E1", "evd_keep"],
                        "items": [{"evidence_ids": ["E2"]}],
                    }
                ]
            }
        ],
        "citations": [{"evidence_id": "E1"}],
    }
    restored = _restore_evidence_aliases(parsed, aliases)
    block = restored["sections"][0]["blocks"][0]
    assert block["evidence_ids"] == ["evd_real1", "evd_keep"]
    assert block["items"][0]["evidence_ids"] == ["evd_real2"]
    assert restored["citations"][0]["evidence_id"] == "evd_real1"


def test_tools_are_closed_read_only_and_arguments_checked(tmp_path: Path) -> None:
    registry = load_agent_registry(agents_dir(), skills_dir(), state_path=tmp_path / "state.json")
    tools = registry.tools
    assert tools.ids() == {"evidence.list", "claims.list"}
    assert tools.get("shell.exec") is None
    assert tools.get("filesystem.read") is None
    assert tools.get("http.request") is None
    research = registry.get("research.source_analysis").manifest
    source_skill = registry.skills.get("source.analysis").manifest
    assert tools.allowed_for(research, source_skill) == []
    from dynamism.db.models import Task

    task = Task(id="tsk_phase07_stub", project_id="prj_phase07_stub", title="stub")
    with pytest.raises(ToolDenied):
        tools.invoke(
            "shell.exec",
            agent=research,
            skill=source_skill,
            arguments={},
            session=None,  # type: ignore[arg-type]
            enforcer=None,  # type: ignore[arg-type]
            task=task,
            execution_id="exe_stub",
            call_number=1,
            max_calls=4,
        )
    with pytest.raises(ToolDenied):
        tools.invoke(
            "claims.list",
            agent=research,
            skill=registry.skills.get("evidence.retrieval").manifest,
            arguments={"limit": 5},
            session=None,  # type: ignore[arg-type]
            enforcer=None,  # type: ignore[arg-type]
            task=task,
            execution_id="exe_stub",
            call_number=1,
            max_calls=4,
        )
