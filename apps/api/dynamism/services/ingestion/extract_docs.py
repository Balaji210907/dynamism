"""PDF, DOCX, XLSX, PPTX and EPUB extraction with page/slide/sheet traceability."""

from __future__ import annotations

import contextlib
import datetime as dt
import zipfile
from pathlib import Path
from typing import Any

from defusedxml import ElementTree as SafeET

from ...errors import ErrorCode
from .extract_text import (
    _decode_csv,
    _infer_type,
    extract_html,
)
from .types import ExtractionLimits, ExtractionResult, IngestionFailure, Segment


def _stringify(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, dt.datetime | dt.date | dt.time):
        return value.isoformat()
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


# ----------------------------------------------------------------------------- PDF
def extract_pdf(path: Path, *, limits: ExtractionLimits) -> ExtractionResult:
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError

    try:
        reader = PdfReader(str(path), strict=False)
        if reader.is_encrypted:
            try:
                unlocked = reader.decrypt("")
            except Exception:  # noqa: BLE001 - pypdf raises several crypto errors
                unlocked = 0
            if not unlocked:
                raise IngestionFailure(
                    ErrorCode.PASSWORD_PROTECTED,
                    "The PDF is password protected. Remove the password and upload it again.",
                )
        page_count = len(reader.pages)
    except IngestionFailure:
        raise
    except (PdfReadError, ValueError, OSError) as exc:
        raise IngestionFailure(ErrorCode.FILE_PARSE_FAILED, f"The PDF could not be opened: {type(exc).__name__}.") from exc

    metadata: dict[str, object] = {"page_count": page_count}
    if reader.metadata:
        for field, key in (
            ("title", "/Title"),
            ("author", "/Author"),
            ("subject", "/Subject"),
            ("creator", "/Creator"),
            ("producer", "/Producer"),
            ("created_at", "/CreationDate"),
        ):
            value = reader.metadata.get(key)
            if value:
                metadata[field] = str(value)[:500]

    segments: list[Segment] = []
    blocks: list[str] = []
    scanned_pages = 0
    warnings: list[str] = []
    for number, page in enumerate(reader.pages, start=1):
        limits.check_time()
        if len(segments) >= limits.max_segments:
            warnings.append("Page extraction stopped at the segment limit.")
            break
        try:
            text = (page.extract_text() or "").strip()
        except Exception as exc:  # noqa: BLE001 - one damaged page must not hide the rest
            warnings.append(f"Page {number} could not be read ({type(exc).__name__}).")
            continue
        if len(text) < 20:
            scanned_pages += 1
        segments.append(Segment(text=text[:20000], location_type="page", page_number=number))
        blocks.append(f"## Page {number}\n{text}" if text else f"## Page {number}")

    if page_count and scanned_pages / page_count >= 0.8:
        warnings.append(
            "Most pages contain little or no text. This looks like a scanned PDF. Run understanding to OCR its pages."
        )
    if not any(segment.text.strip() for segment in segments):
        warnings.append("No selectable text was found in this PDF.")
    warnings.append("Page-level layout and reading order are not preserved beyond extracted text order.")
    metadata["scanned_pages"] = scanned_pages
    return ExtractionResult(
        text="\n\n".join(blocks).strip(),
        method="pypdf",
        segments=segments,
        structural={"page_count": page_count, "scanned_pages": scanned_pages},
        warnings=warnings,
        metadata=metadata,
    )


# ---------------------------------------------------------------------------- DOCX
def _iter_docx_blocks(document: Any):
    from docx.oxml.table import CT_Tbl
    from docx.oxml.text.paragraph import CT_P
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    for child in document.element.body.iterchildren():
        if isinstance(child, CT_P):
            yield Paragraph(child, document)
        elif isinstance(child, CT_Tbl):
            yield Table(child, document)


def _docx_paragraph_text(paragraph: Any) -> str:
    parts = [paragraph.text]
    try:
        for link in paragraph.hyperlinks:
            if link.address and link.text and link.address not in paragraph.text:
                parts.append(f"[{link.text}]({link.address})")
    except Exception:  # noqa: BLE001 - older python-docx or odd XML
        pass
    return " ".join(part for part in parts if part).strip()


