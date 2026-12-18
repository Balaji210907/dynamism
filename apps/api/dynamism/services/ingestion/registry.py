"""Extensible input format registry and content-based type detection.

The registry is the single source of truth for what Phase 03 accepts. A format is
listed as "full" only when an extractor exists and a test covers it. Legacy binary
formats (.doc, .xls, .ppt) are registered as unsupported: this machine has no reliable
converter, and we do not claim support we cannot deliver.
"""

from __future__ import annotations

import json
import mimetypes
import zipfile
from dataclasses import dataclass
from pathlib import Path

from ...errors import DynamismError, ErrorCode

SUPPORT_FULL = "full"
SUPPORT_METADATA = "metadata"
SUPPORT_UNSUPPORTED = "unsupported"


@dataclass(frozen=True)
class FormatSpec:
    id: str
    label: str
    category: str
    extensions: tuple[str, ...]
    mime_types: tuple[str, ...]
    parser: str
    extraction: str
    support: str
    limitations: tuple[str, ...] = ()
    max_mb: int | None = None
    security: tuple[str, ...] = ()

    @property
    def primary_extension(self) -> str:
        return self.extensions[0]

    @property
    def primary_mime(self) -> str:
        return self.mime_types[0]


FORMATS: tuple[FormatSpec, ...] = (
    FormatSpec(
        "pdf", "PDF", "document", (".pdf",), ("application/pdf",), "pypdf",
        "Page text, metadata and page count", SUPPORT_FULL,
        ("No OCR. Scanned pages are reported, not transcribed.", "Complex layout is flattened per page."),
        security=("signature", "page_limits"),
    ),
    FormatSpec(
        "docx", "Word document", "document", (".docx",),
        ("application/vnd.openxmlformats-officedocument.wordprocessingml.document",),
        "python-docx", "Headings, paragraphs, lists, tables, links and metadata", SUPPORT_FULL,
        ("Headers and footers are captured as metadata, not body text.",),
        security=("signature", "zip_container"),
    ),
    FormatSpec(
        "doc", "Legacy Word document", "document", (".doc",), ("application/msword",),
        "none", "Not available", SUPPORT_UNSUPPORTED,
        ("Legacy binary .doc needs an external converter. Save as .docx.",),
    ),
    FormatSpec(
        "txt", "Plain text", "document", (".txt",), ("text/plain",), "stdlib",
        "Paragraph text", SUPPORT_FULL, (),
    ),
    FormatSpec(
        "md", "Markdown", "document", (".md", ".markdown"), ("text/markdown",), "stdlib",
        "Headings, paragraphs and lists", SUPPORT_FULL, ("Raw Markdown is preserved.",),
    ),
    FormatSpec(
        "rtf", "Rich Text", "document", (".rtf",), ("application/rtf", "text/rtf"), "striprtf",
        "Plain text paragraphs", SUPPORT_FULL,
        ("Formatting, images and embedded objects are dropped.",),
    ),
    FormatSpec(
        "html", "HTML page", "document", (".html", ".htm"), ("text/html", "application/xhtml+xml"),
        "beautifulsoup4+lxml", "Readable main content, headings, tables, links and metadata",
        SUPPORT_FULL, ("Scripts, navigation, ads and cookie banners are removed.",),
        security=("script_removal",),
    ),
    FormatSpec(
        "epub", "EPUB book", "document", (".epub",), ("application/epub+zip",), "zipfile+bs4",
        "Chapters in reading order and book metadata", SUPPORT_FULL,
        ("DRM-protected books are rejected.",),
        security=("signature", "zip_container"),
    ),
    FormatSpec(
        "xlsx", "Excel workbook", "spreadsheet", (".xlsx",),
        ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",), "openpyxl",
        "Sheets, headers, rows, cell values and formulas", SUPPORT_FULL,
        ("Charts, drawings and pivot caches are not extracted.", "Very large sheets are row-capped."),
        security=("signature", "zip_container"),
    ),
    FormatSpec(
        "xls", "Legacy Excel workbook", "spreadsheet", (".xls",), ("application/vnd.ms-excel",),
        "none", "Not available", SUPPORT_UNSUPPORTED,
        ("Legacy .xls needs an external converter. Save as .xlsx.",),
    ),
    FormatSpec(
        "csv", "CSV", "spreadsheet", (".csv",), ("text/csv", "application/csv"), "stdlib",
        "Header row, typed cells and rows", SUPPORT_FULL, ("A single table is assumed.",),
    ),
    FormatSpec(
        "tsv", "TSV", "spreadsheet", (".tsv",), ("text/tab-separated-values",), "stdlib",
        "Header row, typed cells and rows", SUPPORT_FULL, (),
    ),
    FormatSpec(
        "json", "JSON", "structured", (".json",), ("application/json",), "stdlib",
        "Validated hierarchy and normalised text", SUPPORT_FULL,
        ("Extremely deep structures are summarised, with a warning.",),
    ),
    FormatSpec(
        "xml", "XML", "structured", (".xml",), ("application/xml", "text/xml"), "defusedxml",
        "Validated element hierarchy and text", SUPPORT_FULL,
        ("DTDs and external entities are refused.",), security=("safe_xml",),
    ),
    FormatSpec(
        "yaml", "YAML", "structured", (".yaml", ".yml"), ("application/yaml", "text/yaml"),
        "PyYAML", "Validated hierarchy and normalised text", SUPPORT_FULL,
        ("Unsafe YAML tags are refused.",), security=("safe_yaml",),
    ),
    FormatSpec(
        "pptx", "PowerPoint presentation", "presentation", (".pptx",),
        ("application/vnd.openxmlformats-officedocument.presentationml.presentation",), "python-pptx",
        "Slides, titles, text, tables and notes", SUPPORT_FULL,
        ("Images are referenced, not described. SmartArt is not read.",),
        security=("signature", "zip_container"),
    ),
    FormatSpec(
        "ppt", "Legacy PowerPoint presentation", "presentation", (".ppt",),
        ("application/vnd.ms-powerpoint",), "none", "Not available", SUPPORT_UNSUPPORTED,
        ("Legacy .ppt needs an external converter. Save as .pptx.",),
    ),
    FormatSpec(
        "png", "PNG image", "image", (".png",), ("image/png",), "pillow",
        "Dimensions, mode, EXIF metadata and a thumbnail", SUPPORT_METADATA,
        ("Ingestion stores metadata only. Run understanding for OCR and visual interpretation.",),
    ),
    FormatSpec(
        "jpg", "JPEG image", "image", (".jpg", ".jpeg"), ("image/jpeg",), "pillow",
        "Dimensions, mode, EXIF metadata and a thumbnail", SUPPORT_METADATA,
        ("Ingestion stores metadata only. Run understanding for OCR and visual interpretation.",),
    ),
    FormatSpec(
        "webp", "WebP image", "image", (".webp",), ("image/webp",), "pillow",
        "Dimensions, mode and a thumbnail", SUPPORT_METADATA,
        ("Animated frames are not described.",),
    ),
    FormatSpec(
        "tiff", "TIFF image", "image", (".tif", ".tiff"), ("image/tiff",), "pillow",
        "Dimensions, mode, tags and a thumbnail", SUPPORT_METADATA,
        ("Multi-page TIFF keeps only the first frame in the preview.",),
    ),
    FormatSpec(
        "bmp", "BMP image", "image", (".bmp",), ("image/bmp",), "pillow",
        "Dimensions, mode and a thumbnail", SUPPORT_METADATA, (),
    ),
    FormatSpec(
        "wav", "WAV audio", "audio", (".wav",), ("audio/wav", "audio/x-wav"), "wave+tinytag",
        "Duration, sample rate, channels and tags", SUPPORT_METADATA,
        ("Ingestion stores metadata only. Run understanding for speech recognition.",),
    ),
    FormatSpec(
        "mp3", "MP3 audio", "audio", (".mp3",), ("audio/mpeg",), "tinytag",
        "Duration, bitrate, channels and tags", SUPPORT_METADATA,
        ("Ingestion stores metadata only. Run understanding for speech recognition.",),
    ),
    FormatSpec(
        "m4a", "M4A audio", "audio", (".m4a",), ("audio/mp4", "audio/x-m4a"), "tinytag",
        "Duration, bitrate, channels and tags", SUPPORT_METADATA,
        ("Ingestion stores metadata only. Run understanding for speech recognition.",),
    ),
    FormatSpec(
        "flac", "FLAC audio", "audio", (".flac",), ("audio/flac",), "tinytag",
        "Duration, sample rate, channels and tags", SUPPORT_METADATA,
        ("Ingestion stores metadata only. Run understanding for speech recognition.",),
    ),
    FormatSpec(
        "ogg", "OGG audio", "audio", (".ogg", ".oga"), ("audio/ogg",), "tinytag",
        "Duration, bitrate and tags", SUPPORT_METADATA,
        ("Ingestion stores metadata only. Run understanding for speech recognition.",),
    ),
    FormatSpec(
        "mp4", "MP4 video", "video", (".mp4",), ("video/mp4",), "mp4-box",
        "Duration, dimensions and container metadata", SUPPORT_METADATA,
        ("Ingestion stores metadata only. Run understanding for scenes and frames.",),
    ),
    FormatSpec(
        "mov", "QuickTime video", "video", (".mov",), ("video/quicktime",), "mp4-box",
        "Duration, dimensions and container metadata", SUPPORT_METADATA,
        ("Ingestion stores metadata only. Run understanding for scenes and frames.",),
    ),
    FormatSpec(
        "mkv", "Matroska video", "video", (".mkv",), ("video/x-matroska",), "ebml",
        "Duration and container metadata", SUPPORT_METADATA,
        ("This build reads basic EBML duration only.",),
    ),
    FormatSpec(
        "webm", "WebM video", "video", (".webm",), ("video/webm",), "ebml",
        "Duration and container metadata", SUPPORT_METADATA,
        ("This build reads basic EBML duration only.",),
    ),
    FormatSpec(
        "zip", "ZIP archive", "archive", (".zip",), ("application/zip", "application/x-zip-compressed"),
        "zipfile", "Bounded expansion into child sources", SUPPORT_FULL,
        ("Only supported files inside the archive are ingested.",),
        security=("zip_traversal", "zip_bomb", "zip_symlink"),
    ),
)

