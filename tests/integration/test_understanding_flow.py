"""Phase 04 through the real API, database, storage, local OCR and worker."""

from __future__ import annotations

import io

from tests.integration.test_ingestion_flow import _drain, _file_input, _project, _task, _upload


def _source_observations(client, source_id: str) -> dict:
    response = client.get(f"/api/v1/sources/{source_id}/observations")
    assert response.status_code == 200, response.text
    return response.json()


def _task_observations(client, task_id: str) -> dict:
    response = client.get(f"/api/v1/tasks/{task_id}/observations")
    assert response.status_code == 200, response.text
    return response.json()


def _png_with_text(text: str = "DYNAMISM OCR 2026") -> bytes:
    from PIL import Image, ImageDraw

    image = Image.new("RGB", (900, 260), "white")
    draw = ImageDraw.Draw(image)
    draw.text((40, 70), text, fill="black", font_size=46)
    draw.text((40, 150), "Revenue: 120 units", fill="black", font_size=34)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _mp4_with_text() -> bytes:
    import tempfile
    from pathlib import Path

    import cv2
    import numpy as np

    path = Path(tempfile.gettempdir()) / "dynamism_understanding_probe.mp4"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 2.0, (420, 240))
    assert writer.isOpened(), "OpenCV MP4 writer is unavailable"
    for index in range(12):
        frame = np.full((240, 420, 3), 255, dtype=np.uint8)
        label = "SLIDE ONE" if index < 6 else "SLIDE TWO"
        cv2.putText(frame, label, (30, 120), cv2.FONT_HERSHEY_SIMPLEX, 1.3, (0, 0, 0), 3)
        writer.write(frame)
    writer.release()
    data = path.read_bytes()
    path.unlink(missing_ok=True)
    return data


def test_understanding_document_spreadsheet_image_audio(client, file_builders) -> None:
    project_id = _project(client, "Multimodal")
    docx = _upload(
        client,
        "report.docx",
        file_builders.docx(),
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        project_id,
    )
    xlsx = _upload(
        client,
        "revenue.xlsx",
        file_builders.xlsx(),
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        project_id,
    )
    png = _upload(client, "screen.png", _png_with_text(), "image/png", project_id)
    wav = _upload(client, "meeting.wav", file_builders.wav(), "audio/wav", project_id)
    task_id = _task(
        client,
        project_id,
        [
            {"kind": "prompt", "text": "Understand these files.", "text_role": "instruction"},
            _file_input(docx),
            _file_input(xlsx),
            _file_input(png),
            _file_input(wav),
        ],
    )
    assert client.post(f"/api/v1/tasks/{task_id}/start").status_code == 202
    _drain()
    assert client.get(f"/api/v1/tasks/{task_id}").json()["status"] == "PLANNED"

    response = client.post(f"/api/v1/tasks/{task_id}/understand", json={"force": False})
    assert response.status_code == 200, response.text
    assert response.json()["queued"] == 4
    _drain()

    sources = client.get(f"/api/v1/tasks/{task_id}/sources").json()["items"]
    by_name = {item["source_name"]: item for item in sources}
    doc = _source_observations(client, by_name["report.docx"]["id"])
    types = {item["observation_type"] for item in doc["items"]}
    assert {"document_structure", "document_summary", "section_summary", "numeric_fact"} <= types
    assert any(item["locator"].get("location_type") == "heading" for item in doc["items"])
    assert doc["latest_job"]["status"] == "SUCCEEDED"
    assert doc["adapters"]["capabilities"]["ocr"]["available"] is True

    sheet = _source_observations(client, by_name["revenue.xlsx"]["id"])
    profile = next(item for item in sheet["items"] if item["observation_type"] == "dataset_profile")
    assert profile["structured"]["row_count"] == 2
    assert profile["structured"]["sheet"] == "Revenue"
    assert profile["structured"]["formula_cells"] == 1
    assert profile["structured"]["column_count"] == 3
    table = next(item for item in sheet["items"] if item["observation_type"] == "table_structure")
    assert table["structured"]["header"]
    assert table["structured"]["rows"]
    assert "\t" in table["text"]
    assert any(item["observation_type"] == "data_anomaly" for item in sheet["items"])

    image = _source_observations(client, by_name["screen.png"]["id"])
    ocr = [item for item in image["items"] if item["observation_type"] == "ocr_text"]
    assert ocr, [item["observation_type"] for item in image["items"]]
    joined = " ".join(item["text"] for item in ocr).upper().replace(" ", "")
    assert "DYNAMISM" in joined
    assert all(item["confidence"] is not None for item in ocr)
    assert all(item["locator"].get("bbox") for item in ocr)
    semantics = [
        item
        for item in image["items"]
        if item["observation_type"] in {"image_description", "image_scene", "visual_semantics_unavailable"}
    ]
    assert semantics, [item["observation_type"] for item in image["items"]]
    # Every model or estimate row must name its model and stay unverified.
    for item in image["items"]:
        if item["evidence_class"] in {"model", "estimated"}:
            assert item["model_id"], item["observation_type"]
            assert item["validation_status"] in {"unvalidated", "candidate"}

    audio = _source_observations(client, by_name["meeting.wav"]["id"])
    audio_types = {item["observation_type"] for item in audio["items"]}
    assert "audio_metadata" in audio_types
    assert "audio_silence" in audio_types
    # Either a real transcript exists, or the adapter says speech is unavailable. Silence
    # must never become invented text.
    if "transcript" in audio_types:
        assert "transcript_segment" in audio_types
        assert "diarization" in audio_types or "diarization_unavailable" in audio_types
    else:
        assert "transcription_unavailable" in audio_types or "transcript_empty" in audio_types


