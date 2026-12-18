"""Phase 04 model-backed modalities through the real API, worker and local models.

These tests need the local vision-language model and the local diarization models. They
skip with a reason when a model is absent, so a fresh checkout without weights still runs
the rest of the suite.
"""

from __future__ import annotations

import io
import wave
from pathlib import Path

from tests.integration.test_ingestion_flow import _drain, _file_input, _project, _task, _upload


def _observations(client, source_id: str) -> dict:
    response = client.get(f"/api/v1/sources/{source_id}/observations")
    assert response.status_code == 200, response.text
    return response.json()


def _source_for(client, task_id: str) -> dict:
    sources = client.get(f"/api/v1/tasks/{task_id}/sources").json()["items"]
    assert sources
    return _observations(client, sources[0]["id"])


def _understand(client, name: str, data: bytes, mime: str) -> dict:
    project_id = _project(client, f"Model-backed {name}")
    upload = _upload(client, name, data, mime, project_id)
    task_id = _task(client, project_id, [_file_input(upload)])
    client.post(f"/api/v1/tasks/{task_id}/start")
    _drain()
    response = client.post(f"/api/v1/tasks/{task_id}/understand")
    assert response.status_code == 200, response.text
    _drain()
    return _source_for(client, task_id)


def _shape_png() -> bytes:
    from PIL import Image, ImageDraw

    image = Image.new("RGB", (640, 400), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle([60, 140, 280, 320], fill=(40, 90, 200))
    draw.ellipse([360, 160, 520, 320], fill=(220, 70, 60))
    draw.text((60, 60), "PROJECT PLAN", fill="black", font_size=42)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _bar_chart_png() -> bytes:
    from PIL import Image, ImageDraw

    image = Image.new("RGB", (640, 420), "white")
    draw = ImageDraw.Draw(image)
    draw.line([(80, 350), (80, 50), (600, 50)], fill="black", width=2)
    draw.text((250, 15), "Quarterly Revenue", fill="black")
    for index, (label, value) in enumerate([("Q1", 30), ("Q2", 50), ("Q3", 20)]):
        x = 130 + index * 140
        height = value * 5
        draw.rectangle([x, 350 - height, x + 70, 350], fill=(60, 120, 180))
        draw.text((x + 22, 360), label, fill="black")
        draw.text((x + 24, 350 - height - 18), str(value), fill="black")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _vision_available() -> tuple[bool, str]:
    from dynamism.context import get_settings
    from dynamism.services.understanding.vision import model_available

    available, reason = model_available(get_settings())
    return available, reason or ""


def _speech_voices() -> list[str]:
    import subprocess
    import sys

    if sys.platform != "win32":
        return []
    script = (
        "Add-Type -AssemblyName System.Speech; "
        "(New-Object System.Speech.Synthesis.SpeechSynthesizer).GetInstalledVoices() "
        "| ForEach-Object { $_.VoiceInfo.Name }"
    )
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command", script],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def _speak(text: str, voice: str, target: Path) -> bool:
    import subprocess
    import tempfile

    script = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        f'$s.SelectVoice("{voice}"); $s.SetOutputToWaveFile("{target}"); '
        f'$s.Speak("{text}"); $s.Dispose()'
    )
    script_path = Path(tempfile.gettempdir()) / "dynamism_diarization_fixture.ps1"
    script_path.write_text(script, encoding="utf-8")
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script_path)],
            capture_output=True,
            timeout=180,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    finally:
        script_path.unlink(missing_ok=True)
    return result.returncode == 0 and target.is_file() and target.stat().st_size > 1000


def _two_speaker_wav(target: Path) -> bool:
    """Two different Windows voices, separated by silence: a real two-speaker clip."""
    voices = _speech_voices()
    if len(voices) < 2:
        return False
    first = target.with_name("speaker_a.wav")
    second = target.with_name("speaker_b.wav")
    if not _speak("Good morning everyone. Let us review the north region numbers first.", voices[0], first):
        return False
    if not _speak("Thanks. The south region missed its target and we must follow up on Friday.", voices[1], second):
        return False
    with wave.open(str(first), "rb") as handle:
        frames_a = handle.readframes(handle.getnframes())
        params = handle.getparams()
    with wave.open(str(second), "rb") as handle:
        frames_b = handle.readframes(handle.getnframes())
    silence = b"\x00\x00" * int(params.framerate * 0.6) * params.nchannels
    with wave.open(str(target), "wb") as out:
        out.setparams(params)
        out.writeframes(frames_a + silence + frames_b)
    first.unlink(missing_ok=True)
    second.unlink(missing_ok=True)
    return True


