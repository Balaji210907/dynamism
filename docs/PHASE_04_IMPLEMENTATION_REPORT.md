# DYNAMISM — Phase 04 Implementation Report

| Field | Value |
|---|---|
| Document | PHASE_04_IMPLEMENTATION_REPORT.md |
| Version | 2.0.0 |
| Date | 2026-12-14 |
| Phase | 04 — Universal Multimodal Understanding Engine |

**PHASE 04 STATUS: FULLY COMPLETED**

Phase 04 now runs three local model families next to the deterministic parsers: Whisper
speech recognition, sherpa-onnx speaker diarization, and the Moondream 2 vision-language
model. Every model is optional, local, and reported honestly when it is absent.

---

## 1. What was added in this round

| Item | Kind | Change |
|---|---|---|
| `services/understanding/vision.py` | new adapter | Moondream 2 caption, scene, object, diagram and chart questions through PyTorch and Transformers. One image is encoded once and reused for every question. |
| `services/understanding/diarization.py` | new adapter | sherpa-onnx speaker segmentation plus CAM++ embeddings, with overlap-based transcript alignment and speaker-turn grouping. |
| `services/understanding/asr.py` | rewritten (1.1) | Segment collection first, then diarization, then speaker-labelled observations, then an extractive summary, topic and action-candidate observation. |
| `services/understanding/image.py` | extended | Vision-language observations joined to OCR: description, scene, objects, chart interpretation (estimated), diagram interpretation. |
| `services/understanding/media.py` | extended | Up to three sampled video frames are described by the vision model, with frame time and size in the locator. |
| `services/understanding/capabilities.py` | extended | Real probes for `visual_semantics` and `diarization`, two new adapter entries, device and model reporting. |
| `config.py` | extended | Twelve new settings for diarization and vision, all overridable by environment variable. |
| `scripts/fetch_vision_model.py` | new script | Explicit, one-time download of a pinned model revision. |
| `scripts/fetch_diarization_models.py` | new script | Explicit, one-time download of the segmentation and embedding models. |
| `docs/ARCHITECTURE_DECISION_RECORDS.md` | extended | ADR-042 records why understanding adapters load models in-process. ADR-004 notes the amendment. |
| `apps/web/components/understanding/understanding-panel.tsx` | extended | Speaker chip, model names for speech and vision, speaker shown in locator text. |

## 2. Models used, with licence and size

| Capability | Model | Licence | Size on disk | Runtime | Device measured |
|---|---|---|---|---|---|
| Speech to text | Whisper `tiny.en` (OpenAI) | MIT | 75 MB | faster-whisper 1.2.1 / CTranslate2 | CPU int8 |
| Speaker diarization | pyannote/segmentation-3.0, converted to ONNX | MIT | 5.7 MB | sherpa-onnx 2.0.4 | CPU |
| Speaker embeddings | 3D-Speaker CAM++ English, ONNX | Apache-2.0 | 28 MB | sherpa-onnx 2.0.4 | CPU |
| Vision-language | Moondream 2, revision 2025-06-21 | Apache-2.0 | 3.6 GB | PyTorch 2.11.0+cu128, Transformers 4.57.6 | CUDA (RTX 5060 Laptop, 8 GB) |

No model weight is committed or downloaded by the application. Each script is run once by
the operator, and `models/whisper/`, `models/vision/` and `models/diarization/` are
gitignored.

## 3. How the pipeline works now

### Image

1. Pillow metadata, EXIF summary and visual statistics (`image.analyze`).
2. RapidOCR text blocks with boxes and scores, downscaled images mapped back.
3. Vision model: short caption, scene or image type, object list.
4. If the scene answer reads as a chart: two short questions for values and labels, then a
   numeric check on the answer. Result class is `estimated`, status `candidate`.
5. If the scene answer reads as a diagram: label list and box relationship, class `model`.
6. Heuristic screenshot hint from statistics and OCR keywords, class `heuristic`.

### Audio

1. Container metadata and WAV silence runs.
2. Whisper transcript with segment timestamps, language and average-log-probability
   confidence.
3. Diarization turns from sherpa-onnx; every transcript segment gets the speaker with the
   largest time overlap and that overlap ratio.