def test_understanding_video_samples_frames_and_text(client) -> None:
    project_id = _project(client, "Video")
    video = _upload(client, "demo.mp4", _mp4_with_text(), "video/mp4", project_id)
    task_id = _task(client, project_id, [_file_input(video)])
    client.post(f"/api/v1/tasks/{task_id}/start")
    _drain()
    client.post(f"/api/v1/tasks/{task_id}/understand")
    _drain()

    sources = client.get(f"/api/v1/tasks/{task_id}/sources").json()["items"]
    payload = _source_observations(client, sources[0]["id"])
    types = {item["observation_type"] for item in payload["items"]}
    assert "video_metadata" in types
    if "video_frames" not in types:
        import pytest

        pytest.skip("OpenCV could not decode the generated MP4 in this environment.")
    frames = next(item for item in payload["items"] if item["observation_type"] == "video_frames")
    assert frames["structured"]["sampled"] >= 2
    assert {"transcription_unavailable", "transcript", "transcript_empty"} & types
    text_items = [item for item in payload["items"] if item["observation_type"] == "video_frame_text"]
    if text_items:
        assert any(item["locator"].get("timestamp_ms") is not None for item in text_items)


def test_cross_modal_candidates_and_idempotent_rerun(client) -> None:
    project_id = _project(client, "Cross modal")
    task_id = _task(
        client,
        project_id,
        [
            {"kind": "prompt", "text": "Revenue: 120. Contact owner@example.com", "text_role": "source"},
            {"kind": "prompt", "text": "Revenue: 130. Contact owner@example.com", "text_role": "source"},
        ],
    )
    client.post(f"/api/v1/tasks/{task_id}/start")
    _drain()
    client.post(f"/api/v1/tasks/{task_id}/understand")
    _drain()

    payload = _task_observations(client, task_id)
    cross = [item for item in payload["items"] if item["modality"] == "cross_modal"]
    assert any(item["observation_type"] == "cross_modal_link" for item in cross)
    discrepancy = [item for item in cross if item["observation_type"] == "discrepancy_candidate"]
    assert discrepancy
    assert all(item["validation_status"] == "candidate" for item in discrepancy)
    assert all(item["confidence"] is None for item in discrepancy)

    sources = client.get(f"/api/v1/tasks/{task_id}/sources").json()["items"]
    before = len([item for item in _source_observations(client, sources[0]["id"])["items"] if item["modality"] != "cross_modal"])
    response = client.post(f"/api/v1/sources/{sources[0]['id']}/understand", json={"force": True})
    assert response.status_code == 200
    _drain()
    after = len([item for item in _source_observations(client, sources[0]["id"])["items"] if item["modality"] != "cross_modal"])
    assert after == before


def _sapi_speech_wav(target) -> bool:
    """Make a real speech WAV with the Windows speech engine. Windows only."""
    import subprocess
    import sys
    import tempfile
    from pathlib import Path

    if sys.platform != "win32":
        return False
    script = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        f'$s.SetOutputToWaveFile("{target}"); '
        '$s.Speak("The quarterly revenue grew by twelve percent. North region led the growth."); '
        "$s.Dispose()"
    )
    script_path = Path(tempfile.gettempdir()) / "dynamism_tts_test.ps1"
    script_path.write_text(script, encoding="utf-8")
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script_path)],
            capture_output=True,
            timeout=120,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    finally:
        script_path.unlink(missing_ok=True)
    return result.returncode == 0 and Path(target).is_file() and Path(target).stat().st_size > 1000


