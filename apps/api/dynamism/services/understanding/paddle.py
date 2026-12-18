"""PaddleOCR helper for the understanding pipeline.

Calls the local Model Gateway's ``/v1/ocr`` endpoint, which routes to the isolated
PaddleOCR runtime (``.venv-paddle``). Nothing here ships image data off the machine:
the gateway is on loopback and the worker loads models from ``models/paddleocr``.
"""

from __future__ import annotations

import io
from typing import Any


def paddle_ocr_image(
    image: Any,
    settings: Any,
    *,
    filename: str = "image.png",
    mode: str = "ocr",
    lang: str = "en",
) -> dict[str, Any] | None:
    """Run PaddleOCR on a PIL image through the Model Router.

    Returns the worker result, or ``None`` when the gateway has no usable OCR model.
    Transport or model errors propagate to the caller, which falls back to RapidOCR.
    """
    from ..models.router import InferenceRouter

    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    router = InferenceRouter(settings)
    response = router.ocr(buffer.getvalue(), filename=filename, mode=mode, lang=lang)
    result = response.get("result")
    if not isinstance(result, dict):
        return None
    result = dict(result)
    result["router_model"] = (response.get("model") or {}).get("id")
    return result
