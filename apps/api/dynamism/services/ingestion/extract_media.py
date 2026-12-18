"""Image, audio and video ingestion: metadata and honest processing limits.

Phase 03 validates media and records a manifest. OCR, speech recognition and scene
understanding happen in the separate understanding stage and are reported as deferred here, never faked.
"""

from __future__ import annotations

import io
import struct
from pathlib import Path
from typing import Any

from ...errors import ErrorCode
from .types import Artifact, ExtractionLimits, ExtractionResult, IngestionFailure, Segment

MAX_IMAGE_PIXELS = 50_000_000


# --------------------------------------------------------------------------- images
def extract_image(path: Path, *, limits: ExtractionLimits, filename: str) -> ExtractionResult:
    from PIL import ExifTags, Image, UnidentifiedImageError

    Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
    try:
        with Image.open(path) as image:
            width, height = image.size
            if width * height > MAX_IMAGE_PIXELS:
                raise IngestionFailure(
                    ErrorCode.FILE_TOO_LARGE,
                    f"The image has {width * height:,} pixels; the limit is {MAX_IMAGE_PIXELS:,}.",
                    security=True,
                )
            image_format = (image.format or "").upper()
            mode = image.mode
            frames = getattr(image, "n_frames", 1)
            exif_data: dict[str, str] = {}
            gps_present = False
            try:
                raw_exif = image.getexif()
                for tag_id, value in raw_exif.items():
                    name = ExifTags.TAGS.get(tag_id, str(tag_id))
                    if name == "GPSInfo":
                        gps_present = True
                        continue
                    rendered = str(value)
                    if len(rendered) <= 300:
                        exif_data[str(name)] = rendered
                if not gps_present:
                    try:
                        gps_ifd = raw_exif.get_ifd(0x8825)
                        gps_present = bool(gps_ifd)
                    except Exception:  # noqa: BLE001
                        gps_present = False
            except Exception:  # noqa: BLE001 - EXIF is optional
                exif_data = {}

            thumbnail = image.copy()
            thumbnail.thumbnail((480, 480))
            if thumbnail.mode not in {"RGB", "RGBA"}:
                thumbnail = thumbnail.convert("RGBA" if "A" in thumbnail.getbands() else "RGB")
            buffer = io.BytesIO()
            thumbnail.save(buffer, format="PNG", optimize=True)
            thumbnail_bytes = buffer.getvalue()
    except IngestionFailure:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise IngestionFailure(ErrorCode.FILE_PARSE_FAILED, f"The image could not be read: {type(exc).__name__}.") from exc

    metadata = {
        "format": image_format,
        "width": width,
        "height": height,
        "mode": mode,
        "frames": frames,
        "exif": exif_data,
        "gps_present": gps_present,
    }
    text = (
        f"Image: {filename}\nFormat: {image_format}\nDimensions: {width} x {height}\n"
        f"Colour mode: {mode}\nFrames: {frames}\nEXIF fields: {len(exif_data)}"
    )
    warnings = ["OCR and visual interpretation are not part of ingestion. Run understanding on this source to read them."]
    if gps_present:
        warnings.append("GPS metadata is present but was not stored, for privacy.")
    if frames > 1:
        warnings.append(f"The image has {frames} frames; the preview shows the first frame.")
    return ExtractionResult(
        text=text,
        method="pillow",
        segments=[
            Segment(
                text=text,
                location_type="media",
                meta={"width": width, "height": height, "format": image_format},
            )
        ],
        structural={"kind": "image", **metadata},
        warnings=warnings,
        metadata=metadata,
        content_type="application/x-media-manifest",
        artifacts=[Artifact(kind="thumbnail", suffix=".png", data=thumbnail_bytes)],
    )


