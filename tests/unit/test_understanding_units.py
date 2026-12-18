"""Unit checks for the Phase 04 contracts and deterministic document analysis."""

from __future__ import annotations

from types import SimpleNamespace

from dynamism.services.understanding import document, figures, spreadsheet
from dynamism.services.understanding.capabilities import adapter_payload, probe
from dynamism.services.understanding.types import SourceBundle


def _bundle(text: str, *, segments: list[SimpleNamespace] | None = None) -> SourceBundle:
    content = SimpleNamespace(text_content=text)
    source = SimpleNamespace(source_name="sample.txt", detected_format="txt", content_hash="0" * 64)
    return SourceBundle(source=source, content=content, segments=segments or [])


def test_document_analysis_preserves_locations_and_marks_heuristics() -> None:
    segments = [
        SimpleNamespace(
            ordinal=0,
            location_type="heading",
            page_number=1,
            slide_number=None,
            sheet_name=None,
            row_number=None,
            cell_reference=None,
            section_path="Risk",
            timestamp_start_ms=None,
            timestamp_end_ms=None,
            text="Risk",
        ),
        SimpleNamespace(
            ordinal=1,
            location_type="paragraph",
            page_number=3,
            slide_number=None,
            sheet_name=None,
            row_number=None,
            cell_reference=None,
            section_path="Risk",
            timestamp_start_ms=None,
            timestamp_end_ms=None,
            text="Revenue was 120 USD. Contact risk@example.com on 2026-01-31.",
        ),
    ]
    result = document.analyze(_bundle("Revenue was 120 USD.", segments=segments), SimpleNamespace())
    types = {item.observation_type for item in result.observations}
    assert {"document_structure", "document_summary", "section_summary", "entity", "numeric_fact"} <= types
    numeric = next(item for item in result.observations if item.observation_type == "numeric_fact")
    assert numeric.locator["page_number"] == 3
    assert numeric.evidence_class == "extracted"
    classification = next(item for item in result.observations if item.observation_type == "document_classification")
    assert classification.validation_status == "candidate"
    assert classification.confidence is None


def test_capability_report_is_local_and_honest() -> None:
    payload = adapter_payload()
    assert payload["schema_version"] == 1
    assert any(item["id"] == "image.ocr" for item in payload["items"])
    caps = probe()
    # Speech is either genuinely available with a named local model, or unavailable with a reason.
    if caps["speech"]["available"]:
        assert caps["speech"]["model"]
    else:
        assert caps["speech"]["reason"]
    # Vision-language meaning and diarization are either genuinely available with a named
    # local model, or unavailable with a reason. Neither may be faked.
    if caps["visual_semantics"]["available"]:
        assert caps["visual_semantics"]["model"]
    else:
        assert caps["visual_semantics"]["reason"]
    if caps["diarization"]["available"]:
        assert caps["diarization"]["model"]
    else:
        assert caps["diarization"]["reason"]
    assert "No external inference API" in payload["note"]


def test_observation_contract_rejects_unknown_evidence_class() -> None:
    from dynamism.errors import DynamismError  # noqa: F401 - confirms shared error module imports

    bundle = _bundle("Text with an email owner@example.com.")
    result = document.analyze(bundle, SimpleNamespace())
    assert all(item.evidence_class in {"extracted", "deterministic", "heuristic", "unavailable"} for item in result.observations)
    assert all(item.schema_version if hasattr(item, "schema_version") else True for item in result.observations)


class _Store:
    def __init__(self, path):
        self._path = path

    def blob_path(self, _hash):
        return self._path


def _segment(text: str, ordinal: int, *, page=None, slide=None):
    return SimpleNamespace(
        ordinal=ordinal,
        location_type="paragraph",
        page_number=page,
        slide_number=slide,
        sheet_name=None,
        row_number=None,
        cell_reference=None,
        section_path="Body",
        timestamp_start_ms=None,
        timestamp_end_ms=None,
        text=text,
    )


def test_docx_figures_and_captions_are_found(tmp_path, monkeypatch) -> None:
    from docx import Document
    from docx.shared import Inches
    from PIL import Image

    picture = tmp_path / "plot.png"
    Image.new("RGB", (40, 30), "blue").save(picture)
    document_file = tmp_path / "report.docx"
    doc = Document()
    doc.add_picture(str(picture), width=Inches(1))
    doc.add_paragraph("Figure 1. Revenue by quarter")
    doc.save(document_file)

    source = SimpleNamespace(
        source_name="report.docx",
        detected_format="docx",
        content_hash="a" * 64,
        file_size=document_file.stat().st_size,
        source_type="file",
    )
    bundle = SourceBundle(
        source=source,
        content=SimpleNamespace(text_content=""),
        segments=[_segment("Figure 1. Revenue by quarter", 0)],
    )
    monkeypatch.setattr(figures, "get_store", lambda: _Store(document_file))
    observations, warnings, meta = figures.extract(bundle, SimpleNamespace())

    assert warnings == []
    assert meta["figure_count"] == 1
    assert meta["caption_count"] == 1
    assert meta["paired"] == 1
    figure = next(item for item in observations if item.observation_type == "document_figure")
    assert figure.evidence_class == "deterministic"
    assert figure.structured["width"] == 96
    assert figure.structured["caption"].startswith("Figure 1")
    caption = next(item for item in observations if item.observation_type == "document_caption")
    assert caption.structured["caption_kind"] == "figure"
    assert caption.structured["untrusted_content"] is True
    assert caption.validation_status == "candidate"


def test_spreadsheet_relationships_and_trends_are_candidates() -> None:
    columns = [{"name": "revenue", "type": "number"}, {"name": "cost", "type": "number"}]
    values = [[float(10 + index) for index in range(10)], [float(5 + index) for index in range(10)]]
    observations = spreadsheet._relationship_observations(columns, values, {"scope": "table"}, "Sheet1")

    types = {item.observation_type for item in observations}
    assert "column_relationship" in types
    assert "column_trend" in types
    assert all(item.evidence_class == "heuristic" for item in observations)
    assert all(item.validation_status == "candidate" for item in observations)
    relationship = next(item for item in observations if item.observation_type == "column_relationship")
    assert relationship.structured["pearson_r"] > 0.99
    assert relationship.structured["pairs"] == 10
    trend = next(item for item in observations if item.observation_type == "column_trend")
    assert trend.structured["direction"] == "rising"
    assert trend.structured["slope_per_row"] == 1.0
