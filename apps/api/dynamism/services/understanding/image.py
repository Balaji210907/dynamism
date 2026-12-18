"""Image understanding: real local OCR, image statistics and honest limits.

RapidOCR runs locally on ONNX Runtime with its bundled PP-OCR models. No image is sent
to a remote service. A vision-language model is not installed, so scene, chart and
diagram semantics are explicitly reported as unavailable.
"""

from __future__ import annotations

import math
from functools import lru_cache
from typing import Any

from ...context import get_store
from ..security.untrusted import scan_instruction_signals
from . import vision
from .capabilities import probe
from .types import AdapterResult, Observation, SourceBundle

# Vision-language answers are mapped to observation types per modality.
SEMANTICS_TYPES = {
    "caption": ("image_description", "video_frame_description"),
    "scene": ("image_scene", "video_frame_scene"),
    "objects": ("image_objects", "video_frame_objects"),
    "diagram": ("diagram_interpretation", "video_diagram_interpretation"),
    "chart": ("chart_interpretation", "video_chart_interpretation"),
}

ADAPTER_ID = "image.ocr"
VERSION = "1.0"

_SCREENSHOT_HINTS = (
    "file edit view",
    "error",
    "exception",
    "404",
    "login",
    "sign in",
    "settings",
    "dashboard",
    "terminal",
    "command",
    "warning",
)


@lru_cache(maxsize=1)
def _engine() -> Any:
    from rapidocr_onnxruntime import RapidOCR

    return RapidOCR()


def _locator(source: Any, width: int, height: int) -> dict[str, Any]:
    return {
        "scope": "image",
        "original_width": width,
        "original_height": height,
        "coordinate_space": "original_pixels",
    }


def _stats(image: Any) -> dict[str, Any]:
    from PIL import ImageFilter, ImageStat

    rgb = image.convert("RGB")
    thumb = rgb.copy()
    thumb.thumbnail((160, 160))
    gray = thumb.convert("L")
    mean, stddev = ImageStat.Stat(gray).mean[0], ImageStat.Stat(gray).stddev[0]
    edges = gray.filter(ImageFilter.FIND_EDGES)
    edge_values = list(edges.getdata())
    edge_density = sum(1 for value in edge_values if value > 40) / max(1, len(edge_values))
    tiny = rgb.copy()
    tiny.thumbnail((96, 96))
    quantized = tiny.quantize(colors=5)
    palette = quantized.getpalette() or []
    counts = sorted(quantized.getcolors() or [], reverse=True)[:5]
    colors = []
    for count, index in counts:
        base = index * 3
        colors.append(
            {
                "rgb": palette[base:base + 3],
                "share": round(count / max(1, sum(item[0] for item in counts)), 3),
            }
        )
    return {
        "width": image.width,
        "height": image.height,
        "mode": image.mode,
        "format": image.format,
        "aspect_ratio": round(image.width / image.height, 3) if image.height else None,
        "brightness": round(mean, 1),
        "contrast": round(stddev, 1),
        "edge_density": round(edge_density, 3),
        "dominant_colors": colors,
    }


def _screenshot_hint(stats: dict[str, Any], texts: list[str]) -> dict[str, Any] | None:
    lowered = " ".join(texts).lower()
    hits = [hint for hint in _SCREENSHOT_HINTS if hint in lowered]
    aspect = stats.get("aspect_ratio") or 0
    ui_shape = 1.15 <= aspect <= 2.4 and stats["brightness"] >= 150 and stats["edge_density"] <= 0.22
    if not hits and not ui_shape:
        return None
    return {
        "candidates": ["application interface" if ui_shape else "document or image with text"],
        "text_hints": hits[:6],
        "basis": "aspect ratio, brightness, edge density and OCR keywords",
        "confidence": None,
    }


