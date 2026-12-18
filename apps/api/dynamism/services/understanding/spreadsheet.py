"""Spreadsheet and structured-data profiling.

Formulas are counted, never evaluated. Values are profiled with bounded row and column
counts. A cached formula value is not treated as correct merely because it exists.
"""

from __future__ import annotations

import csv
import io
import json
import math
import statistics
from collections import Counter
from datetime import date, datetime
from typing import Any

from ...context import get_store
from .types import AdapterResult, Observation, SourceBundle

ADAPTER_ID = "spreadsheet.profile"
VERSION = "1.0"


def _cell_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.isoformat(sep=" ")
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def _cell_type(value: Any) -> str:
    if value is None or value == "":
        return "empty"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int | float) and not isinstance(value, bool):
        return "number"
    if isinstance(value, datetime | date):
        return "date"
    if isinstance(value, str) and value.startswith("="):
        return "formula"
    return "text"


def _num(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    return float(value)


def _column_stats(name: str, values: list[Any]) -> dict[str, Any]:
    non_empty = [value for value in values if value not in (None, "")]
    types = Counter(_cell_type(value) for value in non_empty)
    numbers = [number for value in non_empty if (number := _num(value)) is not None]
    formulas = sum(1 for value in non_empty if isinstance(value, str) and value.startswith("="))
    unique = len({str(value) for value in non_empty})
    stats: dict[str, Any] = {
        "name": name,
        "type": types.most_common(1)[0][0] if types else "empty",
        "non_empty": len(non_empty),
        "missing_pct": round(100 * (len(values) - len(non_empty)) / len(values), 2) if values else 0.0,
        "unique": unique,
        "formula_cells": formulas,
    }
    if numbers:
        stats.update(
            {
                "min": round(min(numbers), 4),
                "max": round(max(numbers), 4),
                "mean": round(statistics.fmean(numbers), 4),
                "median": round(statistics.median(numbers), 4),
            }
        )
        if len(numbers) >= 8:
            ordered = sorted(numbers)
            q1 = ordered[int(0.25 * (len(ordered) - 1))]
            q3 = ordered[int(0.75 * (len(ordered) - 1))]
            iqr = q3 - q1
            if iqr > 0:
                low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
                outliers = [number for number in numbers if number < low or number > high]
                stats["outlier_count"] = len(outliers)
                stats["outlier_bounds"] = [round(low, 4), round(high, 4)]
    return stats


def _pearson(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) != len(ys) or len(xs) < 3:
        return None
    mx = statistics.fmean(xs)
    my = statistics.fmean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    if sxx <= 0 or syy <= 0:
        return None
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=True))
    return sxy / math.sqrt(sxx * syy)


def _trend(values: list[float]) -> dict[str, Any]:
    n = len(values)
    xs = [float(index) for index in range(n)]
    mx = statistics.fmean(xs)
    my = statistics.fmean(values)
    denominator = sum((x - mx) ** 2 for x in xs)
    if denominator <= 0:
        return {}
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, values, strict=True)) / denominator
    r = _pearson(xs, values)
    return {
        "slope_per_row": round(slope, 6),
        "direction": "rising" if slope > 0 else "falling" if slope < 0 else "flat",
        "r_squared": round((r or 0.0) ** 2, 4),
        "points": n,
    }


