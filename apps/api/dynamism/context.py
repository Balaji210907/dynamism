"""Process-wide singletons: settings, file store, registries.

Explicit initialisation, not import-time side effects, so tests can point the app at a
temporary data root.
"""

from __future__ import annotations

from .config import Settings
from .paths import agents_dir, catalog_dir, repo_root, skills_dir
from .services.agents.registry import AgentRegistry, load_agent_registry
from .services.deliverables.registry import DeliverableRegistry, load_deliverable_registry
from .services.assistant.registries import Registries, load_registries
from .services.orchestration import admission
from .services.storage.service import LocalFileStore

_settings: Settings | None = None
_store: LocalFileStore | None = None
_registries: Registries | None = None
_agent_registry: AgentRegistry | None = None
_deliverable_registry: DeliverableRegistry | None = None


def configure(settings: Settings) -> None:
    global _settings, _store, _registries, _agent_registry, _deliverable_registry
    _settings = settings
    _store = LocalFileStore(
        settings.blob_dir,
        settings.staging_dir,
        max_file_bytes=settings.max_upload_mb * 1024 * 1024,
        workspace_hard_limit_bytes=settings.workspace_hard_limit_gb * 1024 * 1024 * 1024,
    )
    _registries = load_registries(catalog_dir())
    _agent_registry = load_agent_registry(
        agents_dir(),
        skills_dir(),
        state_path=settings.data_dir / "agent_state.json",
    )
    _deliverable_registry = load_deliverable_registry(repo_root())
    admission.configure(settings.orchestrator_max_parallel_tasks)


def get_settings() -> Settings:
    if _settings is None:
        raise RuntimeError("application context is not configured")
    return _settings


def get_store() -> LocalFileStore:
    if _store is None:
        raise RuntimeError("application context is not configured")
    return _store


def get_registries() -> Registries:
    if _registries is None:
        raise RuntimeError("application context is not configured")
    return _registries


def get_agent_registry() -> AgentRegistry:
    if _agent_registry is None:
        raise RuntimeError("application context is not configured")
    return _agent_registry


def get_deliverable_registry() -> DeliverableRegistry:
    if _deliverable_registry is None:
        raise RuntimeError("application context is not configured")
    return _deliverable_registry
