"""Text, Markdown, RTF, HTML, CSV and structured-data extraction."""

from __future__ import annotations

import csv
import io
import json
import re
from typing import Any
from urllib.parse import urljoin

import yaml
from bs4 import BeautifulSoup
from defusedxml import ElementTree as SafeElementTree
from defusedxml.common import DefusedXmlException

from ...errors import ErrorCode
from .types import ExtractionLimits, ExtractionResult, IngestionFailure, Segment

_HEADING_TAGS = ("h1", "h2", "h3", "h4", "h5", "h6")
_BLOCK_TAGS = (*_HEADING_TAGS, "p", "li", "blockquote", "pre", "table")
_NOISE_TAGS = ("script", "style", "noscript", "iframe", "svg", "form", "template", "canvas")


def decode_bytes(data: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1", errors="replace")


def column_letter(index: int) -> str:
    """1 -> A, 27 -> AA. Matches spreadsheet cell references."""
    result = ""
    while index > 0:
        index, remainder = divmod(index - 1, 26)
        result = chr(65 + remainder) + result
    return result


def _section_path(stack: list[str]) -> str | None:
    if not stack:
        return None
    return " > ".join(stack)[:500]


def _html_metadata(soup: BeautifulSoup, base_url: str | None) -> dict[str, object]:
    def meta(*names: str) -> str | None:
        for name in names:
            tag = soup.find("meta", attrs={"name": name}) or soup.find("meta", attrs={"property": name})
            if tag and tag.get("content"):
                return str(tag["content"]).strip()
        return None

    title = meta("og:title", "twitter:title")
    if not title and soup.title and soup.title.string:
        title = soup.title.string.strip()
    canonical_tag = soup.find("link", rel=lambda value: value and "canonical" in value)
    canonical = canonical_tag.get("href") if canonical_tag else None
    if canonical and base_url:
        canonical = urljoin(base_url, str(canonical))
    return {
        "title": title or "",
        "description": meta("og:description", "description", "twitter:description") or "",
        "author": meta("author", "article:author", "og:article:author") or "",
        "published_at": meta("article:published_time", "datePublished", "og:published_time") or "",
        "site_name": meta("og:site_name") or "",
        "language": (soup.html.get("lang") if soup.html else None) or "",
        "canonical_url": canonical or "",
    }


def _choose_main(soup: BeautifulSoup) -> Any:
    best = None
    best_score = 0.0
    for node in soup.find_all(["article", "main", "section", "div"]):
        paragraphs = node.find_all("p")
        if not paragraphs:
            continue
        text_len = sum(len(p.get_text(" ", strip=True)) for p in paragraphs)
        link_len = sum(len(a.get_text(" ", strip=True)) for a in node.find_all("a"))
        score = text_len - (0.6 * link_len)
        if node.name in {"article", "main"}:
            score *= 1.25
        if score > best_score:
            best, best_score = node, score
    if best is not None and best_score >= 160:
        return best
    return soup.body or soup


def _inside_captured_block(element: Any, root: Any) -> bool:
    parent = element.parent
    while parent is not None and parent is not root:
        if getattr(parent, "name", None) in _BLOCK_TAGS:
            return True
        parent = parent.parent
    return False


def extract_html(
    raw: str,
    *,
    limits: ExtractionLimits,
    base_url: str | None = None,
    title_fallback: str = "",
) -> ExtractionResult:
    soup = BeautifulSoup(raw, "lxml")
    metadata = _html_metadata(soup, base_url)
    for tag in soup(_NOISE_TAGS):
        tag.decompose()

    root = _choose_main(soup)
    segments: list[Segment] = []
    blocks: list[str] = []
    tables: list[dict[str, object]] = []
    heading_stack: list[str] = []
    warnings: list[str] = []

    for element in root.find_all(list(_BLOCK_TAGS)):
        limits.check_time()
        if len(segments) >= limits.max_segments:
            warnings.append("Content was truncated at the segment limit.")
            break
        if _inside_captured_block(element, root):
            continue
        name = element.name
        if name in _HEADING_TAGS:
            level = int(name[1])
            text = element.get_text(" ", strip=True)
            if not text:
                continue
            heading_stack = heading_stack[: level - 1] + [text]
            segments.append(
                Segment(text=text, location_type="heading", section_path=_section_path(heading_stack))
            )
            blocks.append(f"{'#' * level} {text}")
            continue
        if name == "table":
            rows = []
            for row in element.find_all("tr")[:60]:
                cells = [cell.get_text(" ", strip=True) for cell in row.find_all(["th", "td"])]
                if cells:
                    rows.append(cells)
            if not rows:
                continue
            text = "\n".join(" | ".join(row) for row in rows)
            segments.append(
                Segment(
                    text=text[:20000],
                    location_type="table",
                    section_path=_section_path(heading_stack),
                    meta={"rows": len(rows), "columns": max(len(row) for row in rows)},
                )
            )
            blocks.append(text)
            if len(tables) < 20:
                tables.append({"section": _section_path(heading_stack), "rows": rows})
            continue
        text = element.get_text(" ", strip=True)
        if not text:
            continue
        if name == "li":
            text = f"- {text}"
        segments.append(
            Segment(
                text=text[:20000],
                location_type="list" if name == "li" else name,
                section_path=_section_path(heading_stack),
            )
        )
        blocks.append(text)

    if not blocks:
        fallback = (soup.body or soup).get_text("\n", strip=True)
        if fallback:
            segments.append(Segment(text=fallback[:20000], location_type="block"))
            blocks.append(fallback)
            warnings.append("No article structure was found; the visible page text was used.")

    links: list[dict[str, str]] = []
    for anchor in root.find_all("a", href=True):
        href = str(anchor["href"]).strip()
        if not href or href.lower().startswith(("javascript:", "data:")):
            continue
        if base_url:
            href = urljoin(base_url, href)
        if len(links) < 200:
            links.append({"text": anchor.get_text(" ", strip=True)[:200], "href": href[:2048]})

    text = "\n\n".join(blocks).strip()
    if len(text) < 40:
        warnings.append("Very little readable text was found on this page.")
    metadata["link_count"] = len(links)
    metadata["links"] = links
    structural = {"tables": tables, "headings": heading_stack, "block_count": len(segments)}
    if base_url and not metadata.get("canonical_url"):
        metadata["canonical_url"] = base_url
    if not metadata.get("title") and title_fallback:
        metadata["title"] = title_fallback
    return ExtractionResult(
        text=text,
        method="beautifulsoup4+lxml",
        segments=segments,
        structural=structural,
        warnings=warnings,
        metadata=metadata,
        content_type="text/markdown",
    )


def extract_plain_text(raw: str, *, limits: ExtractionLimits) -> ExtractionResult:
    segments: list[Segment] = []
    blocks: list[str] = []
    for part in re.split(r"\n\s*\n", raw):
        limits.check_time()
        text = part.strip()
        if not text:
            continue
        if len(segments) >= limits.max_segments:
            break
        segments.append(Segment(text=text[:20000], location_type="paragraph"))
        blocks.append(text)
    return ExtractionResult(
        text="\n\n".join(blocks).strip() or raw.strip(),
        method="stdlib-text",
        segments=segments,
        structural={"paragraphs": len(segments)},
        content_type="text/plain",
    )


def extract_markdown(raw: str, *, limits: ExtractionLimits) -> ExtractionResult:
    segments: list[Segment] = []
    blocks: list[str] = []
    heading_stack: list[str] = []
    current: list[str] = []

    def flush() -> None:
        text = "\n".join(current).strip()
        current.clear()
        if not text:
            return
        if len(segments) < limits.max_segments:
            segments.append(
                Segment(text=text[:20000], location_type="paragraph", section_path=_section_path(heading_stack))
            )
            blocks.append(text)

    for line in raw.splitlines():
        limits.check_time()
        match = re.match(r"^(#{1,6})\s+(.*)$", line)
        if match:
            flush()
            level = len(match.group(1))
            heading = match.group(2).strip()
            heading_stack = heading_stack[: level - 1] + [heading]
            if len(segments) < limits.max_segments:
                segments.append(
                    Segment(text=heading, location_type="heading", section_path=_section_path(heading_stack))
                )
                blocks.append(f"{'#' * level} {heading}")
            continue
        if not line.strip():
            flush()
            continue
        current.append(line)
    flush()
    return ExtractionResult(
        text=raw.strip(),
        method="stdlib-markdown",
        segments=segments,
        structural={"headings": heading_stack, "blocks": len(segments)},
        content_type="text/markdown",
    )


def extract_rtf(raw: str, *, limits: ExtractionLimits) -> ExtractionResult:
    from striprtf.striprtf import rtf_to_text

    try:
        text = rtf_to_text(raw, errors="ignore")
    except Exception as exc:  # striprtf raises several narrow errors
        raise IngestionFailure(ErrorCode.FILE_PARSE_FAILED, f"RTF parsing failed: {type(exc).__name__}.") from exc
    result = extract_plain_text(text, limits=limits)
    result.method = "striprtf"
    result.content_type = "text/plain"
    result.warnings.append("RTF formatting and embedded objects are not extracted.")
    return result


def _decode_csv(data: bytes) -> str:
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1", errors="replace")


def _infer_type(values: list[str]) -> str:
    sample = [value.strip() for value in values if value.strip()]
    if not sample:
        return "empty"
    if all(re.fullmatch(r"-?\d+", value) for value in sample):
        return "integer"
    try:
        [float(value) for value in sample]
        return "number"
    except ValueError:
        pass
    if all(value.lower() in {"true", "false", "yes", "no"} for value in sample):
        return "boolean"
    if all(re.fullmatch(r"\d{4}-\d{2}-\d{2}([ T].*)?", value) for value in sample[:5]):
        return "date"
    return "text"


def extract_csv(
    data: bytes,
    *,
    limits: ExtractionLimits,
    delimiter: str | None = None,
    sheet_name: str = "table",
) -> ExtractionResult:
    text = _decode_csv(data)
    if delimiter is None:
        try:
            delimiter = csv.Sniffer().sniff(text[:8192], delimiters=",;\t|").delimiter
        except csv.Error:
            delimiter = ","
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    rows: list[list[str]] = []
    truncated = False
    for index, row in enumerate(reader):
        limits.check_time()
        if index > limits.max_rows:
            truncated = True
            break
        rows.append([cell.strip()[:5000] for cell in row[: limits.max_columns]])
        if len(row) > limits.max_columns:
            truncated = True
    if not rows:
        raise IngestionFailure(ErrorCode.FILE_PARSE_FAILED, "The tabular file has no rows.")

    width = max(len(row) for row in rows)
    column_count = min(width, limits.max_columns)
    header = rows[0]
    headers = []
    for index in range(column_count):
        value = header[index] if index < len(header) else ""
        headers.append(value or f"Column {column_letter(index + 1)}")
    data_rows = rows[1:]
    columns = [
        {
            "name": headers[index],
            "reference": column_letter(index + 1),
            "inferred_type": _infer_type([row[index] for row in data_rows[:200] if index < len(row)]),
        }
        for index in range(column_count)
    ]

    segments: list[Segment] = []
    lines = ["\t".join(headers)]
    for offset, row in enumerate(data_rows[: limits.max_rows]):
        limits.check_time()
        if len(segments) >= limits.max_segments:
            truncated = True
            break
        row_number = offset + 2
        reference = f"A{row_number}:{column_letter(column_count)}{row_number}"
        segments.append(
            Segment(
                text=" | ".join(row),
                location_type="row",
                sheet_name=sheet_name,
                row_number=row_number,
                cell_reference=reference,
                meta={"cells": [{column_letter(i + 1): value} for i, value in enumerate(row)]},
            )
        )
        lines.append("\t".join(row))
    content = "\n".join(lines)
    warnings = ["Content was truncated at the configured row or column limit."] if truncated else []
    return ExtractionResult(
        text=content,
        method="stdlib-csv",
        segments=segments,
        structural={
            "sheet": sheet_name,
            "delimiter": delimiter,
            "row_count": len(data_rows),
            "column_count": column_count,
            "columns": columns,
            "truncated": truncated,
        },
        warnings=warnings,
        metadata={"headers": headers},
        content_type="text/tab-separated-values",
    )


def _json_type(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int | float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    return "object"


def _json_summary(value: Any) -> dict[str, object]:
    if isinstance(value, dict):
        return {"type": "object", "keys": [str(key)[:100] for key in list(value)[:100]], "size": len(value)}
    if isinstance(value, list):
        return {"type": "array", "size": len(value), "item_types": sorted({_json_type(item) for item in value[:100]})}
    return {"type": _json_type(value)}


def _json_leaves(value: Any, path: str, out: list[Segment], limit: int, depth: int = 0) -> None:
    if len(out) >= limit:
        return
    if isinstance(value, dict):
        if not value and depth < 12:
            out.append(Segment(text=f"{path}: {{}}", section_path=path, meta={"type": "object"}))
            return
        for key, child in list(value.items())[:limit]:
            _json_leaves(child, f"{path}.{key}", out, limit, depth + 1)
        return
    if isinstance(value, list):
        if not value:
            out.append(Segment(text=f"{path}: []", section_path=path, meta={"type": "array"}))
            return
        for index, child in enumerate(value[:limit]):
            _json_leaves(child, f"{path}[{index}]", out, limit, depth + 1)
        return
    rendered = json.dumps(value, ensure_ascii=False) if not isinstance(value, str) else value
    out.append(
        Segment(
            text=f"{path}: {rendered}"[:20000],
            section_path=path[:500],
            meta={"type": _json_type(value)},
        )
    )


def extract_json(data: bytes, *, limits: ExtractionLimits) -> ExtractionResult:
    try:
        value = json.loads(_decode_csv(data))
    except json.JSONDecodeError as exc:
        raise IngestionFailure(
            ErrorCode.FILE_PARSE_FAILED,
            f"JSON is invalid at line {exc.lineno}, column {exc.colno}.",
        ) from exc
    pretty = json.dumps(value, ensure_ascii=False, indent=2)
    segments: list[Segment] = []
    _json_leaves(value, "$", segments, min(500, limits.max_segments))
    warnings = []
    leaf_count = len(segments)
    if leaf_count >= min(500, limits.max_segments):
        warnings.append("The JSON structure was summarised after 500 leaf values.")
    return ExtractionResult(
        text=pretty,
        method="stdlib-json",
        segments=segments,
        structural=_json_summary(value),
        warnings=warnings,
        content_type="application/json",
    )


def extract_yaml(data: bytes, *, limits: ExtractionLimits) -> ExtractionResult:
    text = _decode_csv(data)
    try:
        documents = list(yaml.safe_load_all(text))
    except yaml.YAMLError as exc:
        raise IngestionFailure(ErrorCode.FILE_PARSE_FAILED, f"YAML is invalid: {exc.__class__.__name__}.") from exc
    warnings = []
    if len(documents) > 1:
        warnings.append("Only the first YAML document is normalised; all documents remain in the original file.")
    value = documents[0] if documents else None
    pretty = json.dumps(value, ensure_ascii=False, indent=2, default=str)
    segments: list[Segment] = []
    _json_leaves(value, "$", segments, min(500, limits.max_segments))
    return ExtractionResult(
        text=pretty,
        method="PyYAML-safe_load",
        segments=segments,
        structural=_json_summary(value),
        warnings=warnings,
        content_type="application/yaml",
    )


def extract_xml(data: bytes, *, limits: ExtractionLimits) -> ExtractionResult:
    try:
        root = SafeElementTree.fromstring(data)
    except DefusedXmlException as exc:
        raise IngestionFailure(
            ErrorCode.FILE_PARSE_FAILED,
            "The XML uses a forbidden DTD or external entity.",
            security=True,
        ) from exc
    except SafeElementTree.ParseError as exc:
        raise IngestionFailure(ErrorCode.FILE_PARSE_FAILED, f"XML is invalid: {exc}.") from exc

    segments: list[Segment] = []
    lines: list[str] = []
    counter = {"elements": 0, "depth": 0}

    def walk(element: Any, path: str, depth: int) -> None:
        limits.check_time()
        if counter["elements"] >= 5000 or len(segments) >= min(1000, limits.max_segments):
            return
        counter["elements"] += 1
        counter["depth"] = max(counter["depth"], depth)
        tag_path = f"{path}/{element.tag}"[:500]
        text = (element.text or "").strip()
        if text:
            segments.append(Segment(text=text[:20000], section_path=tag_path, location_type="element"))
            lines.append(f"{tag_path}: {text[:500]}")
        for child in list(element)[:500]:
            walk(child, tag_path, depth + 1)

    walk(root, "", 1)
    warnings = []
    if counter["elements"] >= 5000:
        warnings.append("The XML tree was summarised after 5000 elements.")
    return ExtractionResult(
        text="\n".join(lines).strip(),
        method="defusedxml",
        segments=segments,
        structural={
            "root": str(root.tag),
            "element_count": counter["elements"],
            "max_depth": counter["depth"],
            "truncated": counter["elements"] >= 5000,
        },
        warnings=warnings,
        content_type="application/xml",
    )
