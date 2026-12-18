"""Local capability discovery for Phase 04.

No network call is made. The report is honest about what is installed now. Phase 06
will own model selection and lifecycle; Phase 04 only asks whether a local engine exists.
"""

from __future__ import annotations

import importlib.util
import shutil
from functools import lru_cache
from importlib import metadata

# Adapter contract metadata. `available` is filled from the local probe.
ADAPTERS: list[dict[str, object]] = [
    {
        "id": "document.structure",
        "version": "1.0",
        "modalities": ["document"],
        "formats": ["pdf", "docx", "pptx", "txt", "md", "rtf", "html", "epub"],
        "capabilities": [
            "structure",
            "extractive_summary",
            "classification",
            "entities",
            "numbers",
            "scanned_page_text",
            "pptx_chart_data",
        ],
        "requires": [],
        "models": [],
        "limits": "1,000,000 characters per source; 300 observations",
    },
    {
        "id": "spreadsheet.profile",
        "version": "1.0",
        "modalities": ["table"],
        "formats": ["xlsx", "csv", "tsv", "json", "xml", "yaml"],
        "capabilities": ["workbook_structure", "dataset_profile", "missing_values", "duplicates", "outliers"],
        "requires": [],
        "models": [],
        "limits": "5,000 rows, 100 columns, 10 sheets",
    },
    {
        "id": "pdf.page_ocr",
        "version": "1.0",
        "modalities": ["document"],
        "formats": ["pdf"],
        "capabilities": ["scanned_page_text", "bounding_boxes", "page_locators"],
        "requires": ["pypdf", "Pillow", "rapidocr-onnxruntime"],
        "models": ["RapidOCR PP-OCR ONNX (bundled)"],
        "limits": "20 pages; 2 embedded images per page; 200 OCR blocks",
    },
    {
        "id": "image.ocr",
        "version": "1.0",
        "modalities": ["image"],
        "formats": ["png", "jpg", "jpeg", "webp", "tiff", "bmp"],
        "capabilities": ["image_metadata", "ocr", "bounding_boxes", "screenshot_hint"],
        "requires": ["Pillow", "rapidocr-onnxruntime"],
        "models": ["RapidOCR PP-OCR ONNX (bundled)"],
        "limits": "25 megapixels; 200 OCR blocks",
    },
    {
        "id": "audio.metadata",
        "version": "1.0",
        "modalities": ["audio"],
        "formats": ["wav", "mp3", "m4a", "flac", "aac", "ogg"],
        "capabilities": ["audio_metadata", "silence_segments", "transcription", "timestamps", "language_identification"],
        "requires": ["tinytag", "faster-whisper"],
        "models": ["Whisper tiny.en through faster-whisper/CTranslate2 (local, opt-in)"],
        "limits": "2 hours for waveform analysis",
    },
    {
        "id": "audio.asr",
        "version": "1.0",
        "modalities": ["audio", "video"],
        "formats": ["wav", "mp3", "m4a", "flac", "aac", "ogg", "mp4", "mov", "mkv", "webm", "avi"],
        "capabilities": ["transcription", "segment_timestamps", "language_identification", "confidence"],
        "requires": ["faster-whisper", "ctranslate2", "av"],
        "models": ["Whisper tiny.en (local, opt-in)"],
        "limits": "1,800 s per file; 300 transcript segments",
    },
    {
        "id": "video.frames",
        "version": "1.0",
        "modalities": ["video"],
        "formats": ["mp4", "mov", "mkv", "webm", "avi"],
        "capabilities": ["video_metadata", "frame_sampling", "scene_changes", "on_screen_text", "audio_transcription"],
        "requires": ["opencv-python", "rapidocr-onnxruntime", "faster-whisper"],
        "models": ["RapidOCR PP-OCR ONNX (bundled)", "Whisper tiny.en (local, opt-in)"],
        "limits": "30 minutes; 12 sampled frames; 6 OCR frames",
    },
    {
        "id": "image.semantics",
        "version": "1.0",
        "modalities": ["image", "video"],
        "formats": ["png", "jpg", "jpeg", "webp", "tiff", "bmp", "mp4", "mov", "mkv", "webm", "avi"],
        "capabilities": [
            "visual_description",
            "scene_recognition",
            "image_classification",
            "diagram_interpretation",
            "chart_interpretation",
            "visual_relationships",
        ],
        "requires": ["torch", "transformers", "accelerate"],
        "models": ["Moondream 2 2025-06-21 (local, opt-in)"],
        "limits": "2 megapixels per image; 128 output tokens; 3 video frames",
    },
    {
        "id": "audio.diarization",
        "version": "1.0",
        "modalities": ["audio", "video"],
        "formats": ["wav", "mp3", "m4a", "flac", "aac", "ogg", "mp4", "mov", "mkv", "webm", "avi"],
        "capabilities": ["speaker_turns", "speaker_labels", "transcript_speaker_alignment"],
        "requires": ["sherpa-onnx"],
        "models": [
            "pyannote segmentation 3.0 ONNX (MIT)",
            "3D-Speaker CAM++ English ONNX (Apache-2.0)",
        ],
        "limits": "1,800 s per file; 400 speaker turns",
    },
    {
        "id": "cross_modal.link",
        "version": "1.0",
        "modalities": ["cross_modal"],
        "formats": ["any processed source"],
        "capabilities": ["shared_entity_links", "numeric_discrepancy_candidates"],
        "requires": [],
        "models": [],
        "limits": "Task-wide; candidates only",
    },
]