BY_ID: dict[str, FormatSpec] = {spec.id: spec for spec in FORMATS}
BY_EXTENSION: dict[str, FormatSpec] = {}
for _spec in FORMATS:
    for _ext in _spec.extensions:
        BY_EXTENSION[_ext] = _spec


@dataclass(frozen=True)
class Detection:
    format: FormatSpec
    extension: str
    mime_type: str
    warnings: tuple[str, ...] = ()


def normalize_extension(filename: str) -> str:
    return Path(filename).suffix.lower()


def allowed_extensions() -> list[str]:
    return sorted(BY_EXTENSION)


def registry_payload() -> list[dict[str, object]]:
    return [
        {
            "id": spec.id,
            "label": spec.label,
            "category": spec.category,
            "extensions": list(spec.extensions),
            "mime_types": list(spec.mime_types),
            "parser": spec.parser,
            "extraction": spec.extraction,
            "support": spec.support,
            "limitations": list(spec.limitations),
            "max_mb": spec.max_mb,
            "security": list(spec.security),
        }
        for spec in FORMATS
    ]


def _reject(code: ErrorCode, detail: str) -> DynamismError:
    return DynamismError(code, 415, "File type rejected", detail)


def _looks_like_text(head: bytes) -> bool:
    if b"\x00" in head:
        return False
    try:
        head.decode("utf-8")
        return True
    except UnicodeDecodeError:
        try:
            head.decode("cp1252")
            return True
        except UnicodeDecodeError:
            return False


