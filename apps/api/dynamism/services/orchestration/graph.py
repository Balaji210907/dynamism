"""Directed acyclic task graph helpers: validation, cycles, waves and dependency views."""

from __future__ import annotations

from typing import Any

from .contracts import TASK_FAILURE_LIKE, TASK_SUCCESS, TASK_TERMINAL


class GraphError(ValueError):
    def __init__(self, code: str, detail: str, *, task_key: str = "") -> None:
        super().__init__(detail)
        self.code = code
        self.detail = detail
        self.task_key = task_key


def validate_graph(dependencies: dict[str, list[str]]) -> list[GraphError]:
    """Check unknown, duplicate, self and cyclic dependencies. Returns every error."""
    errors: list[GraphError] = []
    for key, deps in dependencies.items():
        if not isinstance(deps, list):
            errors.append(GraphError("INVALID_DEPENDENCY", "Dependencies must be a list.", task_key=key))
            continue
        if len(set(deps)) != len(deps):
            errors.append(GraphError("DUPLICATE_DEPENDENCY", "A dependency is repeated.", task_key=key))
        for dep in deps:
            if dep == key:
                errors.append(
                    GraphError("SELF_DEPENDENCY", "A task cannot depend on itself.", task_key=key)
                )
            elif dep not in dependencies:
                errors.append(
                    GraphError(
                        "UNKNOWN_DEPENDENCY",
                        f"Task {key} depends on unknown task {dep}.",
                        task_key=key,
                    )
                )
    known = {key: [dep for dep in deps if dep in dependencies] for key, deps in dependencies.items()}
    visiting: set[str] = set()
    visited: set[str] = set()
    stack: list[str] = []

    def visit(node: str) -> str | None:
        if node in visiting:
            start = stack.index(node)
            return " -> ".join([*stack[start:], node])
        if node in visited:
            return None
        visiting.add(node)
        stack.append(node)
        for dep in known.get(node, []):
            cycle = visit(dep)
            if cycle:
                return cycle
        stack.pop()
        visiting.remove(node)
        visited.add(node)
        return None

    for key in dependencies:
        cycle = visit(key)
        if cycle:
            errors.append(GraphError("CYCLE_DETECTED", f"Dependency cycle: {cycle}.", task_key=key))
            break
    return errors


def topological_order(dependencies: dict[str, list[str]], order: list[str] | None = None) -> list[str]:
    """Stable topological order. Raises GraphError when a cycle exists."""
    keys = list(order or sorted(dependencies))
    errors = validate_graph(dependencies)
    if errors:
        raise errors[0]
    position = {key: index for index, key in enumerate(keys)}
    emitted: list[str] = []
    seen: set[str] = set()
    while len(emitted) < len(keys):
        progressed = False
        for key in keys:
            if key in seen:
                continue
            if all(dep in seen for dep in dependencies[key]):
                emitted.append(key)
                seen.add(key)
                progressed = True
        if not progressed:  # pragma: no cover - validate_graph catches cycles first
            raise GraphError("CYCLE_DETECTED", "Dependency cycle detected.")
    return sorted(emitted, key=lambda key: position.get(key, 0))


def parallel_groups(dependencies: dict[str, list[str]], order: list[str] | None = None) -> list[list[str]]:
    """Group tasks into waves. Tasks in one wave have no dependency on each other."""
    sequence = topological_order(dependencies, order)
    level: dict[str, int] = {}
    for key in sequence:
        deps = dependencies[key]
        level[key] = 1 + max((level.get(dep, 0) for dep in deps), default=-1)
    groups: dict[int, list[str]] = {}
    for key in sequence:
        groups.setdefault(level[key], []).append(key)
    return [groups[index] for index in sorted(groups)]


def evaluate_conditions(
    tasks: list[dict[str, Any]],
    statuses: dict[str, str],
) -> dict[str, bool]:
    """Return True when a task's condition is satisfied (or it has none)."""
    result: dict[str, bool] = {}
    for task in tasks:
        condition = task.get("condition") or {}
        if not condition:
            result[task["key"]] = True
            continue
        when_task = str(condition.get("when_task") or "")
        allowed = condition.get("status_in") or []
        result[task["key"]] = statuses.get(when_task) in set(allowed)
    return result


def pending_dependents(tasks: list[dict[str, Any]]) -> dict[str, list[str]]:
    children: dict[str, list[str]] = {task["key"]: [] for task in tasks}
    for task in tasks:
        for dep in task.get("depends_on") or []:
            if dep in children:
                children[dep].append(task["key"])
    return children


def graph_payload(tasks: list[dict[str, Any]]) -> dict[str, Any]:
    """Graph view for the plan preview: nodes, edges, parallel waves and order."""
    order = [task["key"] for task in tasks]
    dependencies = {task["key"]: list(task.get("depends_on") or []) for task in tasks}
    edges = [
        {"from": dep, "to": task["key"]}
        for task in tasks
        for dep in task.get("depends_on") or []
    ]
    try:
        waves = parallel_groups(dependencies, order)
        sequence = topological_order(dependencies, order)
    except GraphError:
        waves, sequence = [], []
    return {
        "nodes": [
            {"key": task["key"], "agent_id": task["agent_id"], "required": task.get("required", True)}
            for task in tasks
        ],
        "edges": edges,
        "parallel_groups": waves,
        "topological_order": sequence,
        "has_parallel_group": any(len(group) > 1 for group in waves),
    }


def dependency_state(
    task: dict[str, Any],
    statuses: dict[str, str],
    required_by_key: dict[str, bool] | None = None,
) -> tuple[str, list[str]]:
    """Classify a pending task against its dependencies.

    Returns ("wait" | "blocked" | "skipped" | "ready", failing_dependency_keys).
    A mandatory dependency failure blocks the dependent task. An optional dependency
    failure skips it only when the dependent task declared ``on_dependency_failure: skip``.
    """
    deps = list(task.get("depends_on") or [])
    if any(dep not in statuses or statuses[dep] not in TASK_TERMINAL for dep in deps):
        # A condition-only dependency may already be terminal; others must all be terminal.
        return "wait", []
    unsuccessful = [dep for dep in deps if statuses[dep] not in TASK_SUCCESS]
    if not unsuccessful:
        return "ready", []
    failure = [dep for dep in unsuccessful if statuses[dep] in TASK_FAILURE_LIKE or statuses[dep] == "SKIPPED"]
    if not failure:
        return "ready", []
    required_map = required_by_key or {}
    mandatory_failure = [dep for dep in failure if required_map.get(dep, True)]
    if mandatory_failure or task.get("on_dependency_failure", "block") != "skip":
        return "blocked", failure
    return "skipped", failure
