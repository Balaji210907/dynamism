"""Closed navigation, action and feature registries.

The assistant may only name a route, action or feature that exists in these files. The
loader validates them at boot so an invalid registry stops the app instead of producing
a hallucinated route at runtime (R-018, R-019).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml


class RegistryError(ValueError):
    pass


@dataclass(frozen=True)
class RouteEntry:
    id: str
    path: str
    label: str
    phase: str
    status: str  # available | planned
    description: str


@dataclass(frozen=True)
class ActionEntry:
    id: str
    label: str
    effect_class: str  # navigate | create | destructive
    requires_confirmation: bool
    phase: str
    status: str
    description: str


@dataclass(frozen=True)
class FeatureEntry:
    id: str
    label: str
    phase: str
    status: str
    description: str


class Registries:
    def __init__(
        self,
        *,
        routes: dict[str, RouteEntry],
        actions: dict[str, ActionEntry],
        features: dict[str, FeatureEntry],
    ) -> None:
        self.routes = routes
        self.actions = actions
        self.features = features

    def validate_route(self, route_id: str) -> RouteEntry | None:
        return self.routes.get(route_id)

    def validate_action(self, action_id: str) -> ActionEntry | None:
        return self.actions.get(action_id)


def _require(data: dict, key: str, where: str) -> object:
    if key not in data or data[key] in (None, ""):
        raise RegistryError(f"{where}: missing required field {key!r}")
    return data[key]


def load_registries(catalog_dir: Path) -> Registries:
    ui_dir = catalog_dir / "ui"
    try:
        routes_doc = yaml.safe_load((ui_dir / "routes.yaml").read_text(encoding="utf-8"))
        actions_doc = yaml.safe_load((ui_dir / "actions.yaml").read_text(encoding="utf-8"))
        features_doc = yaml.safe_load((ui_dir / "features.yaml").read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise RegistryError(f"registry file missing: {exc.filename}") from exc
    except yaml.YAMLError as exc:
        raise RegistryError(f"registry YAML is invalid: {exc}") from exc

    routes: dict[str, RouteEntry] = {}
    for raw in routes_doc.get("routes", []):
        route_id = str(_require(raw, "id", "routes"))
        if route_id in routes:
            raise RegistryError(f"duplicate route id {route_id}")
        routes[route_id] = RouteEntry(
            id=route_id,
            path=str(_require(raw, "path", route_id)),
            label=str(_require(raw, "label", route_id)),
            phase=str(_require(raw, "phase", route_id)),
            status=str(raw.get("status", "planned")),
            description=str(raw.get("description", "")),
        )

    actions: dict[str, ActionEntry] = {}
    for raw in actions_doc.get("actions", []):
        action_id = str(_require(raw, "id", "actions"))
        effect = str(_require(raw, "effect_class", action_id))
        if effect not in {"navigate", "create", "destructive"}:
            raise RegistryError(f"{action_id}: unknown effect_class {effect!r}")
        if effect != "navigate" and not raw.get("requires_confirmation", False):
            raise RegistryError(f"{action_id}: non-navigation actions must require confirmation")
        actions[action_id] = ActionEntry(
            id=action_id,
            label=str(_require(raw, "label", action_id)),
            effect_class=effect,
            requires_confirmation=bool(raw.get("requires_confirmation", False)),
            phase=str(_require(raw, "phase", action_id)),
            status=str(raw.get("status", "planned")),
            description=str(raw.get("description", "")),
        )

    features: dict[str, FeatureEntry] = {}
    for raw in features_doc.get("features", []):
        feature_id = str(_require(raw, "id", "features"))
        features[feature_id] = FeatureEntry(
            id=feature_id,
            label=str(_require(raw, "label", feature_id)),
            phase=str(_require(raw, "phase", feature_id)),
            status=str(_require(raw, "status", feature_id)),
            description=str(raw.get("description", "")),
        )

    return Registries(routes=routes, actions=actions, features=features)
