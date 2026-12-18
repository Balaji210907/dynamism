"""Deterministic chart data from PowerPoint slides.

A chart in a PPTX is stored as data, not only as pixels. python-pptx can read the type,
the categories and the series values without a vision model. Raster charts and charts
inside other formats are not read and are reported as unavailable by the caller.
"""

from __future__ import annotations

import math
from typing import Any

from ...context import get_store
from .types import Observation, SourceBundle

ADAPTER_ID = "document.charts"
VERSION = "1.0"
MAX_CHARTS = 10
MAX_POINTS = 200


def _number(value: Any) -> float | int | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int | float):
        number = float(value)
        if math.isnan(number) or math.isinf(number):
            return None
        return round(number, 6)
    text = str(value).strip()
    if not text:
        return None
    try:
        return round(float(text), 6)
    except ValueError:
        return None


def _chart_title(chart: Any) -> str | None:
    try:
        if not chart.has_title:
            return None
        text = chart.chart_title.text_frame.text.strip()
        return text[:200] or None
    except Exception:  # noqa: BLE001 - title layout varies by producer
        return None


def analyze(bundle: SourceBundle, settings: Any) -> tuple[list[Observation], list[str]]:
    if bundle.fmt != "pptx":
        return [], []
    observations: list[Observation] = []
    warnings: list[str] = []
    try:
        from pptx import Presentation
    except Exception:  # noqa: BLE001
        return [], ["python-pptx is not installed; chart data was not read."]

    path = get_store().blob_path(bundle.source.content_hash)
    try:
        presentation = Presentation(str(path))
    except Exception as exc:  # noqa: BLE001 - a broken deck must not fail the whole source
        return [], [f"Chart data could not be read: {type(exc).__name__}."]

    total = 0
    for slide_number, slide in enumerate(presentation.slides, start=1):
        for chart_index, shape in enumerate(slide.shapes):
            if not getattr(shape, "has_chart", False):
                continue
            if total >= MAX_CHARTS:
                warnings.append(f"Chart reading stopped at the {MAX_CHARTS}-chart limit.")
                break
            chart = shape.chart
            try:
                chart_type = str(chart.chart_type).split(" ", 1)[0]
            except Exception:  # noqa: BLE001
                chart_type = "unknown"
            categories: list[str] = []
            try:
                plot = chart.plots[0]
                categories = [str(item) for item in (plot.categories or [])][:MAX_POINTS]
            except Exception:  # noqa: BLE001 - scatter charts have no categories
                categories = []
            series: list[dict[str, Any]] = []
            for item in chart.series:
                try:
                    raw_values = list(item.values)[:MAX_POINTS]
                except Exception:  # noqa: BLE001
                    raw_values = []
                series.append(
                    {
                        "name": str(getattr(item, "name", "") or "")[:120],
                        "values": [_number(value) for value in raw_values],
                    }
                )
                if len(series) >= 12:
                    break
            if not series:
                warnings.append(f"Slide {slide_number} has a chart with no readable series.")
                continue
            total += 1
            title = _chart_title(chart)
            rows = []
            for name, category in zip(series[0]["values"], categories or [], strict=False):
                rows.append({"category": category, "value": name})
            observations.append(
                Observation(
                    modality="document",
                    observation_type="chart_data",
                    label=(f"Chart on slide {slide_number}: {title}" if title else f"Chart on slide {slide_number}")[:300],
                    structured={
                        "chart_type": chart_type,
                        "title": title,
                        "slide_number": slide_number,
                        "categories": categories,
                        "series": series,
                        "series_count": len(series),
                        "point_count": sum(len(item["values"]) for item in series),
                        "first_series_rows": rows[:50],
                        "values_source": "stored chart data from the PPTX file",
                    },
                    locator={"scope": "slide", "slide_number": slide_number, "shape_index": chart_index},
                    evidence_class="deterministic",
                    extraction_method="python-pptx chart data",
                    adapter_id=ADAPTER_ID,
                    adapter_version=VERSION,
                    uncertainty="Values are the stored chart data; the last render may differ if the file was edited without refresh.",
                )
            )
    return observations, warnings
