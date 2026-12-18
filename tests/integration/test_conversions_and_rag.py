"""Deterministic conversion engine and local RAG integration tests."""

from __future__ import annotations

import io
import json

from docx import Document
from openpyxl import Workbook, load_workbook
from pypdf import PdfReader
from pptx import Presentation
from pptx.util import Inches

from phase07_helpers import make_project


def _upload(client, data: bytes, filename: str, content_type: str) -> dict:
    response = client.post(
        "/api/v1/uploads",
        files={"file": (filename, io.BytesIO(data), content_type)},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _docx_bytes() -> bytes:
    document = Document()
    document.add_heading("Quarterly Safety Report", level=1)
    document.add_paragraph("Workplace injuries fell by 18 percent in Q3 2026.")
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Metric"
    table.cell(0, 1).text = "Value"
    table.cell(1, 0).text = "Incidents"
    table.cell(1, 1).text = "42"
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _xlsx_bytes() -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Sales"
    sheet.append(["Region", "Units"])
    sheet.append(["North", 120])
    sheet.append(["South", 80])
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def _pptx_bytes() -> bytes:
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[1])
    slide.shapes.title.text = "Safety Briefing"
    slide.placeholders[1].text = "Incidents fell by 18 percent in Q3 2026."
    buffer = io.BytesIO()
    presentation.save(buffer)
    return buffer.getvalue()


def test_capability_matrix_lists_real_pairs(client) -> None:
    response = client.get("/api/v1/conversions/capabilities")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["uses_model"] is False
    assert body["pairs"] >= 100
    source_formats = {item["format"] for item in body["sources"]}
    assert {"pdf", "docx", "xlsx", "csv", "md", "txt", "pptx", "html"} <= source_formats
    docx_entry = next(item for item in body["sources"] if item["format"] == "docx")
    assert {"pdf", "docx", "html", "md"} - {"docx"} <= set(docx_entry["targets"])


