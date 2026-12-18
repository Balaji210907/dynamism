"""Real parser checks for every format the registry claims as supported."""

from __future__ import annotations

from pathlib import Path

import pytest

from dynamism.errors import DynamismError, ErrorCode
from dynamism.services.ingestion.extract import extract_file, limits_from_settings
from dynamism.services.ingestion.registry import detect_format
from dynamism.services.ingestion.types import IngestionFailure


@pytest.fixture()
def limits(settings):
    return limits_from_settings(settings)


def _write(tmp_path: Path, name: str, data: bytes) -> Path:
    path = tmp_path / name
    path.write_bytes(data)
    return path


@pytest.mark.parametrize(
    "filename, builder, expected",
    [
        ("a.pdf", "pdf", "pdf"),
        ("a.docx", "docx", "docx"),
        ("a.xlsx", "xlsx", "xlsx"),
        ("a.pptx", "pptx", "pptx"),
        ("a.png", "png", "png"),
        ("a.wav", "wav", "wav"),
        ("a.mp4", "mp4", "mp4"),
        ("a.txt", None, "txt"),
        ("a.md", None, "md"),
        ("a.csv", None, "csv"),
        ("a.json", None, "json"),
        ("a.yaml", None, "yaml"),
        ("a.xml", None, "xml"),
        ("a.html", None, "html"),
        ("a.zip", None, "zip"),
    ],
)
def test_detection_uses_bytes_not_only_the_name(tmp_path, file_builders, filename, builder, expected) -> None:
    text_samples = {
        "a.txt": b"plain text content for detection",
        "a.md": b"# Heading\n\nText.",
        "a.csv": b"name,value\nalpha,1\n",
        "a.json": b'{"a": 1}',
        "a.yaml": b"name: value\n",
        "a.xml": b"<root><item>value</item></root>",
        "a.html": b"<!doctype html><html><body><p>Hello</p></body></html>",
        "a.zip": file_builders.zip({"note.txt": b"inside"}),
    }
    data = text_samples[filename] if builder is None else getattr(file_builders, builder)()
    path = _write(tmp_path, filename, data)
    detection = detect_format(path, filename=filename)
    assert detection.format.id == expected


def test_detection_rejects_disguised_and_legacy_files(tmp_path) -> None:
    disguised = _write(tmp_path, "notes.txt", b"%PDF-1.7\nnot really text")
    with pytest.raises(DynamismError) as exc:
        detect_format(disguised, filename="notes.txt")
    assert exc.value.code == ErrorCode.INVALID_FILE_SIGNATURE

    legacy = _write(tmp_path, "old.doc", b"\xd0\xcf\x11\xe0legacy")
    with pytest.raises(DynamismError) as exc:
        detect_format(legacy, filename="old.doc")
    assert exc.value.code == ErrorCode.UNSUPPORTED_FILE_TYPE


def test_pdf_pages_and_metadata(tmp_path, file_builders, limits) -> None:
    path = _write(tmp_path, "report.pdf", file_builders.pdf("Revenue grew twelve percent."))
    result = extract_file(path, format_id="pdf", filename="report.pdf", limits=limits)
    assert "Revenue grew twelve percent" in result.text
    assert result.structural["page_count"] == 1
    assert result.segments[0].page_number == 1
    assert result.method == "pypdf"
    assert result.warnings


def test_docx_structure_tables_and_metadata(tmp_path, file_builders, limits) -> None:
    path = _write(tmp_path, "report.docx", file_builders.docx())
    result = extract_file(path, format_id="docx", filename="report.docx", limits=limits)
    assert "Methodology" in result.text
    assert "Revenue grew twelve percent" in result.text
    assert result.structural["headings"] == 1
    assert result.structural["tables"] == 1
    assert result.metadata["title"] == "Quarterly report"
    assert any(segment.location_type == "heading" for segment in result.segments)
    assert any(segment.location_type == "table" for segment in result.segments)