def extract_docx(path: Path, *, limits: ExtractionLimits) -> ExtractionResult:
    from docx import Document
    from docx.opc.exceptions import PackageNotFoundError

    try:
        document = Document(str(path))
    except (PackageNotFoundError, ValueError, KeyError, OSError, zipfile.BadZipFile) as exc:
        raise IngestionFailure(ErrorCode.FILE_PARSE_FAILED, f"The DOCX could not be opened: {type(exc).__name__}.") from exc

    segments: list[Segment] = []
    blocks: list[str] = []
    heading_stack: list[str] = []
    warnings: list[str] = []
    tables = 0
    images = 0

    for block in _iter_docx_blocks(document):
        limits.check_time()
        if len(segments) >= limits.max_segments:
            warnings.append("Body extraction stopped at the segment limit.")
            break
        if hasattr(block, "rows"):
            rows = []
            for row in block.rows[:60]:
                cells = [" ".join(paragraph.text for paragraph in cell.paragraphs).strip() for cell in row.cells]
                if any(cells):
                    rows.append(cells)
            if not rows:
                continue
            text = "\n".join(" | ".join(row) for row in rows)
            segments.append(
                Segment(
                    text=text[:20000],
                    location_type="table",
                    section_path=" > ".join(heading_stack)[:500] or None,
                    meta={"rows": len(rows), "ordinal": tables + 1},
                )
            )
            blocks.append(text)
            tables += 1
            continue

        try:
            style = block.style.name if block.style is not None else ""
        except Exception:  # noqa: BLE001
            style = ""
        text = _docx_paragraph_text(block)
        if not text:
            try:
                if getattr(block, "_p", None) is not None and block._p.xpath(".//pic:pic"):
                    images += 1
            except Exception:  # noqa: BLE001 - image detection is best effort
                pass
            continue
        if style.lower().startswith("heading"):
            level = 1
            digits = "".join(ch for ch in style if ch.isdigit())
            if digits:
                level = max(1, min(6, int(digits)))
            heading_stack = heading_stack[: level - 1] + [text]
            segments.append(
                Segment(text=text[:20000], location_type="heading", section_path=" > ".join(heading_stack)[:500])
            )
            blocks.append(f"{'#' * level} {text}")
            continue
        if style.lower().startswith("list"):
            text = f"- {text}"
        segments.append(
            Segment(
                text=text[:20000],
                location_type="list" if text.startswith("- ") else "paragraph",
                section_path=" > ".join(heading_stack)[:500] or None,
            )
        )
        blocks.append(text)

    header_texts: list[str] = []
    footer_texts: list[str] = []
    seen_headers: set[str] = set()
    for section in document.sections:
        for label, container, bucket in (
            ("header", section.header, header_texts),
            ("footer", section.footer, footer_texts),
        ):
            try:
                text = " ".join(p.text.strip() for p in container.paragraphs if p.text.strip())
            except Exception:  # noqa: BLE001
                continue
            if text and text not in seen_headers:
                seen_headers.add(text)
                bucket.append(text[:1000])
                segments.append(Segment(text=text[:1000], location_type=label))
    if not blocks:
        warnings.append("The document has no readable body text.")
    if images:
        warnings.append(f"{images} embedded image(s) are not described by ingestion. Run understanding to describe them.")
    warnings.append("Word layout, footnotes and comments are not extracted.")
    props = document.core_properties
    metadata = {
        "title": props.title or "",
        "author": props.author or "",
        "subject": props.subject or "",
        "keywords": props.keywords or "",
        "created_at": props.created.isoformat() if props.created else "",
        "modified_at": props.modified.isoformat() if props.modified else "",
        "last_modified_by": props.last_modified_by or "",
        "headers": header_texts,
        "footers": footer_texts,
    }
    return ExtractionResult(
        text="\n\n".join(blocks).strip(),
        method="python-docx",
        segments=segments,
        structural={
            "paragraphs": sum(1 for s in segments if s.location_type == "paragraph"),
            "headings": sum(1 for s in segments if s.location_type == "heading"),
            "tables": tables,
            "images": images,
        },
        warnings=warnings,
        metadata=metadata,
    )


# ---------------------------------------------------------------------------- XLSX
def _cell_text(value: Any) -> str:
    text = _stringify(value).strip()
    return text[:5000]


