# DYNAMISM — Conversion Coverage Matrix

| Field | Value |
|---|---|
| Date | 2026-12-16 |
| Catalogue | 170 definitions, 12 families |
| Selectable after this work | **160 PRODUCTION_READY**, **10 BLOCKED** (audio/video requiring TTS or FFmpeg) |
| Operational renderers | **19** covering md, txt, html, json, yaml, csv, xlsx, xml, pdf, docx, pptx, svg, png, jpg/jpeg, srt, vtt, zip, stix, sql, ipynb, py, sh |

## 1. Operation A — file-format conversion (new)

Engine: `apps/api/dynamism/services/conversion/engine.py`
Flow: `INPUT → VALIDATION → EXTRACTION → INTERMEDIATE CONTENT → RENDER → REOPEN VALIDATION → STORE → DOWNLOAD`.

| Source format | Supported targets | Extractor | Notes |
|---|---|---|---|
| pdf | md, txt, html, docx, xlsx, csv, json, yaml, xml, pptx | pypdf | Text layer only; scanned pages need OCR first |
| docx | md, txt, html, pdf, xlsx, csv, json, yaml, xml, pptx | python-docx | Headings, paragraphs, tables |
| txt | md, html, pdf, docx, xlsx, csv, json, yaml, xml, pptx | stdlib | Paragraph blocks |
| md | txt, html, pdf, docx, xlsx, csv, json, yaml, xml, pptx | stdlib | Headings preserved |
| html | md, txt, pdf, docx, xlsx, csv, json, yaml, xml, pptx | bs4 + lxml | Scripts/ads removed by extractor |
| rtf | all 11 targets | striprtf | Formatting dropped |
| epub | all 11 targets | zipfile + bs4 | DRM rejected |
| xlsx | md, txt, html, pdf, docx, csv, json, yaml, xml, pptx | openpyxl | Sheets become table sections; CSV separates sheets with blank lines |
| csv / tsv | md, txt, html, pdf, docx, xlsx, json, yaml, xml, pptx | stdlib | Header row + typed cells |
| json / yaml / xml | md, txt, html, pdf, docx, xlsx, csv, json, yaml, xml, pptx | safe stdlib/defusedxml/PyYAML | Element/key paths preserved as text |
| pptx | md, txt, html, pdf, docx, xlsx, csv, json, yaml, xml, pptx | python-pptx | Slides become sections |

Total listed pairs: **~140** (each source × 11 targets minus the identical source=target).
Unsupported inputs are rejected with HTTP 415/422 and the supported list. No model is
called. Every conversion stores a `conversion_record` row and validates the output by
reopening it with the target renderer's validator.

## 2. Operation B — content transformation (existing, improved)

- Deliverable pipeline: source → CES evidence → agent through Model Router → structured
  DeliverableContent validation → renderer → artifact validation → review/approval → export.
- Improvement: a transformation now auto-builds CES when the task has understanding
  observations but no CES rows. If no observations exist, warnings stay honest.
- All selectable (160) definitions are checked by `test_every_active_definition_renders_and_validates_all_declared_formats`.

## 3. Operation C — multimodal

- OCR, ASR, diarization, VLM understanding exist in Phase 04 and feed CES.
- Multimodal deliverable generation uses those observations as evidence.
- Media rendering to wav/mp3/mp4 is not available (no TTS, no FFmpeg).

## 4. Operation D — exporters and validation

| Renderer | Formats | Validation | Status |
|---|---|---|---|
| markdown, txt, html, json, yaml, csv, xml | text formats | reopen/parse + title/section/citation checks | Operational |
| xlsx | xlsx | openpyxl reopen, sheet/cell check | Operational |
| docx | docx | python-docx reopen | Operational |
| pptx | pptx | python-pptx reopen; slide count + text | Operational |
| pdf | pdf | pypdf reopen; title, section titles, evidence ids | Operational |
| svg, png, jpg/jpeg | visual | image/SVG reopen + content anchors | Operational |
| **srt / vtt** (new) | srt, vtt | cue/timestamp parse + section titles | Operational |
| **zip** (new) | zip | zipfile reopen + manifest/content check | Operational |
| **stix** (new) | stix | JSON parse; STIX 2.1 bundle, typed ids, report name | Operational |
| **sql** (new) | sql | statement split; CREATE/INSERT shape + titles | Operational |
| **ipynb** (new) | ipynb | JSON parse; nbformat 4 cells + titles | Operational |
| **py / sh** (new) | py, sh | Python `ast.parse` (py); shell header/content (sh); no execution | Operational |
| wav_mp3 | wav, mp3 | — | Blocked (no TTS) |
| mp4 | mp4 | — | Blocked (no FFmpeg) |

## 5. Remaining blocked definitions (10)

`aud.audiobook_chapter`, `aud.interview_prep`, `aud.short_clip`, `aud.tts_narration`,
`aud.short_clip`, `vid.animated_diagram`, `vid.audio_description`, `vid.explainer_video`,
`vid.social_vertical_clip`, `vid.talking_head_cut`, `vid.title_sequence` (unique ids:
the audio/video definitions whose formats include mp3/wav/mp4). They stay explicitly
BLOCKED with a reason and are refused by the API rather than faked.

## 6. Known conversion limitations

See `LIMITATIONS` in `conversion/engine.py`: styling/images/macros are not preserved;
PDF input needs a text layer; multi-sheet XLSX→CSV flattens sheets into one CSV with
blank-line separators; legacy `.doc/.xls/.ppt`, images, audio, video and archives are not
conversion inputs in this engine.