def _zip_kind(path: Path) -> str:
    try:
        with zipfile.ZipFile(path) as archive:
            names = set(archive.namelist())
            if "mimetype" in names:
                try:
                    if archive.read("mimetype").strip() == b"application/epub+zip":
                        return "epub"
                except (KeyError, RuntimeError):
                    pass
            if "[Content_Types].xml" in names:
                if any(name.startswith("word/") for name in names):
                    return "docx"
                if any(name.startswith("xl/") for name in names):
                    return "xlsx"
                if any(name.startswith("ppt/") for name in names):
                    return "pptx"
            return "zip"
    except (zipfile.BadZipFile, OSError) as exc:
        raise _reject(
            ErrorCode.INVALID_FILE_SIGNATURE, "The ZIP container is invalid or truncated."
        ) from exc


def _sniff_container(path: Path, head: bytes) -> tuple[str | None, str | None]:
    """Return (format id, matched signature note) from bytes, never from the name."""
    if head.startswith(b"%PDF-"):
        return "pdf", "%PDF-"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png", "PNG"
    if head.startswith(b"\xff\xd8\xff"):
        return "jpg", "JPEG"
    if head.startswith((b"II*\x00", b"MM\x00*")):
        return "tiff", "TIFF"
    if head.startswith(b"BM"):
        return "bmp", "BMP"
    if head.startswith(b"RIFF") and len(head) >= 12:
        kind = head[8:12]
        if kind == b"WEBP":
            return "webp", "RIFF/WEBP"
        if kind == b"WAVE":
            return "wav", "RIFF/WAVE"
        return None, None
    if head.startswith(b"fLaC"):
        return "flac", "FLAC"
    if head.startswith(b"OggS"):
        return "ogg", "OggS"
    if head.startswith(b"ID3") or head[:2] in {b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"}:
        return "mp3", "MPEG audio"
    if head.startswith(b"\x1aE\xdf\xa3"):
        return "webm", "EBML"
    if len(head) >= 12 and head[4:8] == b"ftyp":
        brand = head[8:12]
        if brand in {b"M4A ", b"M4B ", b"M4P "}:
            return "m4a", "ISO base media (M4A)"
        if brand in {b"qt  "}:
            return "mov", "QuickTime"
        return "mp4", "ISO base media"
    if head.startswith(b"PK\x03\x04"):
        return _zip_kind(path), "ZIP"
    if head.startswith(b"{\\rtf"):
        return "rtf", "RTF"
    lowered = head.lstrip()[:200].lower()
    if lowered.startswith((b"<!doctype html", b"<html", b"<?xml")):
        if lowered.startswith(b"<?xml"):
            return "xml", "XML"
        return "html", "HTML"
    return None, None


def _text_format_for_extension(extension: str) -> str | None:
    if extension in {".txt"}:
        return "txt"
    if extension in {".md", ".markdown"}:
        return "md"
    if extension in {".csv"}:
        return "csv"
    if extension in {".tsv"}:
        return "tsv"
    if extension in {".json"}:
        return "json"
    if extension in {".xml"}:
        return "xml"
    if extension in {".yaml", ".yml"}:
        return "yaml"
    if extension in {".html", ".htm"}:
        return "html"
    return None


def detect_format(path: Path, *, filename: str, declared_mime: str | None = None) -> Detection:
    """Identify a file from content, then enforce extension consistency.

    Raises ``DynamismError`` with a stable code when the file is unsupported, is a
    different type than its name claims, or is binary data disguised as text.
    """
    extension = normalize_extension(filename)
    spec = BY_EXTENSION.get(extension)
    if spec is None:
        raise _reject(
            ErrorCode.UNSUPPORTED_FILE_TYPE,
            f"Extension {extension or '(none)'} is not supported. See the format registry.",
        )
    if spec.support == SUPPORT_UNSUPPORTED:
        reason = " ".join(spec.limitations) or "This format has no reliable parser."
        raise DynamismError(ErrorCode.UNSUPPORTED_FILE_TYPE, 415, "Format not supported", reason)

    with path.open("rb") as handle:
        head = handle.read(8192)
    if not head:
        raise _reject(ErrorCode.INVALID_FILE_SIGNATURE, "The file is empty.")

    detected_id, note = _sniff_container(path, head)
    warnings: list[str] = []

    if detected_id is None:
        text_id = _text_format_for_extension(extension)
        if text_id is None:
            raise _reject(
                ErrorCode.INVALID_FILE_SIGNATURE,
                f"The bytes of {filename} do not match the expected signature for {extension}.",
            )
        if not _looks_like_text(head):
            raise _reject(
                ErrorCode.INVALID_FILE_SIGNATURE,
                f"{filename} looks like binary data, not text.",
            )
        suspected = _sniff_text_kind(head)
        if suspected and suspected != text_id and text_id not in {"txt"}:
            raise _reject(
                ErrorCode.INVALID_FILE_SIGNATURE,
                f"{filename} contains {suspected.upper()} data but uses the {extension} extension.",
            )
        detected_id = text_id
        note = "text"

    if detected_id == spec.id:
        resolved = spec
    else:
        # Alias groups must agree (jpg/jpeg, tiff/tif, html/htm, zip based types).
        detected_spec = BY_ID[detected_id]
        if extension in detected_spec.extensions:
            resolved = detected_spec
        else:
            raise _reject(
                ErrorCode.INVALID_FILE_SIGNATURE,
                f"{filename} contains {detected_spec.label} data ({note}) but is named {extension}.",
            )
        warnings.append(f"File signature reports {detected_spec.label}; the name uses another alias.")

    mime = spec.primary_mime
    guessed, _ = mimetypes.guess_type(f"x{extension}")
    if guessed:
        mime = guessed
    if declared_mime and declared_mime not in resolved.mime_types and declared_mime != mime:
        warnings.append(f"Declared media type {declared_mime!r} differs from the detected type.")
    return Detection(format=resolved, extension=extension, mime_type=mime, warnings=tuple(warnings))


def _sniff_text_kind(head: bytes) -> str | None:
    stripped = head.lstrip()
    if stripped.startswith(b"<?xml"):
        return "xml"
    if stripped.startswith((b"{", b"[")):
        try:
            json.loads(stripped.decode("utf-8", errors="strict"))
            return "json"
        except (ValueError, UnicodeDecodeError):
            return None
    return None


def validate_bytes(data: bytes, *, filename: str, declared_mime: str | None = None) -> Detection:
    """Convenience wrapper for tests and small in-memory sources."""
    import tempfile

    with tempfile.NamedTemporaryFile(delete=False, suffix=Path(filename).suffix) as handle:
        handle.write(data)
        temp_path = Path(handle.name)
    try:
        return detect_format(temp_path, filename=filename, declared_mime=declared_mime)
    finally:
        temp_path.unlink(missing_ok=True)