def extract_xlsx(path: Path, *, limits: ExtractionLimits) -> ExtractionResult:
    from openpyxl import load_workbook
    from openpyxl.utils import get_column_letter
    from openpyxl.utils.exceptions import InvalidFileException

    # The blob path has no .xlsx suffix, and openpyxl refuses extensionless paths.
    # File-like handles keep the read streaming and do not need a temporary copy.
    handles = []
    try:
        formula_handle = path.open("rb")
        handles.append(formula_handle)
        value_handle = path.open("rb")
        handles.append(value_handle)
        formulas_wb = load_workbook(formula_handle, read_only=True, data_only=False)
        values_wb = load_workbook(value_handle, read_only=True, data_only=True)
    except (InvalidFileException, ValueError, KeyError, OSError, zipfile.BadZipFile) as exc:
        for handle in handles:
            handle.close()
        raise IngestionFailure(ErrorCode.FILE_PARSE_FAILED, f"The workbook could not be opened: {type(exc).__name__}.") from exc

    segments: list[Segment] = []
    blocks: list[str] = []
    sheet_summaries: list[dict[str, object]] = []
    warnings: list[str] = []
    total_truncated = False

    for formula_ws, value_ws in zip(formulas_wb.worksheets, values_wb.worksheets, strict=False):
        limits.check_time()
        name = formula_ws.title
        max_row = min(formula_ws.max_row or 0, limits.max_rows + 1)
        max_col = min(formula_ws.max_column or 0, limits.max_columns)
        if max_row <= 0 or max_col <= 0:
            sheet_summaries.append({"name": name, "rows": 0, "columns": 0, "empty": True})
            warnings.append(f"Sheet {name!r} is empty.")
            continue
        formula_rows = list(
            formula_ws.iter_rows(min_row=1, max_row=max_row, min_col=1, max_col=max_col, values_only=True)
        )
        value_rows = list(
            value_ws.iter_rows(min_row=1, max_row=max_row, min_col=1, max_col=max_col, values_only=True)
        )
        header_index = next(
            (index for index, row in enumerate(formula_rows) if any(_cell_text(cell) for cell in row)),
            None,
        )
        if header_index is None:
            sheet_summaries.append({"name": name, "rows": 0, "columns": 0, "empty": True})
            continue
        header = formula_rows[header_index]
        headers = [
            _cell_text(header[index]) or f"Column {get_column_letter(index + 1)}"
            for index in range(max_col)
        ]
        data_rows = formula_rows[header_index + 1 :]
        columns = [
            {
                "name": headers[index],
                "reference": get_column_letter(index + 1),
                "inferred_type": _infer_type([_cell_text(row[index]) for row in data_rows[:200]]),
            }
            for index in range(max_col)
        ]
        sheet_lines = [f"## Sheet: {name}", "\t".join(headers)]
        sheet_segments = 0
        for offset, (formula_row, value_row) in enumerate(zip(data_rows, value_rows[header_index + 1 :], strict=False)):
            limits.check_time()
            if len(segments) >= limits.max_segments:
                total_truncated = True
                break
            row_number = header_index + offset + 2
            cells = []
            for index in range(max_col):
                formula_value = formula_row[index] if index < len(formula_row) else None
                cached = value_row[index] if index < len(value_row) else None
                formula = _cell_text(formula_value)
                value = _cell_text(cached) if cached is not None else formula
                cell: dict[str, object] = {"value": value}
                if formula.startswith("="):
                    cell["formula"] = formula
                cells.append({get_column_letter(index + 1): cell})
            text = " | ".join(
                str(next(iter(cell.values()))["value"]) for cell in cells
            )
            if not text.strip(" |"):
                continue
            segments.append(
                Segment(
                    text=text[:20000],
                    location_type="row",
                    sheet_name=name,
                    row_number=row_number,
                    cell_reference=f"A{row_number}:{get_column_letter(max_col)}{row_number}",
                    meta={"cells": cells},
                )
            )
            sheet_segments += 1
            sheet_lines.append("\t".join(str(next(iter(cell.values()))["value"]) for cell in cells))
            if len(value_rows) > limits.max_rows:
                total_truncated = True
        truncated_sheet = (formula_ws.max_row or 0) > limits.max_rows or (formula_ws.max_column or 0) > limits.max_columns
        if truncated_sheet:
            total_truncated = True
            warnings.append(f"Sheet {name!r} was truncated at the configured row or column limit.")
        blocks.extend(sheet_lines)
        sheet_summaries.append(
            {
                "name": name,
                "rows": len(data_rows),
                "columns": max_col,
                "headers": headers,
                "columns_detail": columns,
                "truncated": truncated_sheet,
            }
        )

    if total_truncated:
        warnings.append("Some workbook content was not extracted because of size limits.")
    try:
        formulas_wb.close()
        values_wb.close()
    except Exception:  # noqa: BLE001
        pass
    for handle in handles:
        with contextlib.suppress(OSError):
            handle.close()
    return ExtractionResult(
        text="\n\n".join(blocks).strip(),
        method="openpyxl",
        segments=segments,
        structural={"sheets": sheet_summaries, "truncated": total_truncated},
        warnings=warnings,
        metadata={"sheet_names": [sheet["name"] for sheet in sheet_summaries]},
        content_type="text/tab-separated-values",
    )