def test_xlsx_preserves_sheets_rows_and_cells(tmp_path, file_builders, limits) -> None:
    path = _write(tmp_path, "revenue.xlsx", file_builders.xlsx())
    result = extract_file(path, format_id="xlsx", filename="revenue.xlsx", limits=limits)
    assert result.structural["sheets"][0]["name"] == "Revenue"
    assert result.structural["sheets"][0]["headers"] == ["Region", "Amount", "Delta"]
    row = next(segment for segment in result.segments if segment.row_number == 2)
    assert row.sheet_name == "Revenue"
    assert row.cell_reference == "A2:C2"
    assert row.meta["cells"][0]["A"]["value"] == "North"
    assert row.meta["cells"][2]["C"]["formula"] == "=B2-B2"


def test_pptx_preserves_slide_numbers_and_notes(tmp_path, file_builders, limits) -> None:
    path = _write(tmp_path, "deck.pptx", file_builders.pptx())
    result = extract_file(path, format_id="pptx", filename="deck.pptx", limits=limits)
    assert result.structural["slide_count"] == 1
    assert any("Findings" in segment.text for segment in result.segments)
    assert any(segment.slide_number == 1 for segment in result.segments)
    assert "pptx" in result.method


def test_structured_text_formats(tmp_path, limits) -> None:
    csv_path = _write(tmp_path, "data.csv", b"region,amount\nNorth,120\nSouth,80\n")
    csv = extract_file(csv_path, format_id="csv", filename="data.csv", limits=limits)
    assert csv.segments[0].row_number == 2
    assert "120" in csv.text

    json_path = _write(tmp_path, "data.json", b'{"region": {"north": 120, "south": 80}}')
    data = extract_file(json_path, format_id="json", filename="data.json", limits=limits)
    assert "north" in data.text and "120" in data.text

    bad_json = _write(tmp_path, "bad.json", b"{not json")
    with pytest.raises(IngestionFailure):
        extract_file(bad_json, format_id="json", filename="bad.json", limits=limits)


def test_media_manifests(tmp_path, file_builders, limits) -> None:
    image_path = _write(tmp_path, "picture.png", file_builders.png())
    image = extract_file(image_path, format_id="png", filename="picture.png", limits=limits)
    assert image.structural["width"] == 24 and image.structural["height"] == 18
    assert image.artifacts and image.artifacts[0].kind == "thumbnail"
    assert "Run understanding" in " ".join(image.warnings)

    audio_path = _write(tmp_path, "sound.wav", file_builders.wav())
    audio = extract_file(audio_path, format_id="wav", filename="sound.wav", limits=limits)
    assert audio.structural["duration_seconds"] == pytest.approx(1.0, abs=0.1)
    assert audio.segments[0].timestamp_end_ms and audio.segments[0].timestamp_end_ms >= 900

    video_path = _write(tmp_path, "clip.mp4", file_builders.mp4())
    video = extract_file(video_path, format_id="mp4", filename="clip.mp4", limits=limits)
    assert video.structural["duration_seconds"] == pytest.approx(5.0, abs=0.1)
    assert video.structural["kind"] == "video"


def test_archive_expansion_limits_and_traversal(tmp_path, file_builders, settings) -> None:
    from dynamism.services.ingestion.archive import expand_archive

    limits = limits_from_settings(settings)
    clean = _write(tmp_path, "clean.zip", file_builders.zip({"a.txt": b"hello"}))
    expansion = expand_archive(clean, settings=settings, limits=limits, workdir=tmp_path / "work", depth=0)
    try:
        assert len(expansion.files) == 1
        assert expansion.files[0].entry_name == "a.txt"
    finally:
        from dynamism.services.ingestion.archive import cleanup_expansion

        cleanup_expansion(expansion)

    evil = _write(tmp_path, "evil.zip", file_builders.zip({"../escape.txt": b"nope"}))
    with pytest.raises(Exception) as exc:
        expand_archive(evil, settings=settings, limits=limits, workdir=tmp_path / "work2", depth=0)
    assert getattr(exc.value, "code", None) == ErrorCode.ARCHIVE_SECURITY_REJECTION
    assert not (tmp_path / "escape.txt").exists()

    small = settings.model_copy(update={"max_archive_uncompressed_mb": 1})
    bomb = _write(tmp_path, "bomb.zip", file_builders.zip({"big.txt": b"0" * (2 * 1024 * 1024)}))
    with pytest.raises(Exception) as exc:
        expand_archive(bomb, settings=small, limits=limits, workdir=tmp_path / "work3", depth=0)
    assert getattr(exc.value, "code", None) == ErrorCode.ARCHIVE_SECURITY_REJECTION