def _relationship_observations(
    columns: list[dict[str, Any]],
    column_values: list[list[Any]],
    locator: dict[str, Any],
    sheet_name: str,
    max_items: int = 6,
) -> list[Observation]:
    """Correlation and linear trend candidates. Nothing here is a causal claim."""
    numeric: list[tuple[str, list[float | None]]] = []
    for index, column in enumerate(columns):
        if column.get("type") != "number":
            continue
        series = [_num(value) for value in column_values[index]]
        if sum(1 for value in series if value is not None) >= 5:
            numeric.append((str(column["name"]), series))
    observations: list[Observation] = []

    for left_index in range(len(numeric)):
        for right_index in range(left_index + 1, len(numeric)):
            left_name, left_series = numeric[left_index]
            right_name, right_series = numeric[right_index]
            xs: list[float] = []
            ys: list[float] = []
            for left, right in zip(left_series, right_series, strict=False):
                if left is not None and right is not None:
                    xs.append(left)
                    ys.append(right)
            r = _pearson(xs, ys)
            if r is None or abs(r) < 0.5 or len(xs) < 5:
                continue
            observations.append(
                Observation(
                    modality="table",
                    observation_type="column_relationship",
                    label=f"{left_name} and {right_name} move together",
                    structured={
                        "sheet": sheet_name,
                        "left_column": left_name,
                        "right_column": right_name,
                        "pearson_r": round(r, 4),
                        "direction": "positive" if r > 0 else "negative",
                        "pairs": len(xs),
                        "method": "Pearson correlation over aligned numeric cells",
                    },
                    locator=locator,
                    evidence_class="heuristic",
                    extraction_method="Pearson correlation over bounded rows",
                    adapter_id=ADAPTER_ID,
                    adapter_version=VERSION,
                    validation_status="candidate",
                    uncertainty=(
                        "A numeric association in these rows is not a cause. Missing cells and "
                        "ordering can change the result."
                    ),
                )
            )
            if len(observations) >= max_items:
                return observations

    for name, series in numeric:
        values = [value for value in series if value is not None]
        if len(values) < 5:
            continue
        trend = _trend(values)
        if not trend or abs(float(trend["slope_per_row"])) == 0:
            continue
        observations.append(
            Observation(
                modality="table",
                observation_type="column_trend",
                label=f"{name} {trend['direction']} over row order",
                structured={"sheet": sheet_name, "column": name, **trend, "method": "least squares over row order"},
                locator=locator,
                evidence_class="heuristic",
                extraction_method="least squares over row order",
                adapter_id=ADAPTER_ID,
                adapter_version=VERSION,
                validation_status="candidate",
                uncertainty=(
                    "Row order is not necessarily time order. A trend here is a pattern in the "
                    "sheet, not a forecast."
                ),
            )
        )
        if len(observations) >= max_items * 2:
            break
    return observations