# ---------------------------------------------------------------------------- PPTX
def extract_pptx(path: Path, *, limits: ExtractionLimits) -> ExtractionResult:
    from pptx import Presentation
    from pptx.exc import PackageNotFoundError

    try:
        presentation = Presentation(str(path))
    except (PackageNotFoundError, ValueError, KeyError, OSError, zipfile.BadZipFile) as exc:
        raise IngestionFailure(ErrorCode.FILE_PARSE_FAILED, f"The presentation could not be opened: {type(exc).__name__}.") from exc

    segments: list[Segment] = []
    blocks: list[str] = []
    warnings: list[str] = []
    image_count = 0
    chart_count = 0
    table_count = 0

    for number, slide in enumerate(presentation.slides, start=1):
        limits.check_time()
        if len(segments) >= limits.max_segments:
            warnings.append("Slide extraction stopped at the segment limit.")
            break
        title = ""
        try:
            if slide.shapes.title is not None and slide.shapes.title.has_text_frame:
                title = slide.shapes.title.text.strip()
        except Exception:  # noqa: BLE001
            title = ""
        texts: list[str] = []
        tables: list[list[list[str]]] = []
        for shape in slide.shapes:
            if getattr(shape, "has_text_frame", False):
                text = shape.text_frame.text.strip()
                if text and text != title:
                    texts.append(text)
            if getattr(shape, "has_table", False):
                rows = []
                for row in shape.table.rows:
                    cells = [cell.text.strip() for cell in row.cells]
                    if any(cells):
                        rows.append(cells)
                if rows:
                    tables.append(rows)
                    table_count += 1
            try:
                from pptx.enum.shapes import MSO_SHAPE_TYPE

                if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                    image_count += 1
            except Exception:  # noqa: BLE001
                pass
            if getattr(shape, "has_chart", False):
                chart_count += 1
        notes = ""
        try:
            notes_frame = slide.notes_slide.notes_text_frame
            notes = notes_frame.text.strip() if notes_frame else ""
        except Exception:  # noqa: BLE001 - notes are optional
            notes = ""
        parts = [part for part in [title, *texts] if part]
        for rows in tables:
            parts.append("\n".join(" | ".join(row) for row in rows))
        slide_text = "\n\n".join(parts)
        segments.append(
            Segment(
                text=slide_text[:20000],
                location_type="slide",
                slide_number=number,
                meta={
                    "title": title,
                    "text_blocks": len(texts),
                    "tables": len(tables),
                    "notes": notes[:4000],
                    "image_count": image_count,
                },
            )
        )
        blocks.append(f"## Slide {number}{(': ' + title) if title else ''}\n{slide_text}" + (f"\n\nNotes: {notes}" if notes else ""))
        if notes:
            segments.append(Segment(text=notes[:20000], location_type="notes", slide_number=number))

    if image_count:
        warnings.append(f"{image_count} slide image(s) are referenced but not described by ingestion. Run understanding to describe them.")
    if chart_count:
        warnings.append(f"{chart_count} chart(s) are not read by ingestion. Run understanding to read chart data.")
    warnings.append("Animations, transitions and speaker audio are not extracted.")
    return ExtractionResult(
        text="\n\n".join(blocks).strip(),
        method="python-pptx",
        segments=segments,
        structural={
            "slide_count": len(presentation.slides),
            "text_blocks": sum(1 for s in segments if s.location_type == "slide"),
            "tables": table_count,
            "images": image_count,
            "charts": chart_count,
        },
        warnings=warnings,
        metadata={"slide_count": len(presentation.slides)},
    )