4. `speaker_segment` rows group consecutive segments by speaker.
5. `transcript_insights`: frequency-weighted extractive summary, keyword topics and
   action-phrase candidates, class `heuristic`, status `candidate`.

### Video

1. Container metadata, even frame sampling, histogram scene-change candidates.
2. RapidOCR on the first six sampled frames.
3. Vision description on the first three sampled frames, with frame index and timestamp.
4. The same audio pipeline as audio files, including diarization.

### Cross-modal

Unchanged in contract: entity links and numeric difference candidates across sources in
one task, always `candidate`, never a verified contradiction.

## 4. Uncertainty handling

| Result kind | Evidence class | Validation status | Confidence |
|---|---|---|---|
| OCR text, PDF page text, container metadata | `extracted` | `unvalidated` | OCR score only |
| PPTX chart data, silence runs, frame sampling | `deterministic` | `unvalidated` | none |
| Extractive summary, screenshot hint, scene change | `heuristic` | `candidate` | none |
| Chart values read from pixels | `estimated` | `candidate` | none |
| Caption, scene, objects, diagram, transcript, speakers | `model` | `unvalidated` | ASR average log probability only |
| Missing model or capability | `unavailable` | `unavailable` | none |

No row is ever written with `validation_status = verified`. Phase 05 owns verification.

## 5. Security controls added

| Control | Behaviour |
|---|---|
| Untrusted image text | Every vision answer carries `untrusted_content: true` and instruction signals. |
| Prompt ownership | The adapter owns all questions. Image text is never inserted into a prompt. |
| No network | Model loading and inference are file-local. No adapter opens a socket. |
| Bounded work | Pixel cap before the model, token cap per answer, wall-clock budget per image, frame cap per video, turn cap per audio file. |
| Failure isolation | A model exception is caught and turned into an `unavailable` observation plus a warning. The rest of the source keeps its results. |
| Process boundary | Models run inside the worker, so a model crash fails one job. Retry and cancel rules are unchanged. |

## 6. Capability report

`GET /api/v1/sources/{id}/observations` returns the adapter report. It now contains:

```json
{
  "visual_semantics": {"available": true, "engine": "Moondream 2 through PyTorch and Transformers (local)",
                        "model": "moondream2-2025-06-21", "device": "cuda", "reason": null},
  "diarization": {"available": true, "engine": "sherpa-onnx (local, CPU)",
                   "model": "pyannote-segmentation-3.0 + 3D-Speaker CAM++", "reason": null}
}
```

When a model is missing, `available` is `false`, `reason` names the missing model and the
script that adds it, and the engine field is `null`.

## 7. Known limitations, stated plainly

| Limitation | Impact | Why it stays |
|---|---|---|
| Speaker labels are clusters | `speaker_1` is not a person's name | Identity attribution needs enrolment data, which Phase 05+ owns |
| No overlap separation | Two people talking at once appear as one speaker | Requires a separation model; not in Phase 04 scope |
| Chart numbers are estimates | Values can be read wrong | The row is `estimated` + `candidate` and never a verified fact |
| Dense or tiny diagrams | Labels can be missed | A 2B model at 378 px input has a real resolution limit |
| CPU inference for vision is slow | About 140 s per image without CUDA | The adapter uses CUDA when PyTorch sees it, else CPU with a time budget |
| Whisper `tiny.en` is small | Word error rate is higher than larger models | Model choice is opt-in; `scripts/fetch_asr_model.py --size base.en` changes it |
| Understanding runs in the worker | A heavy model slows other jobs | Documented in ADR-042; Phase 06 can move it behind the router |

## 8. Files changed

New: `services/understanding/vision.py`, `services/understanding/diarization.py`,
`scripts/fetch_vision_model.py`, `scripts/fetch_diarization_models.py`,
`tests/integration/test_understanding_model_backed.py`.

Changed: `config.py`, `services/understanding/{asr,image,media,capabilities}.py`,
`requirements-media.txt`, `.gitignore`, `benchmarks/run_understanding.py`,
`tests/unit/test_understanding_units.py`, `tests/integration/test_understanding_flow.py`,
`tests/security/{test_understanding_security,test_security_foundation}.py`,
`apps/web/components/understanding/understanding-panel.tsx`, `apps/web/lib/types.ts`,
and the Phase 04 documents plus ADR-042.
