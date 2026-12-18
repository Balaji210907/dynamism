"""The deterministic conversion engine.

Supported path: supported ingested formats -> intermediate content -> any supported
document output format. The engine never substitutes a model-generated summary for the
source content and never claims a conversion succeeded unless the output passes the
target renderer's reopen-and-check validator.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ...context import get_settings, get_store
from ...db.conversion_models import ConversionRecord
from ...db.models import ExtractedContent, ExtractedSegment, IngestionSource
from ...errors import DynamismError, ErrorCode
from ...ids import new_id
from ..deliverables.renderers import RENDERERS
from ..ingestion.extract import extract_file, limits_from_settings
from ..ingestion.registry import BY_ID, detect_format
from ..ingestion.types import ExtractionResult, Segment
from ..security import audit
from ..security.policy import Action, PolicyEnforcer
from ..storage.service import sanitize_filename

# Source formats with a real extractor that preserve readable content.
CONVERTIBLE_SOURCES: tuple[str, ...] = (
    "pdf",
    "docx",
    "txt",
    "md",
    "html",
    "rtf",
    "epub",
    "xlsx",
    "csv",
    "tsv",
    "json",
    "xml",
    "yaml",
    "pptx",
)
# Output formats that are meaningful for text/tabular content.
CONVERSION_TARGETS: tuple[str, ...] = (
    "md",
    "txt",
    "html",
    "pdf",
    "docx",
    "xlsx",
    "csv",
    "json",
    "yaml",
    "xml",
    "pptx",
)

MIME_TYPES = {
    "md": "text/markdown",
    "txt": "text/plain",
    "html": "text/html",
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "csv": "text/csv",
    "json": "application/json",
    "yaml": "application/yaml",
    "xml": "application/xml",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
}

LIMITATIONS = [
    "Conversion preserves extracted text, headings and table values, not original styling, images, footers or macros.",
    "PDF input uses the text layer; scanned pages need local OCR through the understanding pipeline first.",
    "PDF and PPTX output flatten visual layout into the document template.",
    "XLSX multi-sheet input becomes one CSV block per sheet separated by a blank line.",
    "Legacy .doc/.xls/.ppt, images, audio, video and archives are not conversion inputs.",
]


def _slug(value: str, *, fallback: str = "content") -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "_", (value or "").casefold()).strip("_")
    if not cleaned or cleaned[0].isdigit():
        cleaned = f"{fallback}_{cleaned}".strip("_")
    return cleaned[:48] or fallback


def capability_matrix() -> dict[str, Any]:
    targets = [fmt for fmt in CONVERSION_TARGETS if RENDERERS.supports_format(fmt)]
    sources = []
    for fmt in CONVERTIBLE_SOURCES:
        spec = BY_ID.get(fmt)
        if spec is None or spec.support not in {"full", "metadata"}:
            continue
        sources.append(
            {
                "format": fmt,
                "label": spec.label,
                "category": spec.category,
                "targets": [target for target in targets if target != fmt],
            }
        )
    return {
        "sources": sources,
        "targets": targets,
        "target_renderers": {
            fmt: (RENDERERS.for_format(fmt).id if RENDERERS.for_format(fmt) else None) for fmt in targets
        },
        "pairs": sum(len(item["targets"]) for item in sources),
        "operation": "file_format_conversion",
        "uses_model": False,
        "limitations": list(LIMITATIONS),
        "note": "Every listed pair has a deterministic extractor, intermediate representation, renderer and validator.",
    }


# --------------------------------------------------------------------------- IR builder
def _paragraphs(text: str, limit: int = 400) -> list[dict[str, Any]]:
    chunks = [part.strip() for part in re.split(r"\n\s*\n", text or "") if part.strip()]
    blocks = [{"type": "paragraph", "text": chunk[:20000]} for chunk in chunks[:limit]]
    if not blocks and (text or "").strip():
        blocks = [{"type": "paragraph", "text": (text or "").strip()[:20000]}]
    return blocks


def _table_from_row_segments(rows: list[ExtractedSegment], headers: list[str]) -> dict[str, Any] | None:
    if not rows:
        return None
    values: list[list[str]] = []
    for row in rows:
        try:
            meta = json.loads(row.meta_json or "{}")
        except ValueError:
            meta = {}
        cells_raw = meta.get("cells")
        values_row: list[str] = []
        if isinstance(cells_raw, list) and cells_raw:
            for cell in cells_raw:
                if isinstance(cell, dict):
                    value = next(iter(cell.values()), "")
                    if isinstance(value, dict):
                        value = value.get("value", "")
                    values_row.append("" if value is None else str(value))
                else:
                    values_row.append("" if cell is None else str(cell))
        else:
            values_row = [part.strip() for part in re.split(r"\s*\|\s*", row.text or "")]
        if any(item.strip() for item in values_row):
            values.append(values_row)
    if not values:
        return None
    width = max(len(item) for item in values)
    columns = [str(header) for header in headers][:width]
    while len(columns) < width:
        columns.append(f"Column {len(columns) + 1}")
    normalised = [item + [""] * (width - len(item)) for item in values]
    return {"type": "table", "columns": columns, "rows": normalised}


def _spreadsheet_sections(segments: list[ExtractedSegment], structural: dict[str, Any]) -> list[dict[str, Any]]:
    sheet_headers: dict[str, list[str]] = {}
    for sheet in structural.get("sheets") or []:
        if isinstance(sheet, dict) and sheet.get("name"):
            headers = sheet.get("headers") or [
                str(item.get("name") or "") for item in (sheet.get("columns_detail") or []) if isinstance(item, dict)
            ]
            sheet_headers[str(sheet["name"])] = [str(item) for item in headers if str(item)]
    default_headers = [
        str(item.get("name") or "")
        for item in (structural.get("columns") or [])
        if isinstance(item, dict) and item.get("name")
    ]
    grouped: dict[str, list[ExtractedSegment]] = {}
    for segment in segments:
        name = segment.sheet_name or "Sheet"
        grouped.setdefault(name, []).append(segment)
    sections: list[dict[str, Any]] = []
    used: set[str] = set()
    for index, (name, rows) in enumerate(grouped.items(), start=1):
        headers = sheet_headers.get(name) or default_headers
        table = _table_from_row_segments(rows, headers)
        title = name or f"Sheet {index}"
        section_id = _slug(title, fallback="sheet")
        while section_id in used:
            section_id = f"{section_id}_{index}"
        used.add(section_id)
        blocks = [table] if table else _paragraphs("\n\n".join(row.text for row in rows))
        sections.append({"id": section_id, "title": title, "blocks": blocks})
    return sections


def _segment_sections(segments: list[ExtractedSegment], source_format: str) -> list[dict[str, Any]]:
    sections: list[dict[str, Any]] = []
    used: set[str] = set()
    current: dict[str, Any] | None = None

    def start(title: str) -> dict[str, Any]:
        nonlocal current
        section_id = _slug(title, fallback="section")
        base = section_id
        counter = 2
        while section_id in used:
            section_id = f"{base}_{counter}"
            counter += 1
        used.add(section_id)
        current = {"id": section_id, "title": title[:200] or "Section", "blocks": []}
        sections.append(current)
        return current

    def ensure() -> dict[str, Any]:
        return current if current is not None else start("Content")

    if source_format == "pdf":
        pages: dict[int | None, list[ExtractedSegment]] = {}
        for segment in segments:
            pages.setdefault(segment.page_number, []).append(segment)
        for page, items in pages.items():
            section = start(f"Page {page}" if page is not None else "Content")
            section["blocks"] = _paragraphs("\n\n".join(item.text for item in items))
        return sections

    if source_format == "pptx":
        slides: dict[int | None, list[ExtractedSegment]] = {}
        for segment in segments:
            slides.setdefault(segment.slide_number, []).append(segment)
        for slide, items in slides.items():
            if all(item.location_type == "notes" for item in items):
                target = ensure()
                target["blocks"].append({"type": "paragraph", "text": "Speaker notes: " + "\n".join(item.text for item in items)})
                continue
            section = start(f"Slide {slide}" if slide is not None else "Slides")
            blocks = _paragraphs("\n\n".join(item.text for item in items))
            section["blocks"] = blocks
        return sections

    for segment in segments:
        text = (segment.text or "").strip()
        if not text:
            continue
        if segment.location_type == "heading":
            start(text[:160])
            continue
        blocks = ensure()["blocks"]
        try:
            meta = json.loads(segment.meta_json or "{}")
        except ValueError:
            meta = {}
        rows = meta.get("rows") if isinstance(meta, dict) else None
        if isinstance(rows, list) and rows and all(isinstance(row, list) for row in rows):
            header = [str(cell) for cell in rows[0]]
            blocks.append({"type": "table", "columns": header, "rows": rows[1:]})
        else:
            # Split long block text into readable paragraphs without dropping words.
            for block in _paragraphs(text):
                blocks.append(block)
    return sections


def build_content(
    result: ExtractionResult,
    *,
    title: str,
    source_format: str,
    source_name: str,
    source_id: str | None = None,
) -> dict[str, Any]:
    metadata = dict(result.metadata or {})
    doc_title = (title or str(metadata.get("title") or "") or Path(source_name or "Document").stem or "Document").strip()[:300]
    synthetic = [
        ExtractedSegment(
            id=f"tmp_{index}",
            content_id="tmp",
            ordinal=index,
            location_type=segment.location_type,
            page_number=segment.page_number,
            slide_number=segment.slide_number,
            sheet_name=segment.sheet_name,
            row_number=segment.row_number,
            cell_reference=segment.cell_reference,
            section_path=segment.section_path,
            timestamp_start_ms=segment.timestamp_start_ms,
            timestamp_end_ms=segment.timestamp_end_ms,
            text=segment.text,
            meta_json=json.dumps(segment.meta, default=str),
        )
        for index, segment in enumerate(result.segments, start=1)
    ]
    if source_format in {"xlsx", "csv", "tsv"}:
        sections = _spreadsheet_sections(synthetic, dict(result.structural or {}))
    elif synthetic:
        sections = _segment_sections(synthetic, source_format)
    else:
        sections = [{"id": "content", "title": "Content", "blocks": _paragraphs(result.text)}]
    if not sections:
        sections = [{"id": "content", "title": "Content", "blocks": _paragraphs(result.text)}]
    if not any(section.get("blocks") for section in sections):
        raise DynamismError(
            ErrorCode.VALIDATION_FAILED,
            422,
            "No convertible content",
            "The source has no extractable text or table content to convert.",
        )
    gaps = [{"section": "source", "reason": warning} for warning in result.warnings]
    return {
        "definition_id": f"conversion.{source_format}_to_format",
        "title": doc_title,
        "subtitle": f"Converted from {source_name or source_format}",
        "sections": sections,
        "citations": [],
        "gaps": gaps,
        "metadata": {
            "conversion": True,
            "uses_model": False,
            "source_format": source_format,
            "source_name": source_name,
            "source_id": source_id,
            "extraction_method": result.method,
            "warnings": list(result.warnings),
        },
    }


# --------------------------------------------------------------------------- source loading
def _load_ingested(session: Session, source: IngestionSource) -> tuple[ExtractionResult, str]:
    format_id = source.detected_format or ""
    content = session.execute(
        select(ExtractedContent).where(ExtractedContent.source_id == source.id)
    ).scalar_one_or_none()
    if content is not None:
        rows = list(
            session.execute(
                select(ExtractedSegment)
                .where(ExtractedSegment.content_id == content.id)
                .order_by(ExtractedSegment.ordinal)
            ).scalars()
        )
        try:
            structural = json.loads(content.structural_json or "{}")
        except ValueError:
            structural = {}
        try:
            warnings = json.loads(content.warnings_json or "[]")
        except ValueError:
            warnings = []
        result = ExtractionResult(
            text=content.text_content or "",
            method=content.extraction_method or "ingestion",
            segments=[
                Segment(
                    text=row.text,
                    location_type=row.location_type,
                    page_number=row.page_number,
                    slide_number=row.slide_number,
                    sheet_name=row.sheet_name,
                    row_number=row.row_number,
                    cell_reference=row.cell_reference,
                    section_path=row.section_path,
                    timestamp_start_ms=row.timestamp_start_ms,
                    timestamp_end_ms=row.timestamp_end_ms,
                    meta=json.loads(row.meta_json or "{}") if row.meta_json else {},
                )
                for row in rows
            ],
            structural=structural if isinstance(structural, dict) else {},
            warnings=warnings if isinstance(warnings, list) else [],
        )
        return result, format_id
    # Source was ingested before extraction output existed or is text-only; extract now.
    if source.source_type == "text":
        text = result_text = ""
        from ...db.models import TaskInput

        item = session.get(TaskInput, source.task_input_id) if source.task_input_id else None
        if item is not None:
            text = item.text_content or ""
            result_text = text
        segments = [Segment(text=part.strip(), location_type="paragraph") for part in re.split(r"\n\s*\n", text) if part.strip()]
        return ExtractionResult(text=result_text, method="manual-text", segments=segments), "txt"
    if source.content_hash:
        store = get_store()
        if store.has_blob(source.content_hash):
            filename = source.original_filename or source.source_name or "source"
            detection = detect_format(store.blob_path(source.content_hash), filename=filename)
            result = extract_file(
                store.blob_path(source.content_hash),
                format_id=detection.format.id,
                filename=filename,
                limits=limits_from_settings(get_settings()),
            )
            return result, detection.format.id
    raise DynamismError(
        ErrorCode.VALIDATION_FAILED,
        422,
        "Source not ready",
        "The source has no extracted content. Wait for ingestion to finish, then convert it.",
    )


def _validate_source_format(format_id: str) -> None:
    if format_id not in CONVERTIBLE_SOURCES:
        spec = BY_ID.get(format_id)
        label = spec.label if spec else format_id or "unknown"
        raise DynamismError(
            ErrorCode.UNSUPPORTED_FILE_TYPE,
            415,
            "Format conversion not supported",
            f"{label} is not a supported conversion input. Supported inputs: {', '.join(CONVERTIBLE_SOURCES)}.",
        )


# --------------------------------------------------------------------------- conversion
def record_to_dict(record: ConversionRecord) -> dict[str, Any]:
    def loads(raw: str | None, fallback: Any) -> Any:
        try:
            return json.loads(raw or "")
        except ValueError:
            return fallback

    return {
        "id": record.id,
        "conversion_id": record.id,
        "project_id": record.project_id,
        "task_id": record.task_id,
        "source_id": record.source_id,
        "source_name": record.source_name,
        "source_format": record.source_format,
        "target_format": record.target_format,
        "title": record.title,
        "status": record.status,
        "filename": record.filename,
        "mime_type": record.mime_type,
        "size_bytes": record.size_bytes,
        "sha256": record.sha256,
        "renderer_id": record.renderer_id,
        "validation": loads(record.validation_json, {}),
        "warnings": loads(record.warnings_json, []),
        "metadata": loads(record.metadata_json, {}),
        "created_at": record.created_at.isoformat() if record.created_at else None,
        "download_url": f"/api/v1/conversions/{record.id}/download" if record.status == "CONVERTED" else None,
        "note": "Deterministic format conversion. No AI model was used. Review before sharing.",
    }


def convert(
    session: Session,
    *,
    project_id: str,
    targets: list[str],
    source_id: str | None = None,
    task_id: str | None = None,
    sha256: str | None = None,
    filename: str | None = None,
    text: str | None = None,
    title: str = "",
    enforcer: PolicyEnforcer,
) -> list[ConversionRecord]:
    enforcer.enforce(Action.DELIVERABLE_WRITE, project_id=project_id)
    enforcer.enforce(Action.FILE_READ, project_id=project_id)
    if not targets:
        raise DynamismError(ErrorCode.VALIDATION_FAILED, 422, "No target format", "Choose at least one output format.")
    unique_targets: list[str] = []
    for target in targets:
        fmt = (target or "").strip().lower()
        if fmt not in CONVERSION_TARGETS:
            raise DynamismError(
                ErrorCode.VALIDATION_FAILED,
                422,
                "Unsupported target format",
                f"{target!r} is not a supported conversion output. Supported outputs: {', '.join(CONVERSION_TARGETS)}.",
            )
        if fmt not in unique_targets:
            unique_targets.append(fmt)
    provided = sum(1 for value in (source_id, sha256, text) if value)
    if provided != 1:
        raise DynamismError(
            ErrorCode.VALIDATION_FAILED,
            422,
            "One input source required",
            "Provide exactly one of source_id, an uploaded sha256 file, or text.",
        )

    source_name = filename or "text.txt"
    source_format = "txt"
    result: ExtractionResult
    if source_id:
        source = session.get(IngestionSource, source_id)
        if source is None or source.deleted_at is not None:
            raise DynamismError(ErrorCode.NOT_FOUND, 404, "Source not found", "No such ingestion source.")
        if source.project_id != project_id:
            raise DynamismError(ErrorCode.PROJECT_SCOPE_DENIED, 403, "Project scope denied", "The source belongs to another project.")
        if task_id and source.task_id != task_id:
            raise DynamismError(ErrorCode.VALIDATION_FAILED, 422, "Task mismatch", "The source does not belong to the given task.")
        if source.ingestion_status not in {"COMPLETED", "COMPLETED_WITH_WARNINGS"}:
            raise DynamismError(ErrorCode.CONFLICT, 409, "Source not ready", f"The source is {source.ingestion_status}, not ingested.")
        result, source_format = _load_ingested(session, source)
        source_name = source.original_filename or source.source_name or source_name
        task_id = source.task_id
        _validate_source_format(source_format)
    elif sha256:
        store = get_store()
        if len(sha256) != 64 or not store.has_blob(sha256):
            raise DynamismError(ErrorCode.VALIDATION_FAILED, 422, "File not uploaded", "Upload the file before converting it.")
        name = filename or "upload.bin"
        detection = detect_format(store.blob_path(sha256), filename=name)
        source_format = detection.format.id
        _validate_source_format(source_format)
        result = extract_file(
            store.blob_path(sha256),
            format_id=source_format,
            filename=name,
            limits=limits_from_settings(get_settings()),
        )
        source_name = name
    else:
        value = (text or "").strip()
        if not value:
            raise DynamismError(ErrorCode.VALIDATION_FAILED, 422, "Empty text", "Enter text to convert.")
        if len(value) > get_settings().max_text_chars:
            raise DynamismError(
                ErrorCode.FILE_TOO_LARGE,
                413,
                "Text too large",
                f"The text exceeds the {get_settings().max_text_chars} character limit.",
            )
        segments = [
            Segment(text=part.strip(), location_type="paragraph")
            for part in re.split(r"\n\s*\n", value)
            if part.strip()
        ]
        result = ExtractionResult(text=value, method="manual-text", segments=segments)
        source_name = filename or "text.txt"
        source_format = "txt"

    content = build_content(
        result,
        title=title,
        source_format=source_format,
        source_name=source_name,
        source_id=source_id,
    )
    store = get_store()
    stem = sanitize_filename(source_name or "document").rsplit(".", 1)[0] or "document"
    records: list[ConversionRecord] = []
    for target in unique_targets:
        renderer = RENDERERS.for_format(target)
        if renderer is None:
            raise DynamismError(
                ErrorCode.CAPABILITY_UNAVAILABLE,
                503,
                "Renderer unavailable",
                f"No operational renderer exists for {target}.",
            )
        data = renderer.render(content, options={"format": target, "include_notes": False})
        validation = renderer.validate(data, {**content, "_render_format": target})
        out_name = sanitize_filename(f"{stem}.{target}")
        mime = MIME_TYPES.get(target, "application/octet-stream")
        sha = None
        size = 0
        status = "CONVERTED" if validation.valid else "FAILED"
        if validation.valid:
            stored = store.store_bytes(data, filename=out_name, declared_mime=mime)
            sha = stored.sha256
            size = stored.size_bytes
        record = ConversionRecord(
            id=new_id("cnv"),
            project_id=project_id,
            task_id=task_id,
            source_id=source_id,
            source_name=source_name[:300],
            source_format=source_format,
            target_format=target,
            title=content["title"][:300],
            status=status,
            filename=out_name,
            mime_type=mime,
            size_bytes=size,
            sha256=sha,
            renderer_id=renderer.id,
            validation_json=json.dumps(validation.as_dict(), ensure_ascii=False, default=str),
            warnings_json=json.dumps(list(result.warnings), ensure_ascii=False),
            metadata_json=json.dumps(
                {
                    "source_chars": len(result.text or ""),
                    "sections": len(content.get("sections") or []),
                    "uses_model": False,
                },
                ensure_ascii=False,
            ),
        )
        session.add(record)
        records.append(record)
        audit.record(
            session,
            action="conversion.created",
            resource_type="conversion_record",
            resource_id=record.id,
            payload={
                "conversion_id": record.id,
                "project_id": project_id,
                "source_format": source_format,
                "target_format": target,
                "status": status,
                "sha256": sha,
            },
        )
    session.flush()
    return records


def get_record(session: Session, conversion_id: str, enforcer: PolicyEnforcer) -> ConversionRecord:
    record = session.get(ConversionRecord, conversion_id)
    if record is None:
        raise DynamismError(ErrorCode.NOT_FOUND, 404, "Conversion not found", "No such conversion record.")
    enforcer.enforce(Action.DELIVERABLE_READ, project_id=record.project_id)
    return record


def read_record_bytes(record: ConversionRecord, enforcer: PolicyEnforcer, session: Session) -> bytes:
    enforcer.enforce(Action.FILE_READ, project_id=record.project_id)
    if record.status != "CONVERTED" or not record.sha256:
        raise DynamismError(
            ErrorCode.NOT_FOUND,
            409,
            "Conversion not available",
            "This conversion did not produce a validated output file.",
        )
    store = get_store()
    if not store.has_blob(record.sha256):
        raise DynamismError(ErrorCode.STORAGE_UNAVAILABLE, 503, "Output missing", "The converted file is missing from local storage.")
    data = store.blob_path(record.sha256).read_bytes()
    import hashlib

    if hashlib.sha256(data).hexdigest() != record.sha256:
        raise DynamismError(ErrorCode.INTEGRITY_FAILED, 500, "Integrity check failed", "The stored output no longer matches its hash.")
    audit.record(
        session,
        action="conversion.downloaded",
        resource_type="conversion_record",
        resource_id=record.id,
        payload={"project_id": record.project_id, "sha256": record.sha256},
    )
    return data


def list_records(
    session: Session,
    enforcer: PolicyEnforcer,
    *,
    project_id: str | None = None,
    task_id: str | None = None,
    limit: int = 50,
) -> list[ConversionRecord]:
    enforcer.enforce(Action.DELIVERABLE_READ, project_id=project_id)
    statement = select(ConversionRecord).order_by(ConversionRecord.created_at.desc(), ConversionRecord.id.desc())
    if project_id:
        statement = statement.where(ConversionRecord.project_id == project_id)
    scope = enforcer.principal.project_scope
    if scope is not None:
        statement = statement.where(ConversionRecord.project_id.in_(sorted(scope)))
    if task_id:
        statement = statement.where(ConversionRecord.task_id == task_id)
    return list(session.execute(statement.limit(max(1, min(limit, 200)))).scalars().all())
