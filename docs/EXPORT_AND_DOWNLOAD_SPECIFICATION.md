# DYNAMISM — Export and Download Specification (Implemented)

| Field | Value |
|---|---|
| Document | EXPORT_AND_DOWNLOAD_SPECIFICATION.md |
| Phase | 11 |
| Status | Implemented for operational renderers; browser download only |
| Related | [HUMAN_REVIEW_AND_EXPORT_SPECIFICATION.md](HUMAN_REVIEW_AND_EXPORT_SPECIFICATION.md) |

## 1. Eligibility enforced at creation and at every download

`POST /api/v1/exports` requires `Action.RELEASE_APPROVE` and, for each version:

1. latest version of its deliverable;
2. status in `APPROVED`, `EXPORT_READY` or `DOWNLOADED`;
3. a current non-revoked `APPROVED` approval whose `content_hash_at_approval` equals the
   version's current content hash;
4. approver clearance at least the version classification;
5. a fresh evidence-classification drift check (if changed, the approval is revoked and
   committed, then the request is refused with 409 `APPROVAL_REVOKED`);
6. requested formats must exist as rendered artifacts of that exact content version;
7. each artifact must have a current security gate decision within the policy, audience
   and file hash, with outcome allowing release; `PENDING`, `INCOMPLETE`, `FAIL`,
   `BLOCKED` or stale decisions block export;
8. the caller must have access to the version/project/tenant and artifact classification.

`GET /exports/{id}/files/{artifact_id}` and `GET /exports/{id}/download` re-run the
approval/security checks before streaming. A failed check returns 409 with a code/reason
and does not stream bytes. Direct `/artifacts/{id}/download` remains a Phase 10 review
copy path with its own gate; it is not an approved export.

## 2. Formats

Only formats with real operational renderers are produced and shown:

| Family | Operational formats in this build |
|---|---|
| Documents | PDF, DOCX, HTML, Markdown, TXT |
| Presentations | PPTX |
| Data | XLSX, CSV, JSON, XML, YAML |
| Visual | PNG, JPG/JPEG, SVG |

RTF, PPTX-family extras beyond PPTX, audio (WAV, MP3), video (MP4), subtitles (SRT, VTT),
archive, STIX, SQL, notebook and script renderers remain deferred/blocked from Phase 09;
they are not offered, and their definitions stay blocked. `GET /reviews/{version_id}/export-formats`
returns only artifacts attached to that version.

## 3. Export job

Creating an export stores an `ExportJob` with requester, version ids, artifact ids,
formats, status, entries and downloads. Each entry records filename, format, MIME type,
bytes, sha256, deliverable/version identity, content hash, approval id/actor/role/time,
gate outcome, classification, audience, project id and download URL. Files are served from
stored blobs after hash validation; nothing is regenerated during download.

## 4. Downloads

| Endpoint | Result |
|---|---|
| `GET /api/v1/exports/{id}/files/{artifact_id}` | Single file stream with `Content-Disposition: attachment`, `X-Content-Type-Options: nosniff`, `Cache-Control: no-store`, `X-Content-SHA256` |
| `GET /api/v1/exports/{id}/download` | ZIP package containing approved files, `MANIFEST.json` and `README.txt` |

The ZIP uses a fixed timestamp for reproducible entries. The manifest lists identity,
hashes, sizes, approval and gate metadata. Each download records a `DownloadEvent` row and
emits `export.downloaded` (identifier metadata only).

**Browser only.** Files are delivered through normal browser downloads. DYNAMISM cannot
choose an arbitrary local folder or write silently to disk. ZIP encryption is not
implemented.

## 5. Listing and history

`GET /api/v1/exports` and `GET /api/v1/exports/{id}` return project-scoped, clearance-safe
export records with entries and download events. The review workspace shows export history
for the current version and counts recorded download events.

## 6. Tests

`tests/integration/test_review_export.py` covers: approved export of rendered formats,
single-file and ZIP download integrity, direct export before approval refused, blocked
security export refused, approval revocation on classification change, unauthorised roles
and scope refusal, and export audit/download events. No audio/video export test exists
because those renderers are not implemented.