# ---------------------------------------------------------------------------- audio
def extract_audio(path: Path, *, limits: ExtractionLimits, filename: str) -> ExtractionResult:
    from tinytag import TinyTag, TinyTagException

    try:
        tag = TinyTag.get(str(path))
    except (TinyTagException, OSError, ValueError) as exc:
        raise IngestionFailure(ErrorCode.FILE_PARSE_FAILED, f"The audio metadata could not be read: {type(exc).__name__}.") from exc

    duration = float(tag.duration or 0.0)
    metadata: dict[str, Any] = {
        "title": (tag.title or "")[:300],
        "artist": (tag.artist or "")[:300],
        "album": (tag.album or "")[:300],
        "album_artist": (tag.albumartist or "")[:300],
        "track": tag.track,
        "year": tag.year,
        "genre": (tag.genre or "")[:200],
        "duration_seconds": round(duration, 3),
        "bitrate": tag.bitrate,
        "sample_rate": tag.samplerate,
        "channels": tag.channels,
    }
    lines = [f"Audio: {filename}", f"Duration: {duration:.2f} s"]
    for key in ("title", "artist", "album", "genre"):
        if metadata[key]:
            lines.append(f"{key.replace('_', ' ').title()}: {metadata[key]}")
    if metadata["sample_rate"]:
        lines.append(f"Sample rate: {metadata['sample_rate']} Hz")
    if metadata["channels"]:
        lines.append(f"Channels: {metadata['channels']}")
    if metadata["bitrate"]:
        lines.append(f"Bitrate: {metadata['bitrate']} bit/s")
    text = "\n".join(lines)
    return ExtractionResult(
        text=text,
        method="tinytag",
        segments=[
            Segment(
                text=text,
                location_type="media",
                timestamp_start_ms=0,
                timestamp_end_ms=int(duration * 1000) if duration else None,
                meta={"duration_seconds": duration},
            )
        ],
        structural={"kind": "audio", **{k: v for k, v in metadata.items() if k != "title"}},
        warnings=["Speech recognition is not part of ingestion. Run understanding on this source to transcribe it."],
        metadata=metadata,
        content_type="application/x-media-manifest",
    )


# ---------------------------------------------------------------------------- video
def _mp4_boxes(handle: Any, start: int, end: int, depth: int = 0):
    """Yield (type, payload_start, box_end) for boxes in one container."""
    position = start
    count = 0
    while position + 8 <= end and count < 2000:
        count += 1
        handle.seek(position)
        header = handle.read(8)
        if len(header) < 8:
            return
        size = int.from_bytes(header[:4], "big")
        box_type = header[4:8].decode("latin-1", errors="replace")
        header_size = 8
        if size == 1:
            large = handle.read(8)
            if len(large) < 8:
                return
            size = int.from_bytes(large, "big")
            header_size = 16
        elif size == 0:
            size = end - position
        if size < header_size or position + size > end:
            return
        yield box_type, position + header_size, position + size
        position += size


def _find_box(handle: Any, start: int, end: int, wanted: str, depth: int = 0) -> tuple[int, int] | None:
    if depth > 6:
        return None
    for box_type, payload, box_end in _mp4_boxes(handle, start, end, depth):
        if box_type == wanted:
            return payload, box_end
        if box_type in {"moov", "trak", "mdia", "minf", "stbl"}:
            found = _find_box(handle, payload, box_end, wanted, depth + 1)
            if found:
                return found
    return None


def _parse_mp4(path: Path) -> dict[str, object]:
    metadata: dict[str, object] = {}
    with path.open("rb") as handle:
        handle.seek(0, 2)
        file_size = handle.tell()
        found = _find_box(handle, 0, file_size, "mvhd")
        if found:
            payload, box_end = found
            handle.seek(payload)
            data = handle.read(min(box_end - payload, 64))
            version = data[0] if data else 0
            if version == 1 and len(data) >= 32:
                timescale = int.from_bytes(data[20:24], "big")
                duration = int.from_bytes(data[24:32], "big")
            elif len(data) >= 24:
                timescale = int.from_bytes(data[12:16], "big")
                duration = int.from_bytes(data[16:20], "big")
            else:
                timescale = duration = 0
            if timescale:
                metadata["duration_seconds"] = round(duration / timescale, 3)
        found = _find_box(handle, 0, file_size, "tkhd")
        if found:
            payload, box_end = found
            handle.seek(payload)
            data = handle.read(min(box_end - payload, 128))
            version = data[0] if data else 0
            offset = 88 if version == 1 else 76
            if len(data) >= offset + 8:
                width = int.from_bytes(data[offset : offset + 4], "big") / 65536
                height = int.from_bytes(data[offset + 4 : offset + 8], "big") / 65536
                if width and height:
                    metadata["width"] = round(width)
                    metadata["height"] = round(height)
    return metadata