def _sheet_observations(
    sheet_name: str,
    rows: list[list[Any]],
    *,
    hidden: bool,
    max_rows: int,
    max_columns: int,
    sheet_index: int,
) -> tuple[list[Observation], list[str]]:
    warnings: list[str] = []
    if not rows:
        return [], [f"Sheet {sheet_name!r} is empty."]
    truncated = len(rows) > max_rows
    rows = rows[:max_rows]
    used_columns = [
        index
        for row in rows
        for index, value in enumerate(row[:max_columns])
        if value not in (None, "")
    ]
    width = (max(used_columns) + 1) if used_columns else min(max((len(row) for row in rows), default=0), max_columns, 1)
    rows = [row[:width] for row in rows]
    if truncated:
        warnings.append(f"Sheet {sheet_name!r} was profiled to the {max_rows}-row limit.")

    header = [
        str(rows[0][index]).strip() if index < len(rows[0]) and rows[0][index] not in (None, "") else f"Column {index + 1}"
        for index in range(width)
    ]
    data = rows[1:]
    if not data:
        data = []
    column_values = [[row[index] if index < len(row) else None for row in data] for index in range(width)]
    columns = [_column_stats(header[index], column_values[index]) for index in range(width)]
    formula_cells = sum(int(column.get("formula_cells", 0)) for column in columns)

    row_keys = [tuple(str(value) for value in row) for row in data]
    duplicate_rows = len(row_keys) - len(set(row_keys)) if row_keys else 0
    last_row = len(rows)
    last_col = max(1, width)
    from openpyxl.utils import get_column_letter

    locator = {
        "sheet_name": sheet_name,
        "cell_reference": f"A1:{get_column_letter(last_col)}{last_row}",
        "sheet_index": sheet_index,
        "scope": "sheet",
    }
    profile = {
        "sheet": sheet_name,
        "hidden": hidden,
        "row_count": len(data),
        "column_count": width,
        "duplicate_rows": duplicate_rows,
        "formula_cells": formula_cells,
        "truncated": truncated,
        "columns": columns,
        "note": "Formulas are counted, not evaluated or trusted. Types come from stored values.",
    }
    observations = [
        Observation(
            modality="table",
            observation_type="dataset_profile",
            label=f"Dataset profile: {sheet_name}",
            structured=profile,
            locator=locator,
            evidence_class="deterministic",
            extraction_method="bounded cell profiling",
            adapter_id=ADAPTER_ID,
            adapter_version=VERSION,
        )
    ]

    sample_rows = data[:20]
    sample_columns = min(width, 20)
    sample_header = header[:sample_columns]
    rendered_rows = [
        [_cell_text(row[index]) if index < len(row) else "" for index in range(sample_columns)]
        for row in sample_rows
    ]
    table_text = "\n".join(
        ["\t".join(sample_header)] + ["\t".join(values) for values in rendered_rows]
    )[:5000]
    observations.append(
        Observation(
            modality="table",
            observation_type="table_structure",
            label=f"Table rows: {sheet_name}",
            text=table_text,
            structured={
                "sheet": sheet_name,
                "header": sample_header,
                "rows": rendered_rows,
                "row_count": len(data),
                "column_count": width,
                "sample_rows": len(rendered_rows),
                "sample_columns": sample_columns,
                "truncated": len(data) > len(sample_rows) or width > sample_columns,
                "note": "Raw stored cell values; formulas are shown as text and are not evaluated.",
                "untrusted_content": True,
            },
            locator=locator,
            evidence_class="deterministic",
            extraction_method="bounded raw cell sample",
            adapter_id=ADAPTER_ID,
            adapter_version=VERSION,
        )
    )

    anomalies: list[dict[str, Any]] = []
    if duplicate_rows:
        anomalies.append({"kind": "duplicate_rows", "count": duplicate_rows})
    for column in columns:
        if column["non_empty"] == 0:
            continue
        if float(column.get("missing_pct", 0)) >= 25:
            anomalies.append(
                {"kind": "high_missing_values", "column": column["name"], "missing_pct": column["missing_pct"]}
            )
        if column["unique"] == 1 and column["non_empty"] > 1:
            anomalies.append({"kind": "constant_column", "column": column["name"], "value_type": column["type"]})
        if column.get("outlier_count"):
            anomalies.append(
                {
                    "kind": "numeric_outliers",
                    "column": column["name"],
                    "count": column["outlier_count"],
                    "bounds": column.get("outlier_bounds"),
                }
            )
    if formula_cells:
        anomalies.append(
            {
                "kind": "formulas_present",
                "count": formula_cells,
                "note": "Cached formula results are not verified. Recalculate in a trusted tool before relying on them.",
            }
        )
    for anomaly in anomalies[:8]:
        observations.append(
            Observation(
                modality="table",
                observation_type="data_anomaly",
                label=f"{anomaly['kind']} in {sheet_name}",
                structured=anomaly,
                locator=locator,
                evidence_class="heuristic",
                extraction_method="deterministic statistical check",
                adapter_id=ADAPTER_ID,
                adapter_version=VERSION,
                validation_status="candidate",
                uncertainty="A statistical signal, not a verified data-quality defect.",
            )
        )
    observations.extend(_relationship_observations(columns, column_values, locator, sheet_name))
    return observations, warnings


def _profile_workbook(bundle: SourceBundle, settings: Any) -> tuple[list[Observation], list[str], dict[str, Any]]:
    from openpyxl import load_workbook

    max_rows = int(getattr(settings, "max_understanding_rows", 5000))
    max_columns = int(getattr(settings, "max_understanding_columns", 100))
    max_sheets = int(getattr(settings, "max_understanding_sheets", 10))
    observations: list[Observation] = []
    warnings: list[str] = []
    sheets: list[str] = []
    store = get_store()
    with store.open_blob(bundle.source.content_hash) as handle:
        workbook = load_workbook(handle, read_only=True, data_only=False)
        try:
            for index, sheet in enumerate(workbook.worksheets[:max_sheets]):
                sheets.append(sheet.title)
                rows = [
                    list(row)
                    for row in sheet.iter_rows(
                        min_row=1,
                        max_row=max_rows + 1,
                        max_col=max_columns,
                        values_only=True,
                    )
                ]
                sheet_obs, sheet_warnings = _sheet_observations(
                    sheet.title,
                    rows,
                    hidden=bool(sheet.sheet_state != "visible"),
                    max_rows=max_rows,
                    max_columns=max_columns,
                    sheet_index=index,
                )
                observations.extend(sheet_obs)
                warnings.extend(sheet_warnings)
            if len(workbook.worksheets) > max_sheets:
                warnings.append(f"Only the first {max_sheets} sheets were profiled.")
        finally:
            workbook.close()
    return observations, warnings, {"sheet_count": len(sheets), "sheets": sheets}


