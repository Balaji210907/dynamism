# DYNAMISM — PaddleOCR Integration

| Field | Value |
|---|---|
| Date | 2026-12-17 |
| PaddleOCR version | 3.8.0 |
| PaddlePaddle | 3.3.1 |
| PaddleX | 3.8.0 |
| Environment | `.venv-paddle` (isolated from `.venv`) |
| Model cache | `models/paddleocr` (1.9 GB) |
| Runtime | Local CPU (no cloud API) |
| Licence | Apache-2.0 (PaddleOCR, PaddlePaddle) |

## 1. Installed components

- PP-OCRv6 medium text detection + recognition models (text OCR pipeline).
- PP-StructureV3 document structure pipeline with PP-DocLayout for layout regions and reading order.
- Optional seal/formula/chart recognition disabled (their extra models were not installed/validated).

Official sources checked before implementation:
- https://github.com/PaddlePaddle/PaddleOCR/releases
- https://www.paddleocr.ai/main/en/
- https://www.paddleocr.ai/main/en/version3.x/installation.html

PaddleOCR 3.8.0 was installed from PyPI; PaddleOCR-VL-1.8 was not installed because it needs a separate VLM runtime and more VRAM than the current 8 GB card can hold together with Qwen. PP-OCRv6 and PP-StructureV3 run on CPU reliably.

## 2. Isolated worker and adapter

- `scripts/paddle_ocr_worker.py`: runs inside `.venv-paddle`; supports `--health`, mode `ocr`, mode `structure`.
- `services/model_gateway/adapters/paddleocr.py`: gateway adapter; starts the worker subprocess with `PADDLE_PDX_CACHE_HOME=<repo>/models/paddleocr`, captures JSON from stdout, enforces timeout, returns structured text/boxes/confidence and layout/structure data.
- Gateway route: `POST /v1/ocr` with `{image_base64, filename, mode: "ocr"|"structure", lang}`.
- Registry ID: `mdl_paddleocr_ppocrv5` (runtime `paddleocr`, runtime_ref `paddleocr-ppocrv5`).

Worker implementation details:
- CPU flags: `enable_mkldnn=False`, `enable_hpi=False` (oneDNN PIR path fails on PaddlePaddle 3.3.1 on this Windows build).
- `paddlex[ocr]` extras installed; `tokenizers==0.21.4` pinned (1.0.0 lacked `from_buffer`).
- Structure parsing reads `result.json["res"]`; `_clean_box` handles 4-value coordinates.

## 3. API/understanding integration

- `apps/api/dynamism/services/understanding/paddle.py`: `paddle_ocr_image()` calls the API InferenceRouter `ocr()` capability and normalises results.
- Image understanding (`image.py`) and scanned PDF pages (`pdf_pages.py`) prefer PaddleOCR through the router and fall back to RapidOCR with a warning if the route fails.
- OCR blocks record `model_id: paddleocr-ppocrv6`, `model_version`, engine, bounding boxes, confidence, page number and source references. Page summaries now carry the engine/model that produced the blocks.

## 4. Live acceptance results observed

| Test | Result |
|---|---|
| Worker health | paddleocr 3.8.0, paddlepaddle 3.3.1, paddlex 3.8.0 |
| PNG OCR through gateway | "DYNAMISM OCR test 2026\nRevenue: 120 units" |
| Image-only PDF OCR through API pipeline | 7 OCR observations; "SCANNED REPORT 2026", "Quarterly revenue grew twelve percent", "Region North delivered 120 units" all found |
| Global live probe | PNG expected text found true; PDF expected text found true; models_seen includes `paddleocr-ppocrv6` and `moondream2-2025-06-21` |
| Structure mode | PP-StructureV3 + PP-DocLayout, 1 block, 3 layout regions, no warnings |
| Full scanned PDF → technical report | OCR evidence fed 11 CES evidence records; report generated with all content validation checks passed |

## 5. Limitations and not-yet-tested cases

- OCR runs on CPU; each gateway OCR request starts a worker subprocess (~10 s cold start per request).
- No character/word error-rate ground truth was created; accuracy is judged on readable sample text only, not a precision score.
- Not yet run live: rotated pages, skewed scans, multi-page table documents, dense complex layouts, formula extraction. These remain open test cases.
- Table recognition module is available but was not benchmarked on a real table fixture. Formula recognition is disabled.
- PaddleOCR-VL-1.8 document parsing was evaluated as too heavy for the 8 GB VRAM budget with Qwen loaded; not installed.
