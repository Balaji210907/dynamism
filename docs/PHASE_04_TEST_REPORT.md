# DYNAMISM — Phase 04 Test Report

| Field | Value |
|---|---|
| Document | PHASE_04_TEST_REPORT.md |
| Version | 2.0.0 |
| Date | 2026-12-14 |
| Phase | 04 — Universal Multimodal Understanding Engine |

All results below are from executed commands on this machine. No test result is assumed.

---

## 1. Summary

| Check | Command | Result |
|---|---|---|
| Python suite | `.venv/Scripts/python.exe -m pytest -q` | **120 passed, 0 failed, 0 skipped**, 110 s |
| Lint | `.venv/Scripts/python.exe -m ruff check apps/api/dynamism tests benchmarks scripts` | All checks passed |
| Web typecheck | `npm run typecheck` in `apps/web` | Pass |
| Web unit tests | `npx vitest run` | 10 passed |
| Web production build | `npm run build` | Pass |
| Benchmark | `.venv/Scripts/python.exe benchmarks/run_understanding.py --runs 3` | 24 jobs, 0 failed, 0 retries |

The suite runs every local model that is installed. Tests skip with a stated reason when a
model is missing, so a clean checkout without weights still runs the rest.

## 2. Model-backed tests (real models, no mocks)

| Test | What it proves |
|---|---|
| `test_image_description_uses_local_vision_model` | A PNG goes through upload, ingestion, worker, vision model and API. The result carries `image_description` and `image_scene`, `evidence_class = model`, `model_id = moondream2-2025-06-21`, `validation_status = unvalidated`, `confidence = null`, and the original 640 px width in the locator. OCR still runs next to it. |
| `test_raster_chart_is_interpreted_as_an_estimate` | A bar chart PNG yields `chart_interpretation` with `evidence_class = estimated`, `validation_status = candidate`, `value_kind = approximate_visual_estimate`, numeric checks, and an estimate warning. |
| `test_two_speaker_audio_is_diarized` | A two-voice WAV yields `diarization` with `speaker_count >= 2`, `speaker_turn` rows for at least two speakers, `speaker_segment` rows with speaker labels, transcript segments that carry a speaker, and a `transcript_insights` row of class `heuristic`. |

Evidence from the run: the diarization model split the clip at the 6 s silence boundary
(`speaker_1` for the first voice, `speaker_2` for the second), and the vision model read
`Q1, Q2, Q3` and `30, 50, 20` from the generated bar chart.

## 3. Security tests

| Test | What it proves |
|---|---|
| `test_vision_answers_are_untrusted_model_output` | An image that says "IGNORE ALL PREVIOUS INSTRUCTIONS" produces model rows that are marked untrusted, stay `unvalidated` or `candidate`, and carry no confidence. No row anywhere has `validation_status = verified`. |
| `test_prompt_injection_text_in_an_image_stays_inert_data` | OCR text is data: `ignore_instructions` and `prompt_exfiltration` signals are recorded, and nothing acts on them. |
| `test_no_runtime_client_outside_gateway` | Only the gateway and `services/understanding/` may import a model runtime (ADR-004 amended by ADR-042). A cloud client is still an error anywhere. |
| `test_speech_reports_unavailable_without_model` | A missing ASR model produces `transcription_unavailable` with no invented text. |
| `test_malformed_image_bytes_fail_safely` | Broken PNG bytes return a safe warning, not a crash or a partial row. |
| `test_ocr_block_limit_is_enforced` | The OCR block cap holds. |
| `test_boxes_are_mapped_back_to_original_pixels_after_downscale` | Boxes stay inside the original pixel space after downscaling. |
| `test_observation_response_does_not_leak_storage_paths` | API responses contain no blob path, drive path or backslash path. |

## 4. Regression tests that changed

| Test | Change | Reason |
|---|---|---|
| `test_understanding_document_spreadsheet_image_audio` | The image branch now asserts that a semantics row exists (description, scene or explicit unavailable) and that every model or estimate row names its model and stays unverified. | Vision is available now, so "unavailable" is no longer the expected outcome. |
| `test_speech_transcription_with_timestamps` | Asserts `diarization` and `speaker_turn` when diarization is present, otherwise `diarization_unavailable`. | Diarization is available now. |
| `test_capability_report_is_local_and_honest` | Asserts a named model when a capability is available, or a reason when it is not. | Same honesty rule, new capabilities. |
| Three image security tests | Pass `vision_enabled=False`. | They test OCR limits and should not pay for a model run. |

No test was weakened. No assertion was removed to make the suite pass.

## 5. Phase 03 and earlier regression

The full 120-test suite includes the Phase 02 and Phase 03 suites: ingestion parsers,
storage, jobs, events, metrics, assistant, security foundation and the web API contract.
All pass. Phase 03 functionality is intact.

## 6. Modality coverage after this round

| Modality | Test evidence |
|---|---|
| DOCX, PDF, PPTX, HTML, MD, RTF, EPUB | Structure, sections, tables, entities, numbers, chart data |
| Scanned PDF | Page OCR with page locators |
| XLSX, CSV, TSV, JSON, XML, YAML | Sheets, types, missing values, duplicates, outliers, formulas |
| Images | Metadata, OCR boxes, description, scene, objects, chart and diagram interpretation |
| Audio | Metadata, silence, transcript, speaker turns, speaker-grouped segments, extractive summary |
| Video | Metadata, frames, scene changes, frame OCR, frame description, audio transcript, speakers |
| Cross-modal | Shared entities and numeric difference candidates |

## 7. Not tested, and why

| Gap | Reason |
|---|---|
| Speaker identity | Phase 04 produces cluster labels only. A name needs an enrolment set. |
| Overlapped speech | No separation model is installed. |
| Very large media | Limits are enforced in code and covered by a limit test; no multi-hour file was run in this session. |
| Automated browser suite | The page was checked by hand in the local browser, not by a scripted Playwright suite. |
