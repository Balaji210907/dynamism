"""Phase 09 renderer tests: every operational renderer is reopened and checked.

The content used here is deterministic test fixture content, not a claim that the
local model produced it. It verifies the delivery contract: every active definition
renders all of its declared formats and each rendered file passes its own validator.
"""

from __future__ import annotations

import io
import json

from dynamism.paths import repo_root
from dynamism.services.deliverables.content import validate_content
from dynamism.services.deliverables.registry import load_deliverable_registry
from dynamism.services.deliverables.renderers import RENDERERS
from phase09_helpers import default_content

EVIDENCE_ID = "evd_test123"


def _registry():
    return load_deliverable_registry(repo_root())


def _render(definition, fmt: str, content: dict, options: dict | None = None):
    renderer = RENDERERS.for_format(fmt)
    assert renderer is not None, fmt
    opts = {"format": fmt, "include_notes": False, **(options or {})}
    data = renderer.render(content, options=opts)
    validation_content = dict(content)
    if fmt in {"png", "jpg", "jpeg"}:
        validation_content["_render_format"] = fmt
    result = renderer.validate(data, validation_content)
    return data, result, renderer


def test_every_active_definition_renders_and_validates_all_declared_formats() -> None:
    registry = _registry()
    active = [item for item in registry.all() if item.selectable]
    assert len(active) >= 25
    rendered_formats: set[str] = set()
    for item in active:
        definition = item.definition
        content = default_content(definition, EVIDENCE_ID)
        for fmt in definition.outputs.formats:
            data, result, renderer = _render(definition, fmt, content)
            assert result.valid, (definition.id, fmt, result.details)
            assert len(data) > 0, (definition.id, fmt)
            rendered_formats.add(fmt)
            # Claim/citation anchors survive rendering in every format.
            if fmt in {"md", "html", "txt", "json", "yaml", "csv", "xml", "docx", "pptx", "pdf", "svg"}:
                if fmt == "pdf":
                    from pypdf import PdfReader

                    text = "".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(data)).pages)
                    assert EVIDENCE_ID in text, (definition.id, fmt)
                elif fmt == "docx":
                    from docx import Document

                    text = "\n".join(p.text for p in Document(io.BytesIO(data)).paragraphs)
                    assert EVIDENCE_ID in text, (definition.id, fmt)
                elif fmt == "pptx":
                    from pptx import Presentation

                    presentation = Presentation(io.BytesIO(data))
                    text = "\n".join(
                        shape.text for slide in presentation.slides for shape in slide.shapes if getattr(shape, "has_text_frame", False)
                    )
                    assert EVIDENCE_ID in text, (definition.id, fmt)
                elif fmt == "xlsx":
                    from openpyxl import load_workbook

                    workbook = load_workbook(io.BytesIO(data))
                    text = "\n".join(
                        str(cell) for sheet in workbook.worksheets for row in sheet.iter_rows(values_only=True) for cell in row if cell is not None
                    )
                    assert EVIDENCE_ID in text, (definition.id, fmt)
                else:
                    assert EVIDENCE_ID in data.decode("utf-8"), (definition.id, fmt)
            assert renderer.id
    assert rendered_formats >= {"md", "pdf", "docx", "pptx", "xlsx", "png", "svg", "csv", "json", "yaml", "html", "txt"}


def test_every_active_definition_validates_structured_content() -> None:
    registry = _registry()
    active = [item for item in registry.all() if item.selectable]
    assert len(active) == 160
    for item in active:
        definition = item.definition
        content = default_content(definition, EVIDENCE_ID)
        result = validate_content(
            content,
            definition,
            config={"language": "en", "audience": "GENERAL_PUBLIC"},
            allowed_evidence_ids={EVIDENCE_ID},
            evidence_text_by_id={EVIDENCE_ID: "Revenue was 120 units at the close of March."},
        )
        assert result.valid, (definition.id, result.errors)


def test_pdf_pagination_and_text_extraction() -> None:
    registry = _registry()
    definition = registry.get("writ.technical_report").definition
    content = default_content(definition, EVIDENCE_ID)
    content["sections"][0]["blocks"] = [
        {
            "type": "paragraph",
            "kind": "direct_observation",
            "evidence_ids": [EVIDENCE_ID],
            "text": " ".join(["Revenue was 120 units at the close of March."] * 60),
        }
    ]
    data, result, _ = _render(definition, "pdf", content)
    assert result.valid, result.details
    assert result.details["pages"] > 1
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    assert len(reader.pages) == result.details["pages"]
    assert "Evidence references" in "".join(page.extract_text() or "" for page in reader.pages)