# ---------------------------------------------------------------------------- EPUB
def _safe_epub(path: Path, limits: ExtractionLimits) -> zipfile.ZipFile:
    try:
        archive = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError) as exc:
        raise IngestionFailure(ErrorCode.FILE_PARSE_FAILED, "The EPUB container is invalid.") from exc
    names = archive.namelist()
    if len(names) > 5000:
        archive.close()
        raise IngestionFailure(
            ErrorCode.ARCHIVE_SECURITY_REJECTION,
            "The EPUB contains too many entries.",
            security=True,
        )
    if "META-INF/encryption.xml" in names:
        archive.close()
        raise IngestionFailure(
            ErrorCode.PASSWORD_PROTECTED,
            "This EPUB uses DRM or encryption and cannot be read.",
            security=True,
        )
    total = 0
    for info in archive.infolist():
        limits.check_time()
        normalized = info.filename.replace("\\", "/")
        if normalized.startswith("/") or ".." in normalized.split("/"):
            archive.close()
            raise IngestionFailure(
                ErrorCode.ARCHIVE_SECURITY_REJECTION,
                "The EPUB contains an unsafe path.",
                security=True,
            )
        total += max(info.file_size, 0)
        if total > limits.max_chars * 8:
            archive.close()
            raise IngestionFailure(
                ErrorCode.ARCHIVE_SECURITY_REJECTION,
                "The EPUB expands beyond the configured limit.",
                security=True,
            )
    return archive


def extract_epub(path: Path, *, limits: ExtractionLimits) -> ExtractionResult:
    archive = _safe_epub(path, limits)
    try:
        try:
            container = SafeET.fromstring(archive.read("META-INF/container.xml"))
        except (KeyError, SafeET.ParseError) as exc:
            raise IngestionFailure(ErrorCode.FILE_PARSE_FAILED, "The EPUB container metadata is invalid.") from exc
        rootfile = container.find(".//{urn:oasis:names:tc:opendocument:xmlns:container}rootfile")
        if rootfile is None:
            raise IngestionFailure(ErrorCode.FILE_PARSE_FAILED, "The EPUB has no package document.")
        opf_path = rootfile.get("full-path")
        if not opf_path:
            raise IngestionFailure(ErrorCode.FILE_PARSE_FAILED, "The EPUB package path is missing.")
        opf = SafeET.fromstring(archive.read(opf_path))
        namespaces = {"opf": "http://www.idpf.org/2007/opf", "dc": "http://purl.org/dc/elements/1.1/"}
        metadata_element = opf.find("opf:metadata", namespaces)
        metadata: dict[str, object] = {}
        if metadata_element is not None:
            for key in ("title", "creator", "language", "publisher", "date", "identifier"):
                node = metadata_element.find(f"dc:{key}", namespaces)
                if node is not None and node.text:
                    metadata[key] = node.text.strip()[:500]
        manifest = opf.find("opf:manifest", namespaces)
        spine = opf.find("opf:spine", namespaces)
        if manifest is None or spine is None:
            raise IngestionFailure(ErrorCode.FILE_PARSE_FAILED, "The EPUB manifest or spine is missing.")
        items = {
            item.get("id"): item
            for item in manifest.findall("opf:item", namespaces)
            if item.get("id")
        }
        base = opf_path.rsplit("/", 1)[0] + "/" if "/" in opf_path else ""
        segments: list[Segment] = []
        blocks: list[str] = []
        warnings: list[str] = []
        chapter_count = 0
        for itemref in spine.findall("opf:itemref", namespaces)[:200]:
            limits.check_time()
            item = items.get(itemref.get("idref"))
            if item is None:
                continue
            media = (item.get("media-type") or "").lower()
            if "html" not in media and not (item.get("href") or "").lower().endswith((".xhtml", ".html", ".htm")):
                continue
            href = (item.get("href") or "").replace("\\", "/")
            full = f"{base}{href}"
            try:
                raw = archive.read(full)[: 8 * 1024 * 1024]
            except KeyError:
                warnings.append(f"A spine document is missing: {href}")
                continue
            chapter_count += 1
            result = extract_html(_decode_csv(raw), limits=limits)
            chapter_title = str(result.metadata.get("title") or f"Chapter {chapter_count}")
            prefix = f"Chapter {chapter_count}: {chapter_title}"
            for segment in result.segments:
                segment.section_path = f"{prefix} > {segment.section_path}"[:500] if segment.section_path else prefix
                segments.append(segment)
            blocks.append(f"## {prefix}\n{result.text}")
            if len(segments) >= limits.max_segments:
                warnings.append("Chapter extraction stopped at the segment limit.")
                break
        if not chapter_count:
            raise IngestionFailure(ErrorCode.FILE_PARSE_FAILED, "The EPUB has no readable chapters.")
        warnings.append("Images, styles and page layout from the EPUB are not extracted.")
        return ExtractionResult(
            text="\n\n".join(blocks).strip(),
            method="zipfile+bs4",
            segments=segments,
            structural={"chapters": chapter_count, "spine_items": len(spine.findall("opf:itemref", namespaces))},
            warnings=warnings,
            metadata=metadata,
        )
    finally:
        archive.close()

