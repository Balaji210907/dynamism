"""OCR for scanned PDF pages without a PDF renderer.

A scanned page usually holds one embedded image and no text layer. pypdf can return that
image, and the local RapidOCR engine can read it. Rendering PDF content streams is not
attempted: pages that are vector-only and have no text stay unreadable and say so.

Every box is reported in the embedded image's own pixel space, with the scale that was
applied for OCR, so a caller can map it back to the original image.
"""

from __future__ import annotations

import io
import math
from typing import Any

from ...context import get_store
from ..security.untrusted import scan_instruction_signals
from .capabilities import probe
from .types import Observation, SourceBundle

ADAPTER_ID = "pdf.page_ocr"
VERSION = "1.0"
MIN_TEXT_CHARS = 20


def _locator(page_number: int, width: int, height: int) -> dict[str, Any]:
    return {
        "scope": "pdf_page",
        "page_number": page_number,
        "original_width": width,
        "original_height": height,
        "coordinate_space": "page_image_pixels",
    }


def _ocr_image(
    image: Any, max_pixels: int, settings: Any = None
) -> tuple[list[dict[str, Any]], float, list[str]]:
    from PIL import Image

    from .capabilities import probe
    from .image import _engine

    warnings: list[str] = []
    caps = probe()
    width, height = image.size
    scale = 1.0
    process = image.convert("RGB")
    if width * height > max_pixels:
        scale = math.sqrt(max_pixels / (width * height))
        process = process.resize(
            (max(1, int(width * scale)), max(1, int(height * scale))), Image.Resampling.LANCZOS
        )
        warnings.append("A scanned page image was downscaled for OCR; boxes were mapped back to the page image.")
    engine_label = "RapidOCR PP-OCR"
    engine_model_id = "rapidocr-ppocr-onnx"
    engine_model_version = str(caps["ocr"]["version"])
    blocks: list[dict[str, Any]] = []
    paddle_blocks: list[dict[str, Any]] | None = None
    if settings is not None:
        try:
            from .paddle import paddle_ocr_image

            paddle = paddle_ocr_image(process, settings)
            if paddle and paddle.get("blocks"):
                engine_label = f"PaddleOCR {(paddle.get('versions') or {}).get('paddleocr', '3.8.0')}"
                engine_model_id = "paddleocr-ppocrv6"
                engine_model_version = str((paddle.get("versions") or {}).get("paddleocr") or "3.8.0")
                paddle_blocks = []
                for block in paddle.get("blocks") or []:
                    box = block.get("box") or []
                    if not box:
                        continue
                    xs = [point[0] / scale for point in box]
                    ys = [point[1] / scale for point in box]
                    paddle_blocks.append(
                        {
                            "text": str(block.get("text") or "").strip(),
                            "confidence": round(max(0.0, min(1.0, float(block.get("score") or 0.0))), 4),
                            "bbox": [round(min(xs), 1), round(min(ys), 1), round(max(xs), 1), round(max(ys), 1)],
                            "engine": engine_label,
                            "model_id": engine_model_id,
                            "model_version": engine_model_version,
                        }
                    )
        except Exception as exc:  # noqa: BLE001 - RapidOCR is the fallback when PaddleOCR is unavailable
            warnings.append(f"PaddleOCR unavailable; using RapidOCR fallback ({type(exc).__name__}).")
    if paddle_blocks:
        return [block for block in paddle_blocks if block["text"]], scale, warnings
    try:
        import numpy as np

        result, _elapsed = _engine()(np.array(process))
    except Exception as exc:  # noqa: BLE001 - OCR failure stays local
        warnings.append(f"RapidOCR failed safely ({type(exc).__name__}).")
        result = None
    for item in result or []:
        box, text, score = item[0], str(item[1]).strip(), float(item[2])
        if not text:
            continue
        xs = [point[0] / scale for point in box]
        ys = [point[1] / scale for point in box]
        blocks.append(
            {
                "text": text,
                "confidence": round(max(0.0, min(1.0, score)), 4),
                "bbox": [round(min(xs), 1), round(min(ys), 1), round(max(xs), 1), round(max(ys), 1)],
                "engine": engine_label,
                "model_id": engine_model_id,
                "model_version": engine_model_version,
            }
        )
    return blocks, scale, warnings