def test_pptx_chart_data_is_read_as_numbers(client, file_builders) -> None:
    project_id = _project(client, "Charts")
    deck = _upload(
        client,
        "findings.pptx",
        file_builders.pptx_with_chart(),
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        project_id,
    )
    task_id = _task(client, project_id, [_file_input(deck)])
    client.post(f"/api/v1/tasks/{task_id}/start")
    _drain()
    assert client.post(f"/api/v1/tasks/{task_id}/understand").json()["queued"] == 1
    _drain()

    sources = client.get(f"/api/v1/tasks/{task_id}/sources").json()["items"]
    payload = _source_observations(client, sources[0]["id"])
    charts = [item for item in payload["items"] if item["observation_type"] == "chart_data"]
    assert charts, [item["observation_type"] for item in payload["items"]]
    chart = charts[0]
    assert chart["locator"]["slide_number"] == 1
    assert chart["structured"]["categories"] == ["North", "South", "West"]
    assert chart["structured"]["series"][0]["values"] == [120, 80, 60]
    assert chart["structured"]["chart_type"] == "COLUMN_CLUSTERED"
    assert chart["evidence_class"] == "deterministic"
    structure = next(item for item in payload["items"] if item["observation_type"] == "document_structure")
    assert structure["structured"]["chart_count"] == 1


def test_speech_transcription_with_timestamps(client, tmp_path) -> None:
    from dynamism.context import get_settings
    from dynamism.services.understanding.asr import model_available

    wav_path = tmp_path / "speech.wav"
    if not _sapi_speech_wav(wav_path):
        import pytest

        pytest.skip("No local Windows speech engine is available to make a speech fixture.")
    available, reason = model_available(get_settings())
    if not available:
        import pytest

        pytest.skip(f"No local ASR model is installed: {reason}")

    project_id = _project(client, "Speech")
    wav = _upload(client, "speech.wav", wav_path.read_bytes(), "audio/wav", project_id)
    task_id = _task(client, project_id, [_file_input(wav)])
    client.post(f"/api/v1/tasks/{task_id}/start")
    _drain()
    assert client.post(f"/api/v1/tasks/{task_id}/understand").json()["queued"] == 1
    _drain()

    sources = client.get(f"/api/v1/tasks/{task_id}/sources").json()["items"]
    payload = _source_observations(client, sources[0]["id"])
    types = {item["observation_type"] for item in payload["items"]}
    assert "transcript" in types, types
    assert "transcript_segment" in types, types
    assert "transcription_unavailable" not in types
    if "diarization" in types:
        assert "speaker_turn" in types
        assert "transcript_insights" in types
    else:
        assert "diarization_unavailable" in types
    segments = [item for item in payload["items"] if item["observation_type"] == "transcript_segment"]
    assert segments
    for segment in segments:
        assert isinstance(segment["locator"]["start_ms"], int)
        assert isinstance(segment["locator"]["end_ms"], int)
        assert segment["locator"]["end_ms"] >= segment["locator"]["start_ms"]
        assert segment["evidence_class"] == "model"
        assert segment["model_id"] == "faster-whisper-tiny.en"
        assert segment["validation_status"] == "unvalidated"
        assert segment["confidence_basis"] == "asr_avg_logprob"
        assert 0.0 < segment["confidence"] <= 1.0
    transcript = next(item for item in payload["items"] if item["observation_type"] == "transcript")
    assert len(transcript["text"].split()) >= 4
    assert transcript["structured"]["untrusted_content"] is True
    assert transcript["structured"]["language"] == "en"