def test_pptx_slide_structure_and_notes_are_excluded_by_default() -> None:
    registry = _registry()
    definition = registry.get("pres.management_review").definition
    content = default_content(definition, EVIDENCE_ID)
    for section in content["sections"]:
        section["speaker_notes"] = "Hidden speaker note text."
    data, result, _ = _render(definition, "pptx", content)
    assert result.valid, result.details
    assert result.details["slides"] == 1 + len(definition.sections)
    assert result.details["notes_present"] is False

    from pptx import Presentation

    presentation = Presentation(io.BytesIO(data))
    assert all(slide.notes_slide.notes_text_frame.text.strip() == "" for slide in presentation.slides)
    titles = [slide.shapes.title.text for slide in presentation.slides if slide.shapes.title is not None]
    assert definition.name in titles[0] or "fixture" in titles[0]
    for section in definition.sections:
        assert section.title in titles

    with_notes, notes_result, _ = _render(definition, "pptx", content, {"include_notes": True})
    assert notes_result.details["notes_present"] is True
    reopened = Presentation(io.BytesIO(with_notes))
    notes = [slide.notes_slide.notes_text_frame.text for slide in reopened.slides if slide.has_notes_slide]
    assert "Hidden speaker note text." in notes


def test_docx_xlsx_xml_yaml_json_csv_are_structurally_valid() -> None:
    registry = _registry()
    definition = registry.get("dat.risk_matrix").definition
    content = default_content(definition, EVIDENCE_ID)
    for fmt in ("xlsx", "csv", "json", "yaml", "xml", "md", "html", "txt"):
        data, result, _ = _render(definition, fmt, content)
        assert result.valid, (fmt, result.details)
    xlsx_data, _, _ = _render(definition, "xlsx", content)
    from openpyxl import load_workbook

    workbook = load_workbook(io.BytesIO(xlsx_data))
    assert "Overview" in workbook.sheetnames
    assert any("Revenue" in str(cell) for sheet in workbook.worksheets for row in sheet.iter_rows(values_only=True) for cell in row if cell)

    json_data, _, _ = _render(definition, "json", content)
    assert json.loads(json_data.decode("utf-8"))["definition_id"] == definition.id

    docx_definition = registry.get("writ.technical_report").definition
    docx_content = default_content(docx_definition, EVIDENCE_ID)
    docx_data, docx_result, _ = _render(docx_definition, "docx", docx_content)
    assert docx_result.valid, docx_result.details
    from docx import Document

    document = Document(io.BytesIO(docx_data))
    assert document.core_properties.title == docx_content["title"]
    assert any("Evidence references" in p.text for p in document.paragraphs)


def test_html_escapes_untrusted_content() -> None:
    registry = _registry()
    definition = registry.get("soc.blog_post").definition
    content = default_content(definition, EVIDENCE_ID)
    content["sections"][0]["blocks"][0]["text"] = "<script>alert('x')</script> Revenue was 120 units."
    data, _, _ = _render(definition, "html", content)
    text = data.decode("utf-8")
    assert "<script>alert" not in text
    assert "&lt;script&gt;" in text
    assert "html" in text.lower()


def test_svg_and_raster_images_contain_real_drawing() -> None:
    registry = _registry()
    definition = registry.get("vis.process_diagram").definition
    content = default_content(definition, EVIDENCE_ID)
    svg_data, svg_result, _ = _render(definition, "svg", content)
    assert svg_result.valid, svg_result.details
    assert b"<svg" in svg_data and b"Detect" in svg_data and b"Respond" in svg_data

    png_data, png_result, _ = _render(definition, "png", content)
    assert png_result.valid, png_result.details
    assert png_data.startswith(b"\x89PNG\r\n\x1a\n")
    assert png_result.details["width"] == 1200

    jpg_data, jpg_result, _ = _render(definition, "jpg", content)
    assert jpg_result.valid, jpg_result.details
    assert jpg_data[:3] == b"\xff\xd8\xff"


def test_timeline_and_chart_visuals_render() -> None:
    registry = _registry()
    definition = registry.get("vis.timeline_infographic").definition
    content = default_content(definition, EVIDENCE_ID)
    content["sections"][0]["blocks"] = [
        {
            "type": "timeline",
            "kind": "source_derived_claim",
            "evidence_ids": [EVIDENCE_ID],
            "events": [
                {"when": "March", "label": "Revenue recorded", "detail": "120 units"},
                {"when": "April", "label": "Review", "detail": "Costs checked"},
            ],
        }
    ]
    for fmt in ("svg", "png", "pdf"):
        data, result, _ = _render(definition, fmt, content)
        assert result.valid, (fmt, result.details)

    chart_definition = registry.get("vis.comparison_chart").definition
    chart_content = default_content(chart_definition, EVIDENCE_ID)
    chart_content["sections"][0]["blocks"] = [
        {
            "type": "chart",
            "kind": "source_derived_claim",
            "evidence_ids": [EVIDENCE_ID],
            "chart_type": "bar",
            "labels": ["Revenue", "Costs"],
            "values": [120, 80],
        }
    ]
    for fmt in ("svg", "png"):
        data, result, _ = _render(chart_definition, fmt, chart_content)
        assert result.valid, (fmt, result.details)


def test_renderer_validation_detects_missing_content() -> None:
    registry = _registry()
    definition = registry.get("writ.executive_brief").definition
    content = default_content(definition, EVIDENCE_ID)
    renderer = RENDERERS.for_format("md")
    data = renderer.render(content, options={})
    tampered = default_content(definition, EVIDENCE_ID)
    tampered["title"] = "A different title"
    result = renderer.validate(data, tampered)
    assert result.valid is False
    assert "A different title" in result.details["missing"]