def _version(package: str) -> str | None:
    try:
        return metadata.version(package)
    except metadata.PackageNotFoundError:
        return None


def _installed(module: str) -> bool:
    try:
        return importlib.util.find_spec(module) is not None
    except (ImportError, ValueError):
        return False


@lru_cache(maxsize=1)
def probe() -> dict[str, object]:
    rapidocr = _installed("rapidocr_onnxruntime")
    cv2 = _installed("cv2")
    pillow = _installed("PIL")
    whisper_cli = shutil.which("whisper")
    faster_whisper = _installed("faster_whisper")
    tesseract = shutil.which("tesseract")
    ffmpeg = shutil.which("ffmpeg")
    speech_available, speech_reason, speech_model = _speech_state()
    vision_available, vision_reason, vision_model = _vision_state()
    diarization_available, diarization_reason = _diarization_state()

    return {
        "ocr": {
            "available": bool(rapidocr and pillow),
            "engine": "RapidOCR PP-OCR ONNX",
            "version": _version("rapidocr-onnxruntime"),
            "runtime": "onnxruntime CPU",
            "confidence": "per-block OCR score",
            "reason": None if rapidocr and pillow else "RapidOCR or Pillow is not installed.",
        },
        "video": {
            "available": bool(cv2),
            "engine": "OpenCV video decode",
            "version": _version("opencv-python"),
            "reason": None if cv2 else "opencv-python is not installed.",
        },
        "speech": {
            "available": speech_available,
            "engine": "faster-whisper (CTranslate2, local)" if faster_whisper else None,
            "model": speech_model,
            "model_version": _version("faster-whisper") if speech_available else None,
            "reason": speech_reason,
        },
        "diarization": {
            "available": diarization_available,
            "engine": "sherpa-onnx (local, CPU)" if diarization_available else None,
            "model": "pyannote-segmentation-3.0 + 3D-Speaker CAM++" if diarization_available else None,
            "version": _version("sherpa-onnx"),
            "reason": diarization_reason,
        },
        "visual_semantics": {
            "available": vision_available,
            "engine": "Moondream 2 through PyTorch and Transformers (local)" if vision_available else None,
            "model": vision_model,
            "version": _version("transformers") if vision_available else None,
            "device": _vision_device() if vision_available else None,
            "reason": vision_reason,
        },
        "tools": {
            "torch": _version("torch"),
            "sherpa_onnx": _version("sherpa-onnx"),
            "tesseract": tesseract,
            "ffmpeg": ffmpeg,
            "whisper": whisper_cli,
            "rapidocr": rapidocr,
            "opencv": _version("opencv-python"),
            "onnxruntime": _version("onnxruntime"),
        },
        "limits_note": "No external inference API is used. No model weight is downloaded automatically.",
    }