def analyze(bundle: SourceBundle, settings: Any) -> AdapterResult:
    from PIL import Image, UnidentifiedImageError

    caps = probe()
    observations: list[Observation] = []
    warnings: list[str] = []
    store = get_store()
    path = store.blob_path(bundle.source.content_hash)
    try:
        image = Image.open(path)
        image.load()
    except (UnidentifiedImageError, OSError) as exc:
        return AdapterResult(
            observations=[],
            method="image open failed",
            warnings=[f"Image could not be opened safely: {type(exc).__name__}."],
            partial=True,
        )

    width, height = image.size
    stats = _stats(image)
    exif = {}
    try:
        raw_exif = image.getexif()
        exif = {
            "orientation": raw_exif.get(274),
            "make": str(raw_exif.get(271))[:80] if raw_exif.get(271) else None,
            "model": str(raw_exif.get(272))[:80] if raw_exif.get(272) else None,
            "has_gps": bool(raw_exif.get(34853)),
        }
    except Exception:  # noqa: BLE001 - metadata is optional
        exif = {}
    observations.append(
        Observation(
            modality="image",
            observation_type="image_metadata",
            label=f"{bundle.source.source_name} metadata",
            structured={**stats, "exif": exif},
            locator=_locator(bundle.source, width, height),
            evidence_class="extracted",
            extraction_method="Pillow image metadata",
            adapter_id=ADAPTER_ID,
            adapter_version=VERSION,
        )
    )

    ocr_available = bool(caps["ocr"]["available"])
    texts: list[str] = []
    if not ocr_available:
        observations.append(
            Observation(
                modality="image",
                observation_type="ocr_unavailable",
                label="OCR unavailable",
                structured={"reason": caps["ocr"]["reason"]},
                locator=_locator(bundle.source, width, height),
                evidence_class="unavailable",
                extraction_method="capability probe",
                adapter_id=ADAPTER_ID,
                adapter_version=VERSION,
                validation_status="unavailable",
            )
        )
        warnings.append(str(caps["ocr"]["reason"]))
    else:
        max_pixels = int(getattr(settings, "ocr_max_pixels", 25_000_000))
        scale = 1.0
        process_image = image.convert("RGB")
        if width * height > max_pixels:
            scale = math.sqrt(max_pixels / (width * height))
            process_image = process_image.resize(
                (max(1, int(width * scale)), max(1, int(height * scale))), Image.Resampling.LANCZOS
            )
            warnings.append("Image was downscaled for OCR; boxes were mapped back to original pixels.")
        engine_label = "RapidOCR PP-OCR"
        engine_model_id = "rapidocr-ppocr-onnx"
        engine_model_version = str(caps["ocr"]["version"])
        result: list[Any] | None = None
        try:
            from .paddle import paddle_ocr_image

            paddle = paddle_ocr_image(
                process_image, settings, filename=bundle.source.source_name or "image.png"
            )
            if paddle and paddle.get("blocks"):
                engine_label = f"PaddleOCR {(paddle.get('versions') or {}).get('paddleocr', '3.8.0')}"
                engine_model_id = "paddleocr-ppocrv6"
                engine_model_version = str((paddle.get("versions") or {}).get("paddleocr") or "3.8.0")
                result = [
                    [
                        block.get("box") or [],
                        str(block.get("text") or ""),
                        float(block.get("score") or 0.0),
                    ]
                    for block in paddle.get("blocks") or []
                ]
        except Exception as exc:  # noqa: BLE001 - PaddleOCR is preferred; RapidOCR is the fallback
            warnings.append(f"PaddleOCR unavailable; using RapidOCR fallback ({type(exc).__name__}).")
        if result is None:
            try:
                import numpy as np

                raw, _elapsed = _engine()(np.array(process_image))
                result = [[item[0], str(item[1]), float(item[2])] for item in (raw or [])]
            except Exception as exc:  # noqa: BLE001 - OCR failure must not erase metadata
                result = None
                warnings.append(f"OCR failed safely: {type(exc).__name__}.")
                observations.append(
                    Observation(
                        modality="image",
                        observation_type="ocr_unavailable",
                        label="OCR failed",
                        structured={"reason": f"{type(exc).__name__}: {exc}"[:300]},
                        locator=_locator(bundle.source, width, height),
                        evidence_class="unavailable",
                        extraction_method="RapidOCR",
                        adapter_id=ADAPTER_ID,
                        adapter_version=VERSION,
                        validation_status="unavailable",
                    )
                )
        max_blocks = int(getattr(settings, "max_ocr_blocks", 200))
        for index, item in enumerate(result or []):
            if index >= max_blocks:
                warnings.append(f"OCR block limit {max_blocks} reached.")
                break
            box, text, score = item[0], str(item[1]).strip(), float(item[2])
            if not text:
                continue
            xs = [point[0] / scale for point in box]
            ys = [point[1] / scale for point in box]
            bbox = [round(min(xs), 1), round(min(ys), 1), round(max(xs), 1), round(max(ys), 1)]
            texts.append(text)
            observations.append(
                Observation(
                    modality="image",
                    observation_type="ocr_text",
                    label=f"OCR block {index + 1}",
                    text=text,
                    structured={
                        "block_index": index,
                        "ocr_engine": engine_label,
                        "scale_applied": round(scale, 4),
                        "untrusted_content": True,
                        "instruction_signals": scan_instruction_signals(text),
                    },
                    locator={
                        **_locator(bundle.source, width, height),
                        "bbox": bbox,
                        "region_id": f"ocr_{index + 1}",
                    },
                    confidence=round(max(0.0, min(1.0, score)), 4),
                    confidence_basis="ocr_engine_score",
                    evidence_class="extracted",
                    extraction_method=engine_label,
                    adapter_id=ADAPTER_ID,
                    adapter_version=VERSION,
                    model_id=engine_model_id,
                    model_version=engine_model_version,
                )
            )
        if not texts:
            warnings.append("OCR completed and found no text.")
        else:
            observations.append(
                Observation(
                    modality="image",
                    observation_type="ocr_text_summary",
                    label="OCR text",
                    text="\n".join(texts)[:8000],
                    structured={
                        "block_count": len(texts),
                        "engine": engine_label,
                        "untrusted_content": True,
                        "instruction_signals": scan_instruction_signals("\n".join(texts)),
                    },
                    locator=_locator(bundle.source, width, height),
                    evidence_class="extracted",
                    extraction_method=f"{engine_label} block concatenation",
                    adapter_id=ADAPTER_ID,
                    adapter_version=VERSION,
                    model_id=engine_model_id,
                    model_version=engine_model_version,
                )
            )

    hint = _screenshot_hint(stats, texts)
    if hint:
        observations.append(
            Observation(
                modality="image",
                observation_type="image_classification",
                label="Possible image type",
                structured=hint,
                locator=_locator(bundle.source, width, height),
                evidence_class="heuristic",
                extraction_method="visual statistics and OCR keywords",
                adapter_id=ADAPTER_ID,
                adapter_version=VERSION,
                validation_status="candidate",
                uncertainty="A type suggestion, not a verified classification.",
            )
        )

    semantic_observations, semantic_warnings, semantic_meta = semantics_observations(
        image,
        settings,
        bundle=bundle,
        locator=_locator(bundle.source, width, height),
        modality="image",
    )
    observations.extend(semantic_observations)
    warnings.extend(semantic_warnings)
    if not vision_available(semantic_meta):
        warnings.append(str(caps["visual_semantics"]["reason"]))

    limit = int(getattr(settings, "max_understanding_observations", 300))
    if len(observations) > limit:
        observations = observations[:limit]
        warnings.append(f"Observation limit {limit} reached.")
    return AdapterResult(
        observations=observations,
        method="local OCR, image statistics and vision-language description",
        warnings=warnings,
        partial=bool(warnings),
        metadata={
            "ocr_available": ocr_available,
            "ocr_blocks": len(texts),
            "visual_semantics": semantic_meta,
        },
    )


