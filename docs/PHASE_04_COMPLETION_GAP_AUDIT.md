# DYNAMISM — Phase 04 Completion Gap Audit

| Field | Value |
|---|---|
| Document | PHASE_04_COMPLETION_GAP_AUDIT.md |
| Version | 2.0.0 |
| Date | 2026-12-14 |
| Phase | 04 — Universal Multimodal Understanding Engine |

**Result: no mandatory Phase 04 gap remains open.**

This audit lists every requirement that was unmet at the start of this round, the root
cause, the fix that was made, and the evidence that the fix works.

---

## 1. Gaps that were open

| # | Requirement | Root cause | Status now |
|---|---|---|---|
| G1 | Diagram and scene interpretation (requirement B, C) | No local vision-language model. The capability was reported unavailable. | **Closed.** Moondream 2 runs locally through PyTorch and Transformers. |
| G2 | Chart values from raster images (requirement C) | Same model gap. | **Closed as estimates.** Values and labels are read by the model, checked for numeric consistency, and stored as `estimated` + `candidate`. |
| G3 | Speaker diarization and speaker turns (requirement E) | No local diarization runtime. Gated models were the only ones considered. | **Closed.** sherpa-onnx with pyannote segmentation 3.0 (MIT) and 3D-Speaker CAM++ (Apache-2.0). |
| G4 | Transcript summarisation, topic and action-item extraction (requirement E) | Not implemented. | **Closed.** Extractive summary, keyword topics and action-phrase candidates, class `heuristic`. |
| G5 | Figure and caption extraction (requirement A) | Not implemented. | **Closed.** PDF page images, DOCX inline shapes, PPTX pictures, caption labels, candidate pairing. |
| G6 | Relationship and trend analysis in tables (requirement D) | Not implemented. | **Closed.** Pearson correlation candidates and least-squares trend candidates. |
| G7 | Frontend must show speaker and model information | Panel showed capability chips only. | **Closed and viewed.** Speaker chip, model names, speaker in locator text; checked on a real source page in the running app. |

## 2. Fix and evidence for each gap

| # | Fix | Evidence |
|---|---|---|
| G1 | `services/understanding/vision.py` plus `semantics_observations` in `image.py` and frame description in `media.py`. | `test_image_description_uses_local_vision_model` passed. Live probe: a generated chart was described as a bar graph titled "Quarterly Revenue". |
| G2 | Two short follow-up questions plus `vision.chart_checks`. | `test_raster_chart_is_interpreted_as_an_estimate` passed. Live probe read `Q1, Q2, Q3` and `30, 50, 20`. |
| G3 | `services/understanding/diarization.py`, alignment in `asr.py`. | `test_two_speaker_audio_is_diarized` passed with `speaker_count >= 2`. Probe split a two-voice clip at the silence boundary. |
| G4 | `asr.insights` and the `transcript_insights` observation. | Asserted inside `test_two_speaker_audio_is_diarized`; class `heuristic`, status `candidate`. |
| G5 | `services/understanding/figures.py`, wired into `document.analyze`. | `test_docx_figures_and_captions_are_found` passed: one figure, one caption, pairing recorded. |
| G6 | `_relationship_observations` in `spreadsheet.py`. | `test_spreadsheet_relationships_and_trends_are_candidates` passed: r > 0.99, slope 1.0, both candidates. |
| G7 | Panel and type updates. | `npm run typecheck` and `npm run build` pass; 10 web tests pass. |

## 3. Requirements checked and already met

| Requirement | Evidence |
|---|---|
| Digital and scanned PDF, DOCX, PPTX, HTML, MD, RTF, EPUB | Existing parser suite plus page OCR tests |
| OCR with boxes and scores, coordinates preserved after downscale | Box mapping test |
| Tables, headings, sections, reading order, page provenance | Structure and section tests |
| Document classification and section summaries | Unit and integration tests |
| Image metadata, screenshot hint, object list | Image tests |
| PPTX chart data as numbers | `test_pptx_chart_data_is_read_as_numbers` |
| Spreadsheet sheets, types, formulas, missing values, duplicates, outliers | Profile tests; formulas counted, never evaluated |
| Audio metadata, silence, timestamps, language, confidence | Speech tests |
| Video metadata, frames, scene candidates, frame OCR, transcript | Video tests |
| Cross-modal links and numeric difference candidates | Cross-modal test |
| Normalized observation contract and provenance | Contract test; job ID on every row |
| Uncertainty classes and validation status | Evidence-class audit in the test report |
| Queue, retry, cancel, idempotent re-run | Cancellation and re-run tests |
| Local-only inference, honest unavailability | Capability report test |
| Security: malformed input, untrusted text, limits, no path leaks | Security test module |
| Performance measurement | Benchmark report, 8 sources, 0 failed jobs |

## 4. Deliberate non-goals

| Item | Why it is not a gap |
|---|---|
| Speaker identity (names) | Phase 04 produces cluster labels. Identity attribution needs enrolment data and belongs to a later phase. |
| Overlapped-speech separation | Needs a dedicated separation model. Out of Phase 04 scope. |
| Verified facts | Phase 05 builds the Canonical Evidence State. Phase 04 output stays candidate or unverified. |
| Cloud inference | Forbidden by the brief and by ADR-004. |

## 5. Conclusion

Every gap in section 1 is now closed and has an executed test or a measured run behind it.
The understanding panel was also opened in a live browser on a real chart upload: it
listed 14 observations and showed the capability chips with the model names.