def _speech_state() -> tuple[bool, str | None, str | None]:
    """Resolve speech availability from the configured local model directory."""
    try:
        from ...context import get_settings
        from .asr import model_available, resolve_model_dir

        settings = get_settings()
        available, reason = model_available(settings)
        return available, reason, resolve_model_dir(settings).name if available else None
    except Exception:  # noqa: BLE001 - probe must not fail without an app context
        return False, "No local speech-to-text runtime or model is configured.", None


def _vision_state() -> tuple[bool, str | None, str | None]:
    """Resolve vision-language availability from the configured local model directory."""
    try:
        from ...context import get_settings
        from .vision import MODEL_ID, model_available

        settings = get_settings()
        available, reason = model_available(settings)
        return available, reason, MODEL_ID if available else None
    except Exception:  # noqa: BLE001 - probe must not fail without an app context
        return False, "No local vision-language runtime or model is configured.", None


def _vision_device() -> str | None:
    try:
        from ...context import get_settings
        from .vision import resolve_device

        return resolve_device(get_settings())
    except Exception:  # noqa: BLE001 - device is only reported, never required
        return None


def _diarization_state() -> tuple[bool, str | None]:
    try:
        from ...context import get_settings
        from .diarization import model_available

        return model_available(get_settings())
    except Exception:  # noqa: BLE001 - probe must not fail without an app context
        return False, "No local diarization runtime or model is configured.",


def adapter_payload() -> dict[str, object]:
    caps = probe()
    ocr_ok = bool(caps["ocr"]["available"])
    video_ok = bool(caps["video"]["available"])
    speech_ok = bool(caps["speech"]["available"]) and bool(caps["speech"].get("model"))
    vision_ok = bool(caps["visual_semantics"]["available"])
    diarization_ok = bool(caps["diarization"]["available"])
    items = []
    for adapter in ADAPTERS:
        item = dict(adapter)
        available = True
        reason = None
        if adapter["id"] in {"image.ocr", "pdf.page_ocr"}:
            available = ocr_ok
            reason = caps["ocr"]["reason"]
        elif adapter["id"] == "video.frames":
            available = video_ok
            reason = caps["video"]["reason"]
        elif adapter["id"] == "audio.metadata":
            available = bool(_installed("tinytag"))
            reason = None if available else "tinytag is not installed."
        elif adapter["id"] == "audio.asr":
            available = bool(caps["speech"]["available"])
            reason = caps["speech"]["reason"]
        elif adapter["id"] == "image.semantics":
            available = vision_ok
            reason = caps["visual_semantics"]["reason"]
        elif adapter["id"] == "audio.diarization":
            available = diarization_ok
            reason = caps["diarization"]["reason"]
        item["available"] = available
        item["unavailable_reason"] = reason
        if adapter["id"] in {"audio.metadata", "video.frames"}:
            item["transcription_available"] = speech_ok
            item["transcription_reason"] = caps["speech"]["reason"]
            item["transcription_model"] = caps["speech"]["model"]
            item["diarization_available"] = diarization_ok
            item["diarization_reason"] = caps["diarization"]["reason"]
        if adapter["id"] == "video.frames":
            item["visual_semantics_available"] = vision_ok
            item["visual_semantics_reason"] = caps["visual_semantics"]["reason"]
        items.append(item)
    return {
        "items": items,
        "capabilities": caps,
        "schema_version": 1,
        "note": "No external inference API is used. Phase 04 does not route models; Phase 06 owns full model selection and lifecycle.",
    }


def reset_cache() -> None:
    probe.cache_clear()
