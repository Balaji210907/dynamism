"""Audio and video understanding with local tools and explicit gaps.

Audio metadata and waveform silence detection come from the local file. Speech-to-text,
speaker diarization, frames, scene changes, on-screen OCR and frame description all run
local models. Every absent model is reported as unavailable and never simulated.
"""

from __future__ import annotations

import wave
from typing import Any

from ...context import get_store
from ..security.untrusted import scan_instruction_signals
from . import asr
from .capabilities import probe
from .types import AdapterResult, Observation, SourceBundle

AUDIO_ADAPTER = "audio.metadata"
VIDEO_ADAPTER = "video.frames"
VERSION = "1.0"


def _audio_metadata(bundle: SourceBundle) -> dict[str, Any]:
    path = get_store().blob_path(bundle.source.content_hash)
    data: dict[str, Any] = {"format": bundle.fmt, "bytes": bundle.source.file_size}
    try:
        from tinytag import TinyTag

        tag = TinyTag.get(str(path))
        for field in ("duration", "samplerate", "channels", "bitrate", "title", "artist", "album"):
            value = getattr(tag, field, None)
            if value not in (None, ""):
                data[field] = value
    except Exception as exc:  # noqa: BLE001
        data["metadata_error"] = type(exc).__name__
    return data


def _wav_silence(bundle: SourceBundle, max_seconds: int) -> tuple[list[dict[str, Any]], list[str]]:
    if bundle.fmt != "wav":
        return [], ["Waveform silence analysis is available for WAV only."]
    warnings: list[str] = []
    path = get_store().blob_path(bundle.source.content_hash)
    try:
        with wave.open(str(path), "rb") as handle:
            channels = handle.getnchannels()
            width = handle.getsampwidth()
            rate = handle.getframerate()
            frames = handle.getnframes()
            if width != 2:
                return [], [f"Waveform analysis skipped: {width * 8}-bit samples are not supported."]
            if rate <= 0:
                return [], ["Waveform analysis skipped: invalid sample rate."]
            limit_frames = min(frames, rate * max_seconds)
            chunk = max(1, int(rate * 0.5))
            silent_runs: list[dict[str, Any]] = []
            run_start: float | None = None
            position = 0
            import audioop

            while position < limit_frames:
                data = handle.readframes(min(chunk, limit_frames - position))
                if not data:
                    break
                rms = audioop.rms(data, width)
                seconds = position / rate
                if rms < 200:
                    if run_start is None:
                        run_start = seconds
                elif run_start is not None:
                    if seconds - run_start >= 1.0:
                        silent_runs.append({"start_ms": int(run_start * 1000), "end_ms": int(seconds * 1000)})
                    run_start = None
                position += len(data) // (channels * width)
            if run_start is not None:
                end = position / rate
                if end - run_start >= 1.0:
                    silent_runs.append({"start_ms": int(run_start * 1000), "end_ms": int(end * 1000)})
            if frames > limit_frames:
                warnings.append(f"Waveform analysis stopped at {max_seconds} s.")
            return silent_runs[:20], warnings
    except Exception as exc:  # noqa: BLE001
        return [], [f"Waveform analysis failed safely: {type(exc).__name__}."]


def analyze_audio(bundle: SourceBundle, settings: Any) -> AdapterResult:
    observations: list[Observation] = []
    warnings: list[str] = []
    metadata = _audio_metadata(bundle)
    observations.append(
        Observation(
            modality="audio",
            observation_type="audio_metadata",
            label=f"{bundle.source.source_name} metadata",
            structured=metadata,
            locator={"scope": "audio"},
            evidence_class="extracted",
            extraction_method="tinytag container metadata",
            adapter_id=AUDIO_ADAPTER,
            adapter_version=VERSION,
        )
    )
    max_seconds = int(getattr(settings, "max_audio_analysis_seconds", 7200))
    silences, silence_warnings = _wav_silence(bundle, max_seconds)
    warnings.extend(silence_warnings)
    for index, run in enumerate(silences):
        observations.append(
            Observation(
                modality="audio",
                observation_type="audio_silence",
                label=f"Silence {index + 1}",
                structured={**run, "method": "RMS below -44 dBFS for at least 1 s"},
                locator={"scope": "audio", "start_ms": run["start_ms"], "end_ms": run["end_ms"]},
                evidence_class="deterministic",
                extraction_method="WAV RMS threshold",
                adapter_id=AUDIO_ADAPTER,
                adapter_version=VERSION,
            )
        )

    speech_observations, speech_warnings, speech_meta = asr.transcribe(bundle, settings, modality="audio")
    observations.extend(speech_observations)
    warnings.extend(speech_warnings)
    limit = int(getattr(settings, "max_understanding_observations", 300))
    return AdapterResult(
        observations=observations[:limit],
        method="local audio metadata and waveform analysis",
        warnings=warnings,
        partial=bool(warnings),
        metadata={"silence_segments": len(silences), **speech_meta},
    )