def _read_vint(handle: Any, keep_marker: bool = False) -> tuple[int, int] | None:
    first = handle.read(1)
    if not first:
        return None
    byte = first[0]
    if byte == 0:
        return None
    length = 1
    mask = 0x80
    while length <= 8 and not (byte & mask):
        mask >>= 1
        length += 1
    if length > 8:
        return None
    value = byte if keep_marker else byte & (mask - 1)
    rest = handle.read(length - 1)
    for byte_value in rest:
        value = (value << 8) | byte_value
    return length, value


def _parse_ebml(path: Path) -> dict[str, object]:
    metadata: dict[str, object] = {}
    timecode_scale = 1_000_000
    duration: float | None = None

    with path.open("rb") as handle:
        handle.seek(0, 2)
        file_size = handle.tell()
        handle.seek(0)

        def walk(end: int, depth: int) -> None:
            nonlocal timecode_scale, duration
            while handle.tell() < end and depth <= 8:
                identifier = _read_vint(handle, keep_marker=True)
                size = _read_vint(handle)
                if identifier is None or size is None:
                    return
                element_id, payload_size = identifier[1], size[1]
                payload_start = handle.tell()
                payload_end = payload_start + payload_size
                if payload_size == (1 << (7 * size[0])) - 1:
                    return
                if element_id in {0x18538067, 0x1549A966, 0x1654AE6B, 0xAE}:
                    walk(min(payload_end, end), depth + 1)
                elif element_id == 0x2AD7B1:
                    raw = handle.read(min(payload_size, 8))
                    if raw:
                        timecode_scale = int.from_bytes(raw, "big") or timecode_scale
                elif element_id == 0x4489:
                    raw = handle.read(min(payload_size, 8))
                    if len(raw) == 4:
                        duration = struct.unpack(">f", raw)[0]
                    elif len(raw) == 8:
                        duration = struct.unpack(">d", raw)[0]
                if handle.tell() <= payload_start:
                    return
                handle.seek(min(payload_end, end))

        walk(file_size, 0)
    if duration is not None:
        metadata["duration_seconds"] = round((duration * timecode_scale) / 1_000_000_000, 3)
    return metadata


def extract_video(path: Path, *, limits: ExtractionLimits, filename: str, container: str) -> ExtractionResult:
    metadata: dict[str, object] = {"container": container}
    warnings: list[str] = []
    try:
        parsed = _parse_ebml(path) if container in {"mkv", "webm"} else _parse_mp4(path)
        metadata.update(parsed)
    except (OSError, ValueError, struct.error) as exc:
        warnings.append(f"Container metadata could not be read ({type(exc).__name__}).")
    duration = float(metadata.get("duration_seconds") or 0.0)
    resolution = ""
    if metadata.get("width") and metadata.get("height"):
        resolution = f"{metadata['width']} x {metadata['height']}"
    lines = [
        f"Video: {filename}",
        f"Container: {container.upper()}",
        f"File size: {path.stat().st_size} bytes",
    ]
    if duration:
        lines.append(f"Duration: {duration:.2f} s")
    if resolution:
        lines.append(f"Resolution: {resolution}")
    if not duration and not resolution:
        warnings.append("Only the container identity and file size are known for this video.")
    warnings.append("Scene understanding and frame transcription are not part of ingestion. Run understanding on this source to read them.")
    return ExtractionResult(
        text="\n".join(lines),
        method="ebml" if container in {"mkv", "webm"} else "mp4-box",
        segments=[
            Segment(
                text="\n".join(lines),
                location_type="media",
                timestamp_start_ms=0,
                timestamp_end_ms=int(duration * 1000) if duration else None,
                meta={"duration_seconds": duration, "resolution": resolution},
            )
        ],
        structural={"kind": "video", **metadata},
        warnings=warnings,
        metadata=metadata,
        content_type="application/x-media-manifest",
    )