def test_video_audio_transcription_with_timestamps(client, file_builders, tmp_path) -> None:
    from dynamism.context import get_settings
    from dynamism.services.understanding.asr import model_available

    wav_path = tmp_path / "video_speech.wav"
    if not _sapi_speech_wav(wav_path):
        import pytest

        pytest.skip("No local Windows speech engine is available to make a speech fixture.")
    available, reason = model_available(get_settings())
    if not available:
        import pytest

        pytest.skip(f"No local ASR model is installed: {reason}")

    project_id = _project(client, "Video speech")
    video = _upload(
        client,
        "talk.mp4",
        file_builders.mp4_with_audio(wav_path.read_bytes()),
        "video/mp4",
        project_id,
    )
    task_id = _task(client, project_id, [_file_input(video)])
    client.post(f"/api/v1/tasks/{task_id}/start")
    _drain()
    client.post(f"/api/v1/tasks/{task_id}/understand")
    _drain()

    sources = client.get(f"/api/v1/tasks/{task_id}/sources").json()["items"]
    payload = _source_observations(client, sources[0]["id"])
    speech = [item for item in payload["items"] if item["modality"] == "video" and item["observation_type"] == "transcript_segment"]
    if not speech:
        import pytest

        pytest.skip("This OpenCV/PyAV build did not decode the fixture audio track.")
    assert speech[0]["locator"]["start_ms"] >= 0
    assert speech[0]["locator"]["end_ms"] > speech[0]["locator"]["start_ms"]
    frames = [item for item in payload["items"] if item["observation_type"] == "video_frames"]
    assert frames, "frame sampling must still run for a video with audio"
    assert any(item["observation_type"] == "transcript" for item in payload["items"])


def test_scanned_pdf_pages_are_ocr_read(client, file_builders) -> None:
    project_id = _project(client, "Scanned")
    pdf = _upload(client, "scan.pdf", file_builders.scanned_pdf("SCANNED PAGE 2026"), "application/pdf", project_id)
    task_id = _task(client, project_id, [_file_input(pdf)])
    client.post(f"/api/v1/tasks/{task_id}/start")
    _drain()
    response = client.post(f"/api/v1/tasks/{task_id}/understand")
    assert response.json()["queued"] == 1, response.text
    _drain()

    sources = client.get(f"/api/v1/tasks/{task_id}/sources").json()["items"]
    payload = _source_observations(client, sources[0]["id"])
    types = {item["observation_type"] for item in payload["items"]}
    assert "document_structure" in types
    structure = next(item for item in payload["items"] if item["observation_type"] == "document_structure")
    assert structure["structured"]["pages_without_text"] == 1
    page_text = [item for item in payload["items"] if item["observation_type"] == "page_ocr_text"]
    assert page_text, types
    assert page_text[0]["locator"]["page_number"] == 1
    assert "SCANNED" in page_text[0]["text"].upper().replace(" ", "")
    blocks = [item for item in payload["items"] if item["observation_type"] == "ocr_text"]
    assert blocks and all(item["locator"].get("bbox") for item in blocks)
    assert all(item["locator"]["coordinate_space"] == "page_image_pixels" for item in blocks)
    assert all(item["model_id"] == "rapidocr-ppocr-onnx" for item in blocks)
    assert all(item["evidence_class"] == "extracted" for item in blocks)


def test_cancelled_understanding_job_stays_cancelled(client, file_builders) -> None:
    project_id = _project(client, "Cancel")
    png = _upload(client, "note.png", _png_with_text(), "image/png", project_id)
    task_id = _task(client, project_id, [_file_input(png)])
    client.post(f"/api/v1/tasks/{task_id}/start")
    _drain()
    sources = client.get(f"/api/v1/tasks/{task_id}/sources").json()["items"]
    source_id = sources[0]["id"]
    assert client.post(f"/api/v1/sources/{source_id}/understand").json()["queued"] == 1
    cancel = client.post(f"/api/v1/sources/{source_id}/cancel")
    assert cancel.status_code == 200, cancel.text
    _drain()

    payload = _source_observations(client, source_id)
    assert payload["items"] == []
    assert payload["latest_job"]["status"] == "CANCELLED"


def test_understanding_refuses_unready_source(client, file_builders) -> None:
    project_id = _project(client, "Unready")
    broken = _upload(client, "locked.pdf", file_builders.encrypted_pdf(), "application/pdf", project_id)
    task_id = _task(client, project_id, [_file_input(broken)])
    client.post(f"/api/v1/tasks/{task_id}/start")
    _drain()
    sources = client.get(f"/api/v1/tasks/{task_id}/sources").json()["items"]
    response = client.post(f"/api/v1/sources/{sources[0]['id']}/understand")
    assert response.status_code == 200
    assert response.json()["not_ready"] == 1
    assert response.json()["queued"] == 0
    payload = _source_observations(client, sources[0]["id"])
    assert payload["items"] == []