def _video_metadata(cap: Any, fps: float, frame_count: int) -> dict[str, Any]:
    import cv2

    return {
        "width": int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0),
        "height": int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0),
        "fps": round(fps, 3) if fps else None,
        "frame_count": frame_count or None,
        "duration_seconds": round(frame_count / fps, 3) if fps and frame_count else None,
        "codec_fourcc": int(cap.get(cv2.CAP_PROP_FOURCC) or 0),
    }


def analyze_video(bundle: SourceBundle, settings: Any) -> AdapterResult:
    caps = probe()
    observations: list[Observation] = []
    warnings: list[str] = []

    observations.append(
        Observation(
            modality="video",
            observation_type="video_metadata",
            label=f"{bundle.source.source_name} metadata",
            structured={"format": bundle.fmt, "bytes": bundle.source.file_size},
            locator={"scope": "video"},
            evidence_class="extracted",
            extraction_method="Phase 03 container metadata",
            adapter_id=VIDEO_ADAPTER,
            adapter_version=VERSION,
        )
    )

    if not caps["video"]["available"]:
        observations.append(
            Observation(
                modality="video",
                observation_type="video_analysis_unavailable",
                label="Video frame analysis unavailable",
                structured={"reason": caps["video"]["reason"]},
                locator={"scope": "video"},
                evidence_class="unavailable",
                extraction_method="capability probe",
                adapter_id=VIDEO_ADAPTER,
                adapter_version=VERSION,
                validation_status="unavailable",
            )
        )
        return AdapterResult(observations=observations, method="video metadata only", warnings=[str(caps["video"]["reason"])], partial=True)

    import cv2

    path = str(get_store().blob_path(bundle.source.content_hash))
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        cap.release()
        observations.append(
            Observation(
                modality="video",
                observation_type="video_analysis_unavailable",
                label="Video could not be decoded",
                structured={"reason": "OpenCV could not open the container or codec."},
                locator={"scope": "video"},
                evidence_class="unavailable",
                extraction_method="OpenCV VideoCapture",
                adapter_id=VIDEO_ADAPTER,
                adapter_version=VERSION,
                validation_status="unavailable",
            )
        )
        return AdapterResult(observations=observations, method="video metadata only", warnings=["Video decode failed."], partial=True)

    try:
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0)
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        meta = _video_metadata(cap, fps, frame_count)
        observations[0].structured.update(meta)
        max_seconds = int(getattr(settings, "max_video_analysis_seconds", 1800))
        if meta.get("duration_seconds") and meta["duration_seconds"] > max_seconds:
            warnings.append(f"Video is longer than {max_seconds} s; only the first {max_seconds} s were sampled.")
        duration = min(float(meta.get("duration_seconds") or 0), max_seconds)
        if not fps or not frame_count:
            observations.append(
                Observation(
                    modality="video",
                    observation_type="video_analysis_unavailable",
                    label="Frame timing unavailable",
                    structured={"reason": "Container did not expose a valid frame rate or frame count."},
                    locator={"scope": "video"},
                    evidence_class="unavailable",
                    extraction_method="OpenCV metadata",
                    adapter_id=VIDEO_ADAPTER,
                    adapter_version=VERSION,
                    validation_status="unavailable",
                )
            )
            return AdapterResult(observations=observations, method="video metadata only", warnings=["No frame timing."], partial=True)

        sample_count = min(int(getattr(settings, "max_video_sample_frames", 12)), max(2, int(duration)))
        indices = sorted({int(index * (min(duration, frame_count / fps) * fps) / max(1, sample_count - 1)) for index in range(sample_count)})
        frames: list[dict[str, Any]] = []
        previous_hist = None
        for index in indices:
            cap.set(cv2.CAP_PROP_POS_FRAMES, index)
            ok, frame = cap.read()
            if not ok or frame is None:
                continue
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            hist = cv2.calcHist([gray], [0], None, [64], [0, 256])
            cv2.normalize(hist, hist)
            diff = float(cv2.compareHist(previous_hist, hist, cv2.HISTCMP_BHATTACHARYYA)) if previous_hist is not None else 1.0
            previous_hist = hist
            frames.append(
                {
                    "frame_index": index,
                    "timestamp_ms": int(index / fps * 1000),
                    "scene_change": diff > 0.45,
                    "scene_difference": round(diff, 4),
                    "frame": frame,
                }
            )
        observations.append(
            Observation(
                modality="video",
                observation_type="video_frames",
                label="Sampled frames",
                structured={
                    "sampled": len(frames),
                    "timestamps_ms": [item["timestamp_ms"] for item in frames],
                    "scene_changes": [item["timestamp_ms"] for item in frames if item["scene_change"]],
                    "method": "even sampling plus grayscale histogram difference",
                },
                locator={"scope": "video"},
                evidence_class="deterministic",
                extraction_method="OpenCV frame sampling",
                adapter_id=VIDEO_ADAPTER,
                adapter_version=VERSION,
            )
        )
        for item in frames:
            if item["scene_change"]:
                observations.append(
                    Observation(
                        modality="video",
                        observation_type="video_scene_change",
                        label=f"Possible scene change at {item['timestamp_ms']} ms",
                        structured={"difference": item["scene_difference"], "frame_index": item["frame_index"]},
                        locator={"scope": "video", "timestamp_ms": item["timestamp_ms"], "frame_index": item["frame_index"]},
                        evidence_class="heuristic",
                        extraction_method="grayscale histogram distance",
                        adapter_id=VIDEO_ADAPTER,
                        adapter_version=VERSION,
                        validation_status="candidate",
                        uncertainty="A visual change signal, not a verified scene boundary.",
                    )
                )

        ocr_available = bool(caps["ocr"]["available"])
        if not ocr_available:
            warnings.append(str(caps["ocr"]["reason"]))
        else:
            from .image import _engine

            ocr_limit = min(6, len(frames))
            for item in frames[:ocr_limit]:
                try:
                    result, _elapsed = _engine()(item["frame"])
                except Exception as exc:  # noqa: BLE001
                    warnings.append(f"Frame OCR failed safely: {type(exc).__name__}.")
                    continue
                blocks = []
                for candidate in result or []:
                    box, text, score = candidate[0], str(candidate[1]).strip(), float(candidate[2])
                    if text:
                        blocks.append(
                            {
                                "text": text,
                                "confidence": round(max(0.0, min(1.0, score)), 4),
                                "bbox": [[round(float(point[0]), 1), round(float(point[1]), 1)] for point in box],
                            }
                        )
                text = "\n".join(block["text"] for block in blocks)
                observations.append(
                    Observation(
                        modality="video",
                        observation_type="video_frame_text",
                        label=f"On-screen text at {item['timestamp_ms']} ms",
                        text=text[:4000],
                        structured={
                            "frame_index": item["frame_index"],
                            "blocks": blocks[:80],
                            "ocr_engine": "RapidOCR PP-OCR",
                            "untrusted_content": True,
                            "instruction_signals": scan_instruction_signals(text),
                        },
                        locator={
                            "scope": "video",
                            "timestamp_ms": item["timestamp_ms"],
                            "frame_index": item["frame_index"],
                            "width": meta.get("width"),
                            "height": meta.get("height"),
                        },
                        evidence_class="extracted",
                        extraction_method="OpenCV frame + RapidOCR",
                        adapter_id=VIDEO_ADAPTER,
                        adapter_version=VERSION,
                        model_id="rapidocr-ppocr-onnx",
                        model_version=caps["ocr"]["version"],
                    )
                )
            texts = [obs.text for obs in observations if obs.observation_type == "video_frame_text" and obs.text]
            if texts:
                observations.append(
                    Observation(
                        modality="video",
                        observation_type="video_summary",
                        label="Extractive on-screen text summary",
                        text=" ".join(texts)[:4000],
                        structured={"basis": "OCR text from sampled frames", "frame_count": len(texts)},
                        locator={"scope": "video"},
                        evidence_class="heuristic",
                        extraction_method="extractive concatenation",
                        adapter_id=VIDEO_ADAPTER,
                        adapter_version=VERSION,
                        uncertainty="Only sampled frames were read; this is not a full video transcript.",
                    )
                )

        if caps["visual_semantics"]["available"] and frames:
            from .image import semantics_observations

            vision_limit = max(1, min(int(getattr(settings, "vlm_max_video_frames", 3)), len(frames)))
            for item in frames[:vision_limit]:
                sampled, sampled_warnings, _sampled_meta = semantics_observations(
                    item["frame"],
                    settings,
                    bundle=bundle,
                    locator={
                        "scope": "video",
                        "timestamp_ms": item["timestamp_ms"],
                        "frame_index": item["frame_index"],
                        "width": meta.get("width"),
                        "height": meta.get("height"),
                    },
                    modality="video",
                )
                observations.extend(sampled)
                warnings.extend(sampled_warnings)
            warnings.append(
                f"Visual description used {vision_limit} of {len(frames)} sampled frames; "
                "the rest of the video was not described."
            )
        elif not caps["visual_semantics"]["available"]:
            observations.append(
                Observation(
                    modality="video",
                    observation_type="visual_semantics_unavailable",
                    label="Scene and object interpretation unavailable",
                    structured={"reason": caps["visual_semantics"]["reason"]},
                    locator={"scope": "video"},
                    evidence_class="unavailable",
                    extraction_method="capability probe",
                    adapter_id=VIDEO_ADAPTER,
                    adapter_version=VERSION,
                    validation_status="unavailable",
                )
            )

        speech_observations, speech_warnings, speech_meta = asr.transcribe(bundle, settings, modality="video")
        observations.extend(speech_observations)
        warnings.extend(speech_warnings)
        limit = int(getattr(settings, "max_understanding_observations", 300))
        return AdapterResult(
            observations=observations[:limit],
            method="OpenCV sampling and local OCR",
            warnings=warnings,
            partial=bool(warnings),
            metadata={
                "frames_sampled": len(frames),
                "duration_seconds": meta.get("duration_seconds"),
                **speech_meta,
            },
        )
    finally:
        cap.release()
