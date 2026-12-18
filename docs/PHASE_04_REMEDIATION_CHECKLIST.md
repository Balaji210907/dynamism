# DYNAMISM — Phase 04 Remediation Checklist

| Field | Value |
|---|---|
| Document | PHASE_04_REMEDIATION_CHECKLIST.md |
| Version | 2.0.0 |
| Date | 2026-12-14 |
| Phase | 04 — Universal Multimodal Understanding Engine |

Every item is complete and has an executed check. Nothing here is "planned".

---

## 1. Build tasks

| ID | Task | Priority | Check | State |
|---|---|---|---|---|
| P04-T01 | Scanned PDF page OCR with page locators | P0 | `test_scanned_pdf_pages_are_ocr_read` | DONE |
| P04-T02 | Real local ASR with segment timestamps and language | P0 | `test_speech_transcription_with_timestamps` | DONE |
| P04-T03 | Video audio transcription | P0 | `test_video_audio_transcription_with_timestamps` | DONE |
| P04-T04 | PPTX chart data as numbers with slide locator | P1 | `test_pptx_chart_data_is_read_as_numbers` | DONE |
| P04-T05 | Cancellation of queued and running understanding | P1 | `test_cancelled_understanding_job_stays_cancelled` | DONE |
| P04-T06 | Job ID on cross-modal observations | P1 | Provenance assertions in the integration test | DONE |
| P04-T07 | Shared untrusted-content scanner for OCR, transcript, document text | P0 | `test_prompt_injection_text_in_an_image_stays_inert_data` | DONE |
| P04-T08 | Diagram and scene semantics | P1 | `test_image_description_uses_local_vision_model` | DONE |
| P04-T09 | Speaker diarization and speaker turns | P1 | `test_two_speaker_audio_is_diarized` | DONE |
| P04-T10 | Chart values from raster images | P1 | `test_raster_chart_is_interpreted_as_an_estimate` | DONE |
| P04-T11 | Transcript summary, topics and action candidates | P2 | `test_two_speaker_audio_is_diarized` | DONE |
| P04-T12 | Document figures and captions | P1 | `test_docx_figures_and_captions_are_found` | DONE |
| P04-T13 | Table relationship and trend candidates | P2 | `test_spreadsheet_relationships_and_trends_are_candidates` | DONE |
| P04-T14 | Vision answers marked untrusted with no confidence | P0 | `test_vision_answers_are_untrusted_model_output` | DONE |
| P04-T15 | Capability probe reports real model, device and reason | P0 | `test_capability_report_is_local_and_honest` | DONE |
| P04-T16 | Frontend speaker, model and locator display | P2 | Live source page with a chart upload; `npm run typecheck`, `npm run build`, vitest | DONE |
| P04-T17 | Benchmark with model-backed sources and GPU memory | P2 | `benchmarks/run_understanding.py --runs 3` | DONE |

## 2. Definition of done for each task

1. The production code exists and is used by the worker path.
2. A test or a measured run proves the behaviour.
3. The failure path is safe: a missing model gives an `unavailable` row, not a crash.
4. Documentation states the limit honestly.

All seventeen tasks meet these four points.

## 3. Model provisioning (operator steps, run once)

| Step | Command | Result on this machine |
|---|---|---|
| Install media stack | `pip install -r apps/api/requirements-media.txt` | Done; plus a matching torch build |
| Install GPU torch | `pip install --index-url https://download.pytorch.org/whl/cu128 torch` | torch 2.11.0+cu128, CUDA available |
| Fetch ASR model | `.venv/Scripts/python.exe scripts/fetch_asr_model.py` | Whisper `tiny.en`, 75 MB, MIT |
| Fetch diarization models | `.venv/Scripts/python.exe scripts/fetch_diarization_models.py` | 6 MB segmentation (MIT) + 28 MB embedding (Apache-2.0) |
| Fetch vision model | `.venv/Scripts/python.exe scripts/fetch_vision_model.py` | Moondream 2 2025-06-21, 3.6 GB, Apache-2.0 |

## 4. Risks accepted with the fix

| Risk | Mitigation in place |
|---|---|
| A 2B vision model can misread small text and numbers | Chart rows are `estimated` + `candidate`; every answer carries an uncertainty note |
| Diarization can split or merge speakers | Cluster labels only; overlap ratio recorded per segment; uncertainty note |
| Model load costs about 14 s in a fresh worker | Models are cached per process; the benchmark records the cold and warm numbers |
| Worker memory rises to about 4.7 GB with vision loaded | Recorded in the benchmark; the model is optional and can be disabled by setting |
| Model runtime import inside the worker | Documented in ADR-042; the security test still blocks cloud clients everywhere |
