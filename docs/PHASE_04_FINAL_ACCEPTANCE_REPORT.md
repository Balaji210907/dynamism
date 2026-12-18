# DYNAMISM — Phase 04 Final Acceptance Report

| Field | Value |
|---|---|
| Document | PHASE_04_FINAL_ACCEPTANCE_REPORT.md |
| Version | 2.0.0 |
| Date | 2026-12-14 |
| Phase | 04 — Universal Multimodal Understanding Engine |

**PHASE 04 STATUS: FULLY COMPLETED**

Every mandatory Phase 04 capability is implemented, integrated and exercised on this
machine with real local models and real files. All twenty acceptance gates pass.

---

## 1. Acceptance matrix

| # | Mandatory gate | Result | Evidence |
|---|---|---|---|
| 1 | Documents produce located observations (structure, sections, tables, entities, numbers) | PASS | Integration test; benchmark: 55 observations for a 12-section DOCX |
| 2 | Scanned PDF text is recovered with page locations | PASS | `test_scanned_pdf_pages_are_ocr_read` |
| 3 | Figures and captions are extracted | PASS | `test_docx_figures_and_captions_are_found`; PDF and PPTX figure paths implemented |
| 4 | Spreadsheets are profiled: sheets, types, missing values, duplicates, formulas | PASS | Integration and unit tests; formulas counted, never evaluated |
| 5 | Table relationships and trends are reported as candidates | PASS | `test_spreadsheet_relationships_and_trends_are_candidates` |
| 6 | Images produce OCR text with boxes and scores | PASS | Integration test; box mapping test |
| 7 | Images produce scene, object and description semantics | PASS | `test_image_description_uses_local_vision_model` |
| 8 | Diagrams are interpreted | PASS | Diagram labels and box relationship from the vision model; observation type `diagram_interpretation` |
| 9 | Chart data is understood | PASS | PPTX chart values exact (`test_pptx_chart_data_is_read_as_numbers`); raster chart values estimated (`test_raster_chart_is_interpreted_as_an_estimate`) |
| 10 | Audio produces timestamped speech | PASS | `test_speech_transcription_with_timestamps` |
| 11 | Speaker diarization and speaker turns | PASS | `test_two_speaker_audio_is_diarized`: two speakers found, turns and grouped segments stored |
| 12 | Transcript summary, topics and action candidates | PASS | `transcript_insights` row asserted in the diarization test |
| 13 | Video produces frames, scene candidates, frame text, frame description and audio transcript | PASS | `test_understanding_video_samples_frames_and_text`, `test_video_audio_transcription_with_timestamps` |
| 14 | Cross-modal links and numeric difference candidates | PASS | `test_cross_modal_candidates_and_idempotent_rerun` |
| 15 | Observation schema is normalized and versioned | PASS | Contract test, serialiser, migration test |
| 16 | Provenance: source, job, stable ID, locator, adapter, model, schema | PASS | Integration payload assertions; cross-modal job ID |
| 17 | Confidence and uncertainty represented; extraction distinct from interpretation | PASS | Evidence class and validation status asserted for OCR, model and estimate rows |
| 18 | Job orchestration: queue, retry, cancel, idempotent re-run | PASS | `test_cancelled_understanding_job_stays_cancelled`, re-run test |
| 19 | Local-only inference; a missing model is reported, not simulated | PASS | `test_capability_report_is_local_and_honest`, `test_speech_reports_unavailable_without_model` |
| 20 | Security, performance and Phase 03 regression | PASS | Security module, benchmark run, full 120-test suite |

## 2. Completed modalities

| Modality | State |
|---|---|
| Documents (PDF, DOCX, PPTX, TXT, MD, RTF, HTML, EPUB) | Working, with figures, captions, sections, tables, entities, numbers |
| Scanned PDF pages | Working |
| Spreadsheets and structured data (XLSX, CSV, TSV, JSON, XML, YAML) | Working, with anomalies, relationships and trends |
| Images (PNG, JPEG, WebP, TIFF, BMP) | OCR, description, scene, objects, chart and diagram interpretation |
| Audio (WAV, MP3, M4A, FLAC, AAC, OGG) | Metadata, silence, transcript, speakers, summary |
| Video (MP4, MOV, MKV, WebM, AVI) | Metadata, frames, scene candidates, frame OCR, frame description, audio transcript, speakers |
| Cross-modal | Literal links and numeric difference candidates |

