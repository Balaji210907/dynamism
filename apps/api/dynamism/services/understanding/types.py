"""Shared Phase 04 observation types.

An observation is a traceable result, not a verified fact. The evidence class states
how it was obtained. Confidence stays null unless a real source for it exists.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

EVIDENCE_CLASSES = {
    "extracted",
    "deterministic",
    "heuristic",
    "estimated",
    "model",
    "unavailable",
}


class UnderstandingFailure(Exception):
    def __init__(self, code: str, detail: str) -> None:
        super().__init__(detail)
        self.code = code
        self.detail = detail


@dataclass
class Observation:
    modality: str
    observation_type: str
    label: str
    text: str = ""
    structured: dict[str, Any] = field(default_factory=dict)
    locator: dict[str, Any] = field(default_factory=dict)
    related_sources: list[str] = field(default_factory=list)
    confidence: float | None = None
    confidence_basis: str = "not_applicable"
    uncertainty: str | None = None
    evidence_class: str = "extracted"
    extraction_method: str = ""
    adapter_id: str = ""
    adapter_version: str = "1.0"
    model_id: str | None = None
    model_version: str | None = None
    validation_status: str = "unvalidated"
    warnings: list[str] = field(default_factory=list)


@dataclass
class AdapterResult:
    observations: list[Observation]
    method: str
    warnings: list[str] = field(default_factory=list)
    partial: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class SourceBundle:
    source: Any
    content: Any
    segments: list[Any]

    @property
    def text(self) -> str:
        return (self.content.text_content or "") if self.content else ""

    @property
    def fmt(self) -> str:
        detected = (self.source.detected_format or "").lower()
        if detected:
            return detected
        return "txt" if getattr(self.source, "source_type", None) == "text" else "unknown"

    def segment_dicts(self) -> list[dict[str, Any]]:
        return [
            {
                "ordinal": seg.ordinal,
                "location_type": seg.location_type,
                "page_number": seg.page_number,
                "slide_number": seg.slide_number,
                "sheet_name": seg.sheet_name,
                "row_number": seg.row_number,
                "cell_reference": seg.cell_reference,
                "section_path": seg.section_path,
                "timestamp_start_ms": seg.timestamp_start_ms,
                "timestamp_end_ms": seg.timestamp_end_ms,
                "text": seg.text,
            }
            for seg in self.segments
        ]