def _profile_delimited(bundle: SourceBundle, settings: Any) -> tuple[list[Observation], list[str], dict[str, Any]]:
    max_rows = int(getattr(settings, "max_understanding_rows", 5000))
    max_columns = int(getattr(settings, "max_understanding_columns", 100))
    store = get_store()
    with store.open_blob(bundle.source.content_hash) as handle:
        raw = handle.read()
    text = raw.decode("utf-8-sig", errors="replace")
    sample = text[:8192]
    dialect = csv.Sniffer().sniff(sample, delimiters=",\t;|") if sample.strip() else csv.excel
    reader = csv.reader(io.StringIO(text), dialect)
    rows = []
    for row in reader:
        rows.append(row[:max_columns])
        if len(rows) > max_rows:
            break
    observations, warnings = _sheet_observations(
        "data", rows, hidden=False, max_rows=max_rows, max_columns=max_columns, sheet_index=0
    )
    return observations, warnings, {"sheet_count": 1, "sheets": ["data"]}


def _profile_structured(bundle: SourceBundle) -> tuple[list[Observation], list[str], dict[str, Any]]:
    fmt = bundle.fmt
    warnings: list[str] = []
    parsed: Any = None
    store = get_store()
    with store.open_blob(bundle.source.content_hash) as handle:
        raw = handle.read()
    try:
        if fmt == "json":
            parsed = json.loads(raw.decode("utf-8", errors="replace"))
        elif fmt in {"yaml", "yml"}:
            import yaml

            parsed = yaml.safe_load(raw.decode("utf-8", errors="replace"))
        elif fmt == "xml":
            from defusedxml import ElementTree

            root = ElementTree.fromstring(raw)
            parsed = {"root": root.tag, "children": [child.tag for child in list(root)[:50]]}
    except Exception as exc:  # noqa: BLE001
        warnings.append(f"Structured data could not be parsed for profiling: {type(exc).__name__}.")

    def describe(value: Any, depth: int = 0) -> dict[str, Any]:
        if depth > 3:
            return {"type": type(value).__name__}
        if isinstance(value, dict):
            return {"type": "object", "keys": [str(key) for key in list(value)[:40]], "size": len(value)}
        if isinstance(value, list):
            return {"type": "array", "size": len(value), "item": describe(value[0], depth + 1) if value else None}
        return {"type": type(value).__name__, "value": str(value)[:200]}

    profile = {"format": fmt, "top_level": describe(parsed) if parsed is not None else None}
    observations = [
        Observation(
            modality="table",
            observation_type="structured_profile",
            label=f"Structured profile: {bundle.source.source_name}",
            structured=profile,
            locator={"scope": "document"},
            evidence_class="deterministic",
            extraction_method="safe structured parse",
            adapter_id=ADAPTER_ID,
            adapter_version=VERSION,
        )
    ]
    return observations, warnings, {"sheet_count": 0, "sheets": []}


def analyze(bundle: SourceBundle, settings: Any) -> AdapterResult:
    if bundle.fmt == "xlsx":
        observations, warnings, meta = _profile_workbook(bundle, settings)
    elif bundle.fmt in {"csv", "tsv"}:
        observations, warnings, meta = _profile_delimited(bundle, settings)
    elif bundle.fmt in {"json", "yaml", "yml", "xml"}:
        observations, warnings, meta = _profile_structured(bundle)
    else:
        return AdapterResult(
            observations=[],
            method="unsupported spreadsheet profile",
            warnings=[f"No spreadsheet profiler for format {bundle.fmt!r}."],
            partial=True,
        )
    limit = int(getattr(settings, "max_understanding_observations", 300))
    if len(observations) > limit:
        observations = observations[:limit]
        warnings.append(f"Observation limit {limit} reached.")
    return AdapterResult(
        observations=observations,
        method="bounded dataset profiling",
        warnings=warnings,
        metadata=meta,
        partial=bool(warnings),
    )