def ocr_scanned_pages(
    bundle: SourceBundle, settings: Any, *, page_numbers: list[int]
) -> tuple[list[Observation], list[str], dict[str, Any]]:
    """Read embedded page images for the given pages that have no usable text."""
    observations: list[Observation] = []
    warnings: list[str] = []
    metadata: dict[str, Any] = {"pages_requested": len(page_numbers), "pages_read": 0, "images_read": 0}
    caps = probe()
    if not page_numbers:
        return observations, warnings, metadata
    if not caps["ocr"]["available"]:
        observations.append(
            Observation(
                modality="document",
                observation_type="ocr_unavailable",
                label="Scanned pages were not read",
                structured={
                    "reason": caps["ocr"]["reason"],
                    "pages_without_text": len(page_numbers),
                    "page_numbers": page_numbers[:40],
                },
                locator={"scope": "document", "pages_without_text": len(page_numbers)},
                evidence_class="unavailable",
                extraction_method="local capability probe",
                adapter_id=ADAPTER_ID,
                adapter_version=VERSION,
                validation_status="unavailable",
            )
        )
        warnings.append(str(caps["ocr"]["reason"]))
        return observations, warnings, metadata

    from pypdf import PdfReader

    path = get_store().blob_path(bundle.source.content_hash)
    try:
        reader = PdfReader(str(path), strict=False)
    except Exception as exc:  # noqa: BLE001 - a broken PDF must not lose other results
        warnings.append(f"Scanned page OCR skipped: the PDF could not be reopened ({type(exc).__name__}).")
        return observations, warnings, metadata

    max_pages = int(getattr(settings, "max_ocr_pdf_pages", 20))
    max_blocks = int(getattr(settings, "max_ocr_blocks", 200))
    max_pixels = int(getattr(settings, "ocr_max_pixels", 25_000_000))
    targets = sorted({number for number in page_numbers if 1 <= number <= len(reader.pages)})[:max_pages]
    if len([n for n in page_numbers if 1 <= n <= len(reader.pages)]) > max_pages:
        warnings.append(f"Scanned page OCR stopped at the {max_pages}-page limit.")

    from PIL import Image, UnidentifiedImageError

    for number in targets:
        try:
            page = reader.pages[number - 1]
        except Exception as exc:  # noqa: BLE001 - one damaged page must not stop the rest
            warnings.append(f"Page {number} could not be opened ({type(exc).__name__}).")
            continue
        try:
            images = list(page.images)[:2]
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"Page {number} image objects could not be read ({type(exc).__name__}).")
            continue
        page_texts: list[str] = []
        page_engines: list[str] = []
        page_models: list[tuple[str, str]] = []
        for image_index, image_file in enumerate(images):
            try:
                image = Image.open(io.BytesIO(image_file.data))
                image.load()
            except (UnidentifiedImageError, OSError, ValueError) as exc:
                warnings.append(f"Page {number} image {image_index + 1} is not decodable ({type(exc).__name__}).")
                continue
            width, height = image.size
            try:
                blocks, scale, image_warnings = _ocr_image(image, max_pixels, settings)
            except Exception as exc:  # noqa: BLE001 - OCR failure must stay local
                warnings.append(f"Page {number} OCR failed safely ({type(exc).__name__}).")
                continue
            warnings.extend(image_warnings)
            metadata["images_read"] += 1
            for block in blocks[:max_blocks]:
                page_texts.append(block["text"])
                page_engines.append(str(block.get("engine", "RapidOCR PP-OCR")))
                page_models.append((str(block.get("model_id", "rapidocr-ppocr-onnx")), str(block.get("model_version", caps["ocr"]["version"]))))
                signals = scan_instruction_signals(block["text"])
                observations.append(
                    Observation(
                        modality="document",
                        observation_type="ocr_text",
                        label=f"Scanned page {number} text block",
                        text=block["text"],
                        structured={
                            "page_number": number,
                            "image_index": image_index,
                            "ocr_engine": block.get("engine", "RapidOCR PP-OCR"),
                            "scale_applied": round(scale, 4),
                            "untrusted_content": True,
                            "instruction_signals": signals,
                        },
                        locator={
                            **_locator(number, width, height),
                            "bbox": block["bbox"],
                            "region_id": f"p{number}_i{image_index + 1}_ocr_{len(page_texts)}",
                        },
                        confidence=block["confidence"],
                        confidence_basis="ocr_engine_score",
                        evidence_class="extracted",
                        extraction_method=f"pypdf page image + {block.get('engine', 'RapidOCR')}",
                        adapter_id=ADAPTER_ID,
                        adapter_version=VERSION,
                        model_id=block.get("model_id", "rapidocr-ppocr-onnx"),
                        model_version=block.get("model_version", caps["ocr"]["version"]),
                        uncertainty=None if block["confidence"] >= 0.5 else "Low OCR score for this block.",
                    )
                )
        if page_texts:
            metadata["pages_read"] += 1
            joined = "\n".join(page_texts)
            observations.append(
                Observation(
                    modality="document",
                    observation_type="page_ocr_text",
                    label=f"Scanned page {number} text",
                    text=joined[:8000],
                    structured={
                        "page_number": number,
                        "block_count": len(page_texts),
                        "untrusted_content": True,
                        "instruction_signals": scan_instruction_signals(joined),
                    },
                    locator={"scope": "pdf_page", "page_number": number},
                    evidence_class="extracted",
                    extraction_method=f"{'/'.join(dict.fromkeys(page_engines))} block concatenation",
                    adapter_id=ADAPTER_ID,
                    adapter_version=VERSION,
                    model_id=page_models[0][0] if page_models else "rapidocr-ppocr-onnx",
                    model_version=page_models[0][1] if page_models else caps["ocr"]["version"],
                )
            )
        else:
            warnings.append(f"Page {number} has no text layer and no readable embedded image.")
    return observations, warnings, metadata
