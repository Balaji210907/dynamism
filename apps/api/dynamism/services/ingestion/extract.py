"""Extraction dispatcher and the one place where output caps are applied."""

from __future__ import annotations

from pathlib import Path

from ...config import Settings
from ...errors import ErrorCode
from .extract_docs import extract_docx, extract_epub, extract_pdf, extract_pptx, extract_xlsx
from .extract_media import extract_audio, extract_image, extract_video
from .extract_text import (
    decode_bytes,
    extract_csv,
    extract_html,
    extract_json,
    extract_markdown,
    extract_plain_text,
    extract_rtf,
    extract_xml,
    extract_yaml,
)
from .registry import BY_ID
from .types import ExtractionLimits, ExtractionResult, IngestionFailure, Segment

AUDIO_FORMATS = {"wav", "mp3", "m4a", "flac", "ogg"}
VIDEO_FORMATS = {"mp4", "mov", "mkv", "webm"}
IMAGE_FORMATS = {"png", "jpg", "webp", "tiff", "bmp"}
TEXT_FORMATS = {"txt", "md", "rtf", "html", "csv", "tsv", "json", "xml", "yaml"}


def limits_from_settings(settings: Settings) -> ExtractionLimits:
    return ExtractionLimits(
        max_chars=settings.max_extracted_chars,
        max_segments=settings.max_extracted_segments,
        max_rows=settings.max_sheet_rows,
        max_columns=settings.max_sheet_columns,
        timeout_seconds=settings.extraction_timeout_seconds,
    )


def _read_text_file(path: Path, max_bytes: int) -> str:
    with path.open("rb") as handle:
        data = handle.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise IngestionFailure(
            ErrorCode.FILE_TOO_LARGE,
            f"The text file exceeds the {max_bytes // (1024 * 1024)} MB read limit.",
        )
    return decode_bytes(data)


def extract_file(
    path: Path,
    *,
    format_id: str,
    filename: str,
    limits: ExtractionLimits,
) -> ExtractionResult:
    """Extract one validated file. The caller owns the temp/blob lifecycle."""
    spec = BY_ID.get(format_id)
    if spec is None:
        raise IngestionFailure(ErrorCode.UNSUPPORTED_FILE_TYPE, f"Unknown format id {format_id!r}.")
    if format_id == "zip":
        raise IngestionFailure(
            ErrorCode.UNSUPPORTED_FILE_TYPE,
            "ZIP archives are expanded by the ingestion service, not by a text extractor.",
        )
    max_text_bytes = min(limits.max_chars * 8, 256 * 1024 * 1024)

    if format_id == "pdf":
        result = extract_pdf(path, limits=limits)
    elif format_id == "docx":
        result = extract_docx(path, limits=limits)
    elif format_id == "xlsx":
        result = extract_xlsx(path, limits=limits)
    elif format_id == "pptx":
        result = extract_pptx(path, limits=limits)
    elif format_id == "epub":
        result = extract_epub(path, limits=limits)
    elif format_id == "html":
        result = extract_html(_read_text_file(path, max_text_bytes), limits=limits, title_fallback=filename)
    elif format_id == "txt":
        result = extract_plain_text(_read_text_file(path, max_text_bytes), limits=limits)
    elif format_id == "md":
        result = extract_markdown(_read_text_file(path, max_text_bytes), limits=limits)
    elif format_id == "rtf":
        result = extract_rtf(_read_text_file(path, max_text_bytes), limits=limits)
    elif format_id == "csv":
        result = extract_csv(path.read_bytes()[:max_text_bytes], limits=limits, sheet_name="csv")
    elif format_id == "tsv":
        result = extract_csv(
            path.read_bytes()[:max_text_bytes], limits=limits, delimiter="\t", sheet_name="tsv"
        )
    elif format_id == "json":
        result = extract_json(path.read_bytes()[:max_text_bytes], limits=limits)
    elif format_id == "yaml":
        result = extract_yaml(path.read_bytes()[:max_text_bytes], limits=limits)
    elif format_id == "xml":
        result = extract_xml(path.read_bytes()[:max_text_bytes], limits=limits)
    elif format_id in IMAGE_FORMATS:
        result = extract_image(path, limits=limits, filename=filename)
    elif format_id in AUDIO_FORMATS:
        result = extract_audio(path, limits=limits, filename=filename)
    elif format_id in VIDEO_FORMATS:
        result = extract_video(path, limits=limits, filename=filename, container=format_id)
    else:
        raise IngestionFailure(ErrorCode.UNSUPPORTED_FILE_TYPE, f"No extractor is available for {format_id}.")
    return apply_caps(result, limits)


def apply_caps(result: ExtractionResult, limits: ExtractionLimits) -> ExtractionResult:
    """Truncate loudly. Never drop content without a warning and a marker."""
    if len(result.text) > limits.max_chars:
        result.text = result.text[: limits.max_chars] + "\n\n[Content truncated at the configured character limit.]"
        result.warnings.append("The extracted text was truncated at the configured character limit.")
    if len(result.segments) > limits.max_segments:
        result.segments = result.segments[: limits.max_segments]
        result.warnings.append("Extracted segments were truncated at the configured segment limit.")
    total = 0
    kept: list[Segment] = []
    for segment in result.segments:
        total += len(segment.text)
        if total > limits.max_chars * 1.25:
            result.warnings.append("Segment text was truncated to stay within the extraction budget.")
            break
        kept.append(segment)
    result.segments = kept
    if not result.text.strip() and not result.segments:
        result.warnings.append("No text could be extracted from this source.")
    return result