## 3. Verification summary

| Check | Result |
|---|---|
| Python tests | 120 passed, 0 failed, 0 skipped, 110 s |
| Web tests | 10 passed |
| Ruff | All checks passed |
| Typecheck | Pass |
| Web production build | Pass |
| Benchmark | 8 sources, 24 jobs, 0 failed, 0 retries |
| Peak process RSS | 4,756 MB with the vision model loaded |
| Peak GPU memory (PyTorch) | 4,230 MB allocated, 4,504 MB reserved on an 8 GB card |

## 4. Models in use

| Capability | Model | Licence | Device |
|---|---|---|---|
| Speech | Whisper `tiny.en` via faster-whisper | MIT | CPU int8 |
| Diarization | pyannote segmentation 3.0 + 3D-Speaker CAM++ | MIT / Apache-2.0 | CPU |
| Vision-language | Moondream 2, revision 2025-06-21 | Apache-2.0 | CUDA |

No external inference API is called. No model weight is downloaded by the application.

## 5. Security verification summary

| Control | Result |
|---|---|
| Untrusted source text stays data | Verified for OCR, transcript, document text and vision answers |
| Instruction signals recorded, including OCR space loss | Verified |
| Vision answers cannot become verified facts | Verified: no row has `validation_status = verified` |
| Malformed image bytes handled safely | Verified |
| OCR block and page caps enforced | Verified |
| Box coordinates mapped back after downscale | Verified |
| No storage path in API responses | Verified |
| Missing model reported, no invented text | Verified |
| Cancellation leaves no partial rows | Verified |
| Retry and re-run do not duplicate rows | Verified |
| No cloud inference client anywhere | Verified by test |
| Model runtime import limited to the gateway and understanding adapters | Verified by test, recorded in ADR-042 |

## 6. Roadmap exit criterion

> "An image, an audio clip and a video produce located, evidence-ready blocks; absence of a
> capable model is handled explicitly."

PASS. An image yields OCR blocks with boxes, a description, a scene, an object list and,
where relevant, a chart or diagram reading. An audio clip yields a transcript with
millisecond segments, a language, speaker turns and a summary. A video yields frames,
scene candidates, frame text, frame descriptions and a speaker-labelled transcript. A
missing model is reported as unavailable with the script that adds it.

## 7. Known limitations

| Limitation | Statement |
|---|---|
| Speaker labels | Cluster labels, not identities. `speaker_1` is not a person. |
| Overlapped speech | Not separated; two simultaneous voices count as one speaker. |
| Chart values from pixels | Estimates. Marked `estimated` and `candidate`, never verified. |
| Small diagrams or text | A 2B model at 378 px input can miss fine detail. |
| Vision on CPU | About 140 s per image without CUDA; the adapter prefers CUDA when available. |
| Whisper `tiny.en` | Higher word error rate than larger Whisper models. Model choice is opt-in. |
| Browser walkthrough | The source page was opened in a live browser with a real chart upload. The panel showed 14 observations, the capability chips and the extracted, heuristic, estimated and model groups. Deeper panel interactions were checked by component tests only. |
| Worker memory | About 4.8 GB with vision loaded. Models are optional and cached per process. |

## 8. Phase 05 prerequisites

| Prerequisite | State |
|---|---|
| Every observation has a source, job, location and evidence class | Ready |
| Direct extraction is separable from heuristic, estimate and model output | Ready |
| Unavailable capabilities are explicit, not fabricated | Ready |
| Observations are candidates, never verified facts | Ready |
| Media blocks carry timestamps, frames and speakers | Ready |
| Stable observation IDs survive re-runs per source | Ready |
| Phase 05 must not treat `heuristic`, `estimated` or `model` rows as verified facts | Documented here and in the code |

Phase 05 can start. Phase 05 work was not started here.
