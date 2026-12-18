# DYNAMISM — Phase 11 Known Limitations

| Field | Value |
|---|---|
| Date | 2026-12-16 |
| Status | **PHASE 11 — COMPLETE** |

1. **Deferred Phase 09 renderers.** Audio (WAV/MP3), video (MP4), subtitles (SRT/VTT),
   archives, STIX, SQL, notebook, script/RTF renderers remain unavailable. Their definitions
   stay blocked/draft and are never offered as functional export formats.
2. **Draft catalogue definitions.** XML (`dat.xml_export`) and JPEG (`vid.thumbnail`) exist
   as draft definitions and are not selectable in the active workflow. Active operational
   export formats are md, pdf, docx, html, txt, csv, xlsx, json, yaml, pptx, svg; PNG image
   inspection is incomplete (OCR unavailable) and therefore blocks approval/export.
3. **Version restoration.** Earlier versions remain readable/comparable, but no restore
   endpoint/action exists; creating content restored means editing a new version.
4. **Comments.** Section-level only; no character ranges or claim anchors.
5. **Single approver.** One approval bound to `(version_id, content_hash)`; multi-reviewer
   quorum modes are Phase 12.
6. **Chat assistant.** Explains the real review/export workflow and navigates to `/review`
   via approved facts/registries, and cannot approve/reject/export. It does not perform
   per-warning retrieval inside chat; the review workspace is the authoritative detailed
   surface.
7. **Local model dependency.** Full live-generation/regeneration E2E requires the local
   model gateway to be running. Integration/E2E tests use the existing labelled stub router
   path. `tests/e2e/test_agents_local_inference.py` timed out on gateway `/health` in this
   environment and was excluded from the regression run; it is not a Phase 11 test.
8. **Browser download automation.** The authenticated fetch/Blob download helper is unit
   tested and export endpoints/integrity are integration tested; a real browser click-save
   was not automated because no Playwright dependency was added. Headless Edge screenshots
   verified the dashboard, queue and workspace rendering.
9. **Visual theme.** Headless screenshots verified the dark rendering and preserved design
   system; light theme was not separately screenshotted.
10. **Phase 10 upstream scope.** No standalone security-audit UI/account management and
    pattern-detector/media-inspection gaps remain upstream Phase 10 limitations. Phase 11
    did not bypass them; incomplete/failed/stale decisions fail closed.
11. **Accessibility/performance benchmarking.** Labels, aria roles, keyboard-focusable
    controls and disabled/busy states are implemented and component-tested; no formal
    screen-reader or performance benchmark was run. Build sizes are reported without
    speedup claims.
12. **Default local clearance.** The local default principal is `RESTRICTED`; clearance
    restrictions on higher-classification evidence remain enforced and are surfaced as
    withheld/403 rather than silently downgraded.
