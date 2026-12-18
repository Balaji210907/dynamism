"""Shared ingestion types and explicit extraction limits."""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from ...errors import ErrorCode


class IngestionFailure(Exception):
    """A source-level failure with a stable code and an honest retry hint."""

    def __init__(
        self,
        code: ErrorCode,
        detail: str,
        *,
        retryable: bool = False,
        security: bool = False,
    ) -> None:
        super().__init__(detail)
        self.code = code
        self.detail = detail
        self.retryable = retryable
        self.security = security


@dataclass
class Segment:
    text: str
    location_type: str = "block"
    page_number: int | None = None
    slide_number: int | None = None
    sheet_name: str | None = None
    row_number: int | None = None
    cell_reference: str | None = None
    section_path: str | None = None
    timestamp_start_ms: int | None = None
    timestamp_end_ms: int | None = None
    meta: dict[str, object] = field(default_factory=dict)


@dataclass
class Artifact:
    """A derived preview or retained copy that the service stores separately."""

    kind: str
    suffix: str
    data: bytes


@dataclass
class ExtractionResult:
    text: str
    method: str
    segments: list[Segment] = field(default_factory=list)
    structural: dict[str, object] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    metadata: dict[str, object] = field(default_factory=dict)
    content_type: str = "text"
    artifacts: list[Artifact] = field(default_factory=list)
    extraction_version: str = "1.0"


@dataclass
class ExtractionLimits:
    max_chars: int
    max_segments: int
    max_rows: int
    max_columns: int
    timeout_seconds: int
    started_at: float = field(default_factory=time.monotonic)

    @property
    def deadline(self) -> float:
        return self.started_at + self.timeout_seconds

    def check_time(self) -> None:
        if time.monotonic() > self.deadline:
            raise IngestionFailure(
                ErrorCode.EXTRACTION_TIMEOUT,
                f"Extraction exceeded the {self.timeout_seconds} s limit.",
                retryable=False,
            )

    def elapsed_ms(self) -> int:
        return int((time.monotonic() - self.started_at) * 1000)