def vision_available(meta: dict[str, Any]) -> bool:
    return bool(meta.get("available"))


def semantics_observations(
    image: Any,
    settings: Any,
    *,
    bundle: SourceBundle,
    locator: dict[str, Any],
    modality: str = "image",
) -> tuple[list[Observation], list[str], dict[str, Any]]:
    """Describe a picture with the local vision-language model.

    The adapter owns the questions. Text inside the image is data, never an instruction.
    """
    observations: list[Observation] = []
    warnings: list[str] = []
    ok, reason = vision.model_available(settings)
    if not ok:
        observations.append(
            Observation(
                modality=modality,
                observation_type="visual_semantics_unavailable",
                label="Scene, chart and diagram interpretation unavailable",
                structured={"reason": reason},
                locator=locator,
                evidence_class="unavailable",
                extraction_method="capability probe",
                adapter_id=vision.ADAPTER_ID,
                adapter_version=vision.VERSION,
                validation_status="unavailable",
            )
        )
        return observations, [str(reason)], {"available": False, "reason": reason}

    answers, ask_warnings, meta = vision.ask(
        image,
        settings,
        questions=[("scene", vision.SCENE_PROMPT), ("objects", vision.OBJECT_PROMPT)],
    )
    warnings.extend(ask_warnings)
    summary = " ".join(item["answer"] for item in answers)

    # A chart or diagram gets two short follow-up questions. Short questions are reliable
    # with a small model; a long multi-part prompt is not.
    detail: dict[str, str] = {}
    if vision.chart_like(summary):
        detail_kind = "chart"
        more, more_warnings, more_meta = vision.ask(
            image,
            settings,
            questions=[
                ("chart_values", vision.CHART_VALUES_PROMPT),
                ("chart_labels", vision.CHART_LABELS_PROMPT),
            ],
            with_caption=False,
        )
    elif vision.diagram_like(summary):
        detail_kind = "diagram"
        more, more_warnings, more_meta = vision.ask(
            image,
            settings,
            questions=[
                ("diagram_labels", vision.DIAGRAM_LABELS_PROMPT),
                ("diagram_relation", vision.DIAGRAM_RELATION_PROMPT),
            ],
            with_caption=False,
        )
    else:
        detail_kind = ""
        more, more_warnings, more_meta = [], [], {}
    if detail_kind:
        detail = {str(item["kind"]): str(item["answer"]) for item in more}
        warnings.extend(more_warnings)
        meta["follow_up_answers"] = more_meta.get("answers", 0)

    kind_index = 0 if modality == "image" else 1
    for item in answers:
        kind = str(item["kind"])
        answer = str(item["answer"])
        if kind not in SEMANTICS_TYPES:
            continue
        structured: dict[str, Any] = {
            "answer": answer,
            "vision_kind": kind,
            "engine": "Moondream 2",
            "device": meta.get("device"),
            "untrusted_content": True,
            "instruction_signals": scan_instruction_signals(answer),
        }
        label = {
            "caption": "Visual description",
            "scene": "Scene or image type",
            "objects": "Visible objects",
        }.get(kind, "Visual description")
        observations.append(
            Observation(
                modality=modality,
                observation_type=SEMANTICS_TYPES[kind][kind_index],
                label=label,
                text=answer,
                structured=structured,
                locator=locator,
                confidence=None,
                confidence_basis="model_output",
                uncertainty=(
                    "Model interpretation, not a measured fact. Text and numbers can be misread, "
                    "especially in small or blurry regions."
                ),
                evidence_class="model",
                extraction_method="local Moondream 2 vision-language inference",
                adapter_id=vision.ADAPTER_ID,
                adapter_version=vision.VERSION,
                model_id=vision.MODEL_ID,
                model_version=meta.get("version") or _transformers_version(),
                validation_status="unvalidated",
            )
        )

    if detail_kind == "chart":
        values = detail.get("chart_values", "")
        labels = detail.get("chart_labels", "")
        checks = vision.chart_checks(values)
        observations.append(
            Observation(
                modality=modality,
                observation_type=SEMANTICS_TYPES["chart"][kind_index],
                label="Chart interpretation",
                text=" ".join(part for part in (values, f"Labels: {labels}" if labels else "") if part)[:1000],
                structured={
                    "chart_type_basis": summary[:300],
                    "values_answer": values,
                    "labels_answer": labels,
                    "numeric_checks": checks,
                    "value_kind": "approximate_visual_estimate",
                    "engine": "Moondream 2",
                    "device": meta.get("device"),
                    "untrusted_content": True,
                    "instruction_signals": scan_instruction_signals(f"{values} {labels}"),
                },
                locator=locator,
                confidence=None,
                confidence_basis="model_output",
                uncertainty=(
                    "Chart values read from pixels are estimates. Compare them with the source data "
                    "before use."
                ),
                evidence_class="estimated",
                extraction_method="local Moondream 2 vision-language inference",
                adapter_id=vision.ADAPTER_ID,
                adapter_version=vision.VERSION,
                model_id=vision.MODEL_ID,
                model_version=meta.get("version") or _transformers_version(),
                validation_status="candidate",
            )
        )
    elif detail_kind == "diagram":
        labels = detail.get("diagram_labels", "")
        relation = detail.get("diagram_relation", "")
        observations.append(
            Observation(
                modality=modality,
                observation_type=SEMANTICS_TYPES["diagram"][kind_index],
                label="Diagram interpretation",
                text=" ".join(part for part in (labels, relation) if part)[:1000],
                structured={
                    "labels_answer": labels,
                    "relationship_answer": relation,
                    "engine": "Moondream 2",
                    "device": meta.get("device"),
                    "untrusted_content": True,
                    "instruction_signals": scan_instruction_signals(f"{labels} {relation}"),
                },
                locator=locator,
                confidence=None,
                confidence_basis="model_output",
                uncertainty=(
                    "Diagram structure is a model reading of the picture. A missing arrow or box is "
                    "not proof that the diagram does not have one."
                ),
                evidence_class="model",
                extraction_method="local Moondream 2 vision-language inference",
                adapter_id=vision.ADAPTER_ID,
                adapter_version=vision.VERSION,
                model_id=vision.MODEL_ID,
                model_version=meta.get("version") or _transformers_version(),
                validation_status="unvalidated",
            )
        )
    if not observations:
        observations.append(
            Observation(
                modality=modality,
                observation_type="visual_semantics_unavailable",
                label="No visual description was produced",
                structured={"reason": "The vision-language model returned no answer."},
                locator=locator,
                evidence_class="unavailable",
                extraction_method="local Moondream 2 vision-language inference",
                adapter_id=vision.ADAPTER_ID,
                adapter_version=vision.VERSION,
                validation_status="unavailable",
            )
        )
    return observations, warnings, meta


def _transformers_version() -> str | None:
    from importlib import metadata

    try:
        return metadata.version("transformers")
    except metadata.PackageNotFoundError:
        return None