def test_image_description_uses_local_vision_model(client) -> None:
    import pytest

    available, reason = _vision_available()
    if not available:
        pytest.skip(f"No local vision-language model is installed: {reason}")

    payload = _understand(client, "shapes.png", _shape_png(), "image/png")
    items = payload["items"]
    descriptions = [item for item in items if item["observation_type"] == "image_description"]
    assert descriptions, [item["observation_type"] for item in items]
    description = descriptions[0]
    assert description["text"]
    assert description["evidence_class"] == "model"
    assert description["model_id"] == "moondream2-2025-06-21"
    assert description["validation_status"] == "unvalidated"
    assert description["confidence"] is None
    assert description["confidence_basis"] == "model_output"
    assert description["locator"]["original_width"] == 640
    assert description["structured"]["untrusted_content"] is True
    scenes = [item for item in items if item["observation_type"] == "image_scene"]
    assert scenes, [item["observation_type"] for item in items]
    # The OCR adapter still runs next to the vision model.
    assert any(item["observation_type"] == "ocr_text_summary" for item in items)


def test_raster_chart_is_interpreted_as_an_estimate(client) -> None:
    import pytest

    available, reason = _vision_available()
    if not available:
        pytest.skip(f"No local vision-language model is installed: {reason}")

    payload = _understand(client, "quarters.png", _bar_chart_png(), "image/png")
    items = payload["items"]
    charts = [item for item in items if item["observation_type"] == "chart_interpretation"]
    assert charts, [item["observation_type"] for item in items]
    chart = charts[0]
    assert chart["evidence_class"] == "estimated"
    assert chart["validation_status"] == "candidate"
    assert chart["structured"]["value_kind"] == "approximate_visual_estimate"
    assert "numeric_checks" in chart["structured"]
    assert chart["structured"]["numeric_checks"]["count"] >= 0
    assert "estimate" in (chart["uncertainty"] or "").lower()


def test_two_speaker_audio_is_diarized(client, tmp_path) -> None:
    import pytest

    from dynamism.context import get_settings
    from dynamism.services.understanding.asr import model_available as asr_available
    from dynamism.services.understanding.diarization import model_available as diarization_available

    diarization_ok, diarization_reason = diarization_available(get_settings())
    if not diarization_ok:
        pytest.skip(f"No local diarization model is installed: {diarization_reason}")
    asr_ok, asr_reason = asr_available(get_settings())
    if not asr_ok:
        pytest.skip(f"No local ASR model is installed: {asr_reason}")

    wav_path = tmp_path / "two_speakers.wav"
    if not _two_speaker_wav(wav_path):
        pytest.skip("No local Windows speech engine can make a two-speaker fixture.")

    payload = _understand(client, "two_speakers.wav", wav_path.read_bytes(), "audio/wav")
    items = payload["items"]
    types = {item["observation_type"] for item in items}
    assert "transcript" in types, types
    assert "diarization" in types, types
    assert "diarization_unavailable" not in types

    diarization_row = next(item for item in items if item["observation_type"] == "diarization")
    assert diarization_row["structured"]["speaker_count"] >= 2
    assert diarization_row["model_id"] == "pyannote-segmentation-3.0+3dspeaker-campplus-en"
    assert diarization_row["validation_status"] == "unvalidated"

    turns = [item for item in items if item["observation_type"] == "speaker_turn"]
    assert turns
    assert len({turn["structured"]["speaker"] for turn in turns}) >= 2
    for turn in turns:
        assert turn["locator"]["end_ms"] > turn["locator"]["start_ms"]

    grouped = [item for item in items if item["observation_type"] == "speaker_segment"]
    assert grouped
    assert all(item["structured"]["speaker"] for item in grouped)
    segments = [item for item in items if item["observation_type"] == "transcript_segment"]
    assert any(segment["structured"].get("speaker") for segment in segments)
    insights = [item for item in items if item["observation_type"] == "transcript_insights"]
    assert insights and insights[0]["evidence_class"] == "heuristic"
