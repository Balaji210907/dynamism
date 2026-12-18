"""Single local inference provider for the orchestrator.

Planner and task workers ask this module for the Phase 06 router. Tests may replace the
provider with a labelled deterministic stub; production code always builds the existing
InferenceRouter, so no orchestration module talks to a runtime endpoint directly.
"""

from __future__ import annotations

from typing import Any

from ...context import get_settings
from ..models.router import InferenceRouter


def router_provider() -> Any:
    return InferenceRouter(get_settings())
