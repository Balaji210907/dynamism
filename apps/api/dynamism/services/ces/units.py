"""Deterministic number and date extraction for CES quantities and temporals.

Only what can be read without a model happens here. A unit is converted only inside a
known family; an unknown unit keeps its original text and gets no normalised value.
The original literal is always kept, so a reviewer can check the conversion.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# family: {spelling: (factor, base unit)}
_UNIT_FAMILIES: dict[str, dict[str, tuple[float, str]]] = {
    "data": {
        "b": (1.0, "B"),
        "kb": (1024.0, "B"),
        "mb": (1024.0**2, "B"),
        "gb": (1024.0**3, "B"),
        "tb": (1024.0**4, "B"),
    },
    "time": {
        "ms": (0.001, "s"),
        "s": (1.0, "s"),
        "sec": (1.0, "s"),
        "secs": (1.0, "s"),
        "second": (1.0, "s"),
        "seconds": (1.0, "s"),
        "min": (60.0, "s"),
        "mins": (60.0, "s"),
        "minute": (60.0, "s"),
        "minutes": (60.0, "s"),
        "h": (3600.0, "s"),
        "hr": (3600.0, "s"),
        "hour": (3600.0, "s"),
        "hours": (3600.0, "s"),
    },
    "percent": {"%": (1.0, "%"), "percent": (1.0, "%"), "pct": (1.0, "%")},
    "mass": {"g": (1.0, "g"), "kg": (1000.0, "g")},
    "length": {"mm": (1.0, "mm"), "cm": (10.0, "mm"), "m": (1000.0, "mm"), "km": (1_000_000.0, "mm")},
}

_UNIT_LOOKUP: dict[str, tuple[float, str, str]] = {
    spelling: (factor, base, family)
    for family, units in _UNIT_FAMILIES.items()
    for spelling, (factor, base) in units.items()
}

_NUMBER = re.compile(
    r"(?<![\w.])"
    r"(?P<value>-?\d{1,3}(?:[,\u00a0]\d{3})+(?:\.\d+)?|-?\d+(?:\.\d+)?)"
    r"(?:\s?(?P<unit>%|[A-Za-z]{1,9}))?"
)

_MONTHS = {
    name: index
    for index, name in enumerate(
        [
            "january",
            "february",
            "march",
            "april",
            "may",
            "june",
            "july",
            "august",
            "september",
            "october",
            "november",
            "december",
        ],
        start=1,
    )
}

_ISO_DATE = re.compile(r"\b(?P<year>20\d{2})-(?P<month>\d{2})-(?P<day>\d{2})\b")
_ISO_STAMP = re.compile(
    r"\b(?P<year>20\d{2})-(?P<month>\d{2})-(?P<day>\d{2})[T ](?P<hour>\d{2}):(?P<minute>\d{2})(?::\d{2})?Z?\b"
)
_DAY_MONTH_YEAR = re.compile(
    r"\b(?P<day>\d{1,2})\s+(?P<month>" + "|".join(_MONTHS) + r")\s+(?P<year>20\d{2})\b",
    re.IGNORECASE,
)
_MONTH_YEAR = re.compile(
    r"\b(?P<month>" + "|".join(_MONTHS) + r")\s+(?P<year>20\d{2})\b",
    re.IGNORECASE,
)

_APPROX = re.compile(r"(?:~|approx\.?|about|around|circa|roughly)\s*$", re.IGNORECASE)


@dataclass(frozen=True)
class QuantityValue:
    raw_text: str
    original_value: str
    original_unit: str | None
    normalised_value: float | None
    normalised_unit: str | None
    precision: str
    value_status: str
    subject_key: str


@dataclass(frozen=True)
class TemporalValue:
    raw_text: str
    normalised: str
    precision: str
    subject_key: str
    certainty: str


def _subject_key(text: str, start: int) -> str:
    prefix = text[max(0, start - 60):start]
    words = re.findall(r"[A-Za-z][A-Za-z-]{2,}", prefix)
    return " ".join(words[-3:]).lower() or "value"


def _clean_value(raw: str) -> str:
    return raw.replace(",", "").replace("\u00a0", "")


def normalise_unit(value: float, unit: str | None) -> tuple[float | None, str | None]:
    """Convert inside one family only. Returns (None, None) when the unit is unknown."""
    if not unit:
        return value, None
    entry = _UNIT_LOOKUP.get(unit.strip().lower())
    if entry is None:
        return None, None
    factor, base, _family = entry
    return round(value * factor, 6), base


def _mask_dates(text: str) -> str:
    """Blank out date literals so 2026-03-12 is one date, not three numbers."""
    masked = text or ""
    for pattern in (_ISO_STAMP, _ISO_DATE, _DAY_MONTH_YEAR, _MONTH_YEAR):
        masked = pattern.sub(lambda match: " " * len(match.group(0)), masked)
    return masked


def quantities_in_text(text: str, *, limit: int = 25) -> list[QuantityValue]:
    results: list[QuantityValue] = []
    original = text or ""
    for match in _NUMBER.finditer(_mask_dates(original)):
        # Positions are preserved by masking, so the original literal is still quoted.
        raw_text = original[match.start():match.end()].strip()
        raw_value = match.group("value")
        unit = match.group("unit")
        if unit and unit.lower() not in _UNIT_LOOKUP:
            # A following ordinary word is not a unit. Keep the number without one.
            unit = None
        try:
            numeric = float(_clean_value(raw_value))
        except ValueError:
            continue
        if unit is None and numeric.is_integer() and 1900 <= numeric <= 2100:
            # A bare year is a date, not a measurement.
            continue
        normalised, base = normalise_unit(numeric, unit)
        prefix = text[max(0, match.start() - 12):match.start()]
        results.append(
            QuantityValue(
                raw_text=raw_text,
                original_value=raw_value,
                original_unit=unit,
                normalised_value=normalised,
                normalised_unit=base,
                precision="decimal" if "." in raw_value else "integer",
                value_status="uncertain" if _APPROX.search(prefix) else "present",
                subject_key=_subject_key(text, match.start())[:120],
            )
        )
        if len(results) >= limit:
            break
    return results


def temporals_in_text(text: str, *, limit: int = 10) -> list[TemporalValue]:
    results: list[TemporalValue] = []
    for match in _ISO_STAMP.finditer(text or ""):
        results.append(
            TemporalValue(
                raw_text=match.group(0),
                normalised=(
                    f"{match.group('year')}-{match.group('month')}-{match.group('day')}"
                    f"T{match.group('hour')}:{match.group('minute')}:00"
                ),
                precision="minute",
                subject_key=_subject_key(text, match.start())[:120],
                certainty="stated",
            )
        )
    for match in _ISO_DATE.finditer(text or ""):
        results.append(
            TemporalValue(
                raw_text=match.group(0),
                normalised=f"{match.group('year')}-{match.group('month')}-{match.group('day')}",
                precision="day",
                subject_key=_subject_key(text, match.start())[:120],
                certainty="stated",
            )
        )
    for match in _DAY_MONTH_YEAR.finditer(text or ""):
        results.append(
            TemporalValue(
                raw_text=match.group(0),
                normalised=(
                    f"{match.group('year')}-{_MONTHS[match.group('month').lower()]:02d}-"
                    f"{int(match.group('day')):02d}"
                ),
                precision="day",
                subject_key=_subject_key(text, match.start())[:120],
                certainty="stated",
            )
        )
    for match in _MONTH_YEAR.finditer(text or ""):
        results.append(
            TemporalValue(
                raw_text=match.group(0),
                normalised=f"{match.group('year')}-{_MONTHS[match.group('month').lower()]:02d}",
                precision="month",
                subject_key=_subject_key(text, match.start())[:120],
                certainty="uncertain",
            )
        )
    unique: dict[tuple[str, str], TemporalValue] = {}
    for item in results:
        unique.setdefault((item.raw_text.lower(), item.normalised), item)
    return list(unique.values())[:limit]
