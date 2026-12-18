# Phase 04 Entry Audit

## Existing capabilities

- Phase 01–03 are implemented: local API, jobs, events, storage, policy, ingestion and UI.
- Phase 03 supports 32 formats: 15 fully parsed, 14 metadata-only, 3 unsupported.
- Phase 03 tests passed: 96 Python tests, typecheck and production build.
- Phase 03 docs are now written under `docs/`.

## Verified Phase 03 functionality

- Mixed file, URL and text ingestion.
- Per-source jobs and `PLANNED`, `PARTIAL`, `FAILED` and `CANCELLED` task outcomes.
- SSRF-safe URL retrieval and provenance.
- ZIP expansion with security limits.
- Source retry, cancel, delete and provenance.
- Dashboard composer, sources panel and source detail page.

## Existing architectural constraints

- Local-first only. No external AI inference APIs.
- Phase 06 owns the complete Model Router.
- No large model weights are downloaded automatically.
- The local machine has an NVIDIA RTX 5060 (8 GB VRAM), 24 GB RAM and 16 CPU cores.
- No Tesseract, FFmpeg or Whisper runtime was installed at the start of Phase 04.
- No local vision-language model or ASR model was installed.

## Missing dependencies found

- Real speech-to-text: no runtime and no model.
- Speaker diarization: no runtime and no model.
- Vision-language interpretation: no runtime and no model.
- PDF page rendering for scanned PDF OCR: no PDF renderer is installed.
- Legacy Office conversion: still unsupported from Phase 03.

## Technical debt affecting Phase 04

- Phase 03 docs were written after implementation, so Phase 04 had to audit the code, not only the documents.
- Source `detected_format` was null for manual text and had to be treated as `txt`.
- Cross-modal observations need a source ID, so they are attributed to one source and rebuilt after each source job.
- The worker runs one job at a time in the local test environment.

## Integration risks

- Local OCR adds ONNX Runtime and OpenCV dependencies. They are CPU-only by default.
- Video decoding depends on OpenCV codecs. Container support varies.
- Large video and spreadsheet workloads can consume RAM if limits are raised carelessly.
- Future Phase 05 must not treat Phase 04 observations as verified facts.

## Blockers

- Full ASR, diarization and vision-language interpretation cannot be completed honestly
  without installing or configuring local runtimes and models.
- No automatic model download is performed.
- Scanned PDF OCR requires a PDF renderer, which is not installed.

## Decision for Phase 04

Implement the modular engine and deterministic analysis now. Add real local OCR through
RapidOCR. Add real video frame sampling and on-screen OCR through OpenCV and RapidOCR.
Report ASR, diarization, visual semantics and scanned-PDF OCR as unavailable or deferred.
Do not fake any of these capabilities.