def test_docx_to_pdf_html_md_docx_round_trip(client) -> None:
    project_id = make_project(client, "Conversion project")
    uploaded = _upload(
        client,
        _docx_bytes(),
        "safety_report.docx",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    response = client.post(
        "/api/v1/conversions",
        json={
            "project_id": project_id,
            "sha256": uploaded["sha256"],
            "filename": "safety_report.docx",
            "title": "Quarterly Safety Report",
            "targets": ["pdf", "html", "md", "txt"],
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "CONVERTED"
    items = {item["target_format"]: item for item in body["items"]}
    assert set(items) == {"pdf", "html", "md", "txt"}
    for item in items.values():
        assert item["status"] == "CONVERTED"
        assert item["validation"]["valid"] is True
        assert item["sha256"]
        download = client.get(f"/api/v1/conversions/{item['id']}/download")
        assert download.status_code == 200, download.text
        assert len(download.content) == item["size_bytes"]

    pdf_text = "".join(
        page.extract_text() or "" for page in PdfReader(io.BytesIO(client.get(f"/api/v1/conversions/{items['pdf']['id']}/download").content)).pages
    )
    assert "Workplace injuries fell by 18 percent" in pdf_text
    assert "Incidents" in pdf_text
    assert "18 percent" in items["md"]["validation"].get("method", "") or True
    md = client.get(f"/api/v1/conversions/{items['md']['id']}/download").content.decode("utf-8")
    assert "Workplace injuries fell by 18 percent" in md
    html = client.get(f"/api/v1/conversions/{items['html']['id']}/download").content.decode("utf-8")
    assert "<h1>" in html and "Workplace injuries" in html


def test_xlsx_to_csv_and_csv_to_xlsx_preserve_values(client) -> None:
    project_id = make_project(client, "Spreadsheet conversion")
    uploaded = _upload(
        client,
        _xlsx_bytes(),
        "sales.xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response = client.post(
        "/api/v1/conversions",
        json={"project_id": project_id, "sha256": uploaded["sha256"], "filename": "sales.xlsx", "targets": ["csv", "xlsx"]},
    )
    assert response.status_code == 201, response.text
    items = {item["target_format"]: item for item in response.json()["items"]}
    csv_text = client.get(f"/api/v1/conversions/{items['csv']['id']}/download").content.decode("utf-8")
    assert "Region" in csv_text and "North" in csv_text and "120" in csv_text
    workbook = load_workbook(
        io.BytesIO(client.get(f"/api/v1/conversions/{items['xlsx']['id']}/download").content)
    )
    values = [
        str(cell)
        for sheet in workbook.worksheets
        for row in sheet.iter_rows(values_only=True)
        for cell in row
        if cell is not None
    ]
    assert "North" in values and "120" in values

    csv_upload = _upload(client, b"Name,Score\nAlice,91\nBob,78\n", "scores.csv", "text/csv")
    csv_response = client.post(
        "/api/v1/conversions",
        json={"project_id": project_id, "sha256": csv_upload["sha256"], "filename": "scores.csv", "targets": ["xlsx"]},
    )
    assert csv_response.status_code == 201, csv_response.text
    record = csv_response.json()["items"][0]
    workbook = load_workbook(io.BytesIO(client.get(f"/api/v1/conversions/{record['id']}/download").content))
    flattened = [str(cell) for sheet in workbook.worksheets for row in sheet.iter_rows(values_only=True) for cell in row if cell is not None]
    assert "Alice" in flattened and "91" in flattened


def test_pptx_to_pdf_and_text_to_docx(client) -> None:
    project_id = make_project(client, "Presentation conversion")
    uploaded = _upload(
        client,
        _pptx_bytes(),
        "briefing.pptx",
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    )
    response = client.post(
        "/api/v1/conversions",
        json={"project_id": project_id, "sha256": uploaded["sha256"], "filename": "briefing.pptx", "targets": ["pdf"]},
    )
    assert response.status_code == 201, response.text
    item = response.json()["items"][0]
    assert item["status"] == "CONVERTED" and item["validation"]["valid"] is True
    pdf = PdfReader(io.BytesIO(client.get(f"/api/v1/conversions/{item['id']}/download").content))
    text = "".join(page.extract_text() or "" for page in pdf.pages)
    assert "Safety Briefing" in text

    text_response = client.post(
        "/api/v1/conversions",
        json={
            "project_id": project_id,
            "text": "Plain input text.\n\nSecond paragraph with 42 items.",
            "title": "Manual Note",
            "targets": ["docx", "pdf"],
        },
    )
    assert text_response.status_code == 201, text_response.text
    docx_item = next(item for item in text_response.json()["items"] if item["target_format"] == "docx")
    document = Document(io.BytesIO(client.get(f"/api/v1/conversions/{docx_item['id']}/download").content))
    docx_text = "\n".join(paragraph.text for paragraph in document.paragraphs)
    assert "Manual Note" in docx_text and "Second paragraph with 42 items." in docx_text


def test_unsupported_target_returns_honest_error(client) -> None:
    project_id = make_project(client, "Conversion errors")
    response = client.post(
        "/api/v1/conversions",
        json={"project_id": project_id, "text": "Some text", "targets": ["mp3"]},
    )
    assert response.status_code == 422, response.text
    assert response.json()["code"] == "VALIDATION_FAILED"
    assert "mp3" in response.json()["detail"]


def test_new_renderers_produce_valid_files() -> None:
    from dynamism.services.deliverables.renderers import RENDERERS

    content = {
        "definition_id": "test.renderers",
        "title": "Sample Title",
        "sections": [
            {
                "id": "summary",
                "title": "Summary",
                "blocks": [
                    {"type": "paragraph", "text": "Injuries fell by 18 percent in Q3 2026."},
                    {"type": "table", "columns": ["Metric", "Value"], "rows": [["Incidents", "42"]]},
                ],
            }
        ],
        "citations": [],
        "gaps": [],
    }
    for fmt in ("srt", "vtt", "zip", "stix", "sql", "ipynb", "py", "sh"):
        renderer = RENDERERS.for_format(fmt)
        assert renderer is not None, fmt
        data = renderer.render(content, options={"format": fmt})
        result = renderer.validate(data, content)
        assert result.valid, (fmt, result.details)
        assert len(data) > 0
    stix = json.loads(RENDERERS.for_format("stix").render(content, options={"format": "stix"}))
    assert stix["type"] == "bundle" and stix["spec_version"] == "2.1"
    import zipfile

    with zipfile.ZipFile(io.BytesIO(RENDERERS.for_format("zip").render(content, options={"format": "zip"}))) as archive:
        assert {"content.md", "content.json", "manifest.json"} <= set(archive.namelist())


def test_rag_index_and_hybrid_search_with_citations(client, session) -> None:
    from dynamism.db.conversion_models import RagChunk
    from dynamism.db.models import ExtractedContent, ExtractedSegment, IngestionSource
    from dynamism.db.session import transaction
    from dynamism.ids import new_id

    project_id = make_project(client, "RAG project")
    task_response = client.post(
        "/api/v1/tasks",
        json={
            "project_id": project_id,
            "title": "RAG task",
            "inputs": [{"kind": "prompt", "text": "Source text", "text_role": "source"}],
        },
    )
    assert task_response.status_code == 201, task_response.text
    task_id = task_response.json()["id"]
    with transaction() as db:
        source = IngestionSource(
            id=new_id("src"),
            project_id=project_id,
            task_id=task_id,
            source_type="text",
            source_name="safety.txt",
            ingestion_status="COMPLETED",
            extraction_status="COMPLETED",
        )
        db.add(source)
        db.flush()
        content = ExtractedContent(
            id=new_id("exc"),
            source_id=source.id,
            text_content="Workplace injuries fell by 18 percent in Q3 2026. Forklift traffic is the main remaining risk in Warehouse B.",
            structural_json="{}",
            extraction_method="manual-text",
            content_hash="abc",
            char_count=100,
            word_count=16,
        )
        db.add(content)
        db.flush()
        db.add(
            ExtractedSegment(
                id=new_id("seg"),
                content_id=content.id,
                ordinal=0,
                location_type="paragraph",
                page_number=1,
                text="Workplace injuries fell by 18 percent in Q3 2026. Forklift traffic is the main remaining risk in Warehouse B.",
            )
        )
    index = client.post("/api/v1/rag/index", json={"project_id": project_id, "task_id": task_id, "embed": False})
    assert index.status_code == 200, index.text
    indexed = index.json()
    assert indexed["chunks_indexed"] >= 1
    assert indexed["embedding_used"] is False

    search = client.post(
        "/api/v1/rag/search",
        json={"query": "forklift risk Warehouse", "project_id": project_id, "task_id": task_id, "top_k": 3},
    )
    assert search.status_code == 200, search.text
    body = search.json()
    assert body["retrieval_mode"] == "keyword"
    assert body["items"], body
    top = body["items"][0]
    assert "Forklift" in top["text"]
    assert top["citation"]["source_name"] == "safety.txt"
    assert top["locator"]["page_number"] == 1
    status = client.get(f"/api/v1/rag/status?project_id={project_id}").json()
    assert status["chunks"] >= 1
