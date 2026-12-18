"""Cross-modal linking inside one task.

Links are exact literal matches between observations from different sources. They are
candidates, not Phase 05 claims. Numeric differences are reported as candidates, never
as verified contradictions.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from typing import Any

from ...db.models import MultimodalObservation
from .types import Observation

ADAPTER_ID = "cross_modal.link"
VERSION = "1.0"


def _structured(observation: MultimodalObservation) -> dict[str, Any]:
    try:
        value = json.loads(observation.structured_json or "{}")
        return value if isinstance(value, dict) else {}
    except ValueError:
        return {}


def _norm(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip().lower())[:200]


def analyze(task_id: str, project_id: str, observations: list[MultimodalObservation], source_names: dict[str, str]) -> list[Observation]:
    links: list[Observation] = []
    by_source = {obs.source_id for obs in observations}
    if len(by_source) < 2:
        return links

    entities: dict[tuple[str, str], dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    numbers: dict[str, dict[str, list[dict[str, str]]]] = defaultdict(lambda: defaultdict(list))
    for obs in observations:
        if obs.modality == "cross_modal":
            continue
        data = _structured(obs)
        if obs.observation_type == "entity":
            kind = str(data.get("kind") or "")
            value = str(data.get("value") or "")
            if kind and value:
                entities[(kind, _norm(value))][obs.source_id].append(obs.id)
        elif obs.observation_type == "numeric_fact":
            term = _norm(str(data.get("term") or ""))
            raw = str(data.get("raw") or "")
            if len(term) >= 3 and term != "value" and raw:
                numbers[term][obs.source_id].append({"raw": raw, "observation_id": obs.id})

    for (kind, value), sources in entities.items():
        distinct = [source_id for source_id in sources if source_id in by_source]
        if len(distinct) < 2:
            continue
        links.append(
            Observation(
                modality="cross_modal",
                observation_type="cross_modal_link",
                label=f"Shared {kind}: {value}"[:300],
                text=value,
                structured={
                    "kind": kind,
                    "value": value,
                    "matches": [
                        {
                            "source_id": source_id,
                            "source_name": source_names.get(source_id, source_id),
                            "observation_ids": sources[source_id][:10],
                        }
                        for source_id in distinct[:10]
                    ],
                },
                related_sources=distinct[:10],
                locator={"scope": "task", "task_id": task_id},
                evidence_class="deterministic",
                extraction_method="exact literal match across sources",
                adapter_id=ADAPTER_ID,
                adapter_version=VERSION,
                validation_status="candidate",
                uncertainty="The same literal value appears in different sources; it may refer to different things.",
            )
        )
        if len(links) >= 40:
            break

    for term, sources in numbers.items():
        if len([source_id for source_id in sources if source_id in by_source]) < 2:
            continue
        values: dict[str, list[dict[str, str]]] = defaultdict(list)
        for source_id, items in sources.items():
            for item in items:
                normalized = re.sub(r"[\s,$€£₹%]", "", item["raw"]).lower()
                values[normalized].append({"source_id": source_id, **item})
        if len(values) < 2:
            continue
        links.append(
            Observation(
                modality="cross_modal",
                observation_type="discrepancy_candidate",
                label=f"Possible numeric difference for {term}"[:300],
                structured={
                    "term": term,
                    "values": [
                        {
                            "normalized": normalized,
                            "items": items[:8],
                        }
                        for normalized, items in list(values.items())[:8]
                    ],
                    "note": "Different periods, units or contexts may explain this.",
                },
                related_sources=list({item["source_id"] for items in values.values() for item in items})[:10],
                locator={"scope": "task", "task_id": task_id},
                evidence_class="heuristic",
                extraction_method="term and numeric literal comparison",
                adapter_id=ADAPTER_ID,
                adapter_version=VERSION,
                validation_status="candidate",
                uncertainty="A candidate difference only. It is not a verified contradiction.",
            )
        )
        if len(links) >= 60:
            break

    return links[:60]
