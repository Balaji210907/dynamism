# DYNAMISM — Security Implementation (Phase 02)

| Field | Value |
|---|---|
| Document | SECURITY_IMPLEMENTATION.md |
| Phase | 02 |
| Status | Foundational controls implemented and tested. Full model is Phase 10. |

---

## 1. Threat model for this phase

| Threat | Control | Test |
|---|---|---|
| Path traversal through a file name | Name reduced to a label; `..`, separators and NUL removed; every path resolved and checked against the root | `test_path_traversal_upload_name_is_defanged`, `test_blob_path_rejects_traversal` |
| Content/extension mismatch (malicious file) | Magic-byte check for PDF, PNG, JPEG, OOXML, WAV/WebP, MP3, WebM; text formats must not contain NUL | `test_upload_rejects_wrong_content`, `test_store_rejects_content_extension_mismatch` |
| Oversized upload or disk exhaustion | Per-file limit, workspace cap, free-space check; streaming stops at the limit | `test_size_limit_enforced`, performance smoke |
| Cross-project access | `PolicyEnforcer` takes a project scope; denial returns `PROJECT_SCOPE_DENIED` | `test_cross_project_access_denied` |
| CSRF from another origin | Mutating requests with a foreign `Origin` are rejected | `test_origin_check_blocks_foreign_mutation` |
| Unauthorised local client | Optional `DYNAMISM_LOCAL_TOKEN`, compared with `hmac.compare_digest` | `test_local_token_gate` |
| Secret leakage in logs | Allow-listed log fields; regex redaction of Bearer tokens, key patterns and JWTs; content never logged | `test_log_redaction`, `test_content_canary_never_reaches_logs` |
| Audit tampering | SHA-256 hash chain with `prev_hash` | `test_audit_hash_chain_detects_tampering` |
| Accidental network exposure | Non-loopback bind refused unless explicitly allowed | `test_config_refuses_public_bind` |
| Runtime bypass (direct model calls) | Import scan fails the suite if a runtime library is imported outside the gateway | `test_no_runtime_client_outside_gateway` |
| Assistant escalation | No assistant route can approve or export; the module does not import export code | `test_assistant_cannot_export`, `test_assistant_does_not_import_export_module` |
| Error-message leakage | RFC 9457 bodies carry a code and a safe detail; no paths, prompts or tracebacks | `test_error_bodies_do_not_leak_paths` |

## 2. Authentication and authorisation

**Implemented**

- A single local principal (`prf_local`) with a fixed action set.
- One `PolicyEnforcer` per request; every route calls `enforce()`.
- Project scope is an explicit parameter of the decision, so a future scoped principal
  works without changing routes.
- An optional shared-secret token for the API.

**Not implemented (and not claimed)**

- User accounts, passwords, sessions, CSRF tokens. Phase 02 assumes one trusted OS user.
- RBAC/ABAC policy storage. The decision interface is shaped for it (Phase 10/12).
- Multi-user isolation at the database level.

## 3. File storage controls

| Control | Behaviour |
|---|---|
| Safe name | Unicode NFKC, separators stripped, control characters removed, Windows reserved names prefixed, 180-character cap |
| Type check | Extension allow-list plus magic bytes |
| Integrity | SHA-256 computed while streaming; content-addressed path |
| Atomicity | Stream to `tmp`, `fsync`, `os.replace`; an existing blob is reused (dedupe) |
| Traversal | `resolve()` then `relative_to(root)`; failure returns 400 `PATH_TRAVERSAL_BLOCKED` |
| Quotas | 200 MB per file, 50 GB workspace, free-space floor |
| Cleanup | Staging files older than one hour are swept at startup |

Blob reads verify existence, not the full hash, in Phase 02. Full verification on export
and restore is Phase 03/11 work.

## 4. Logging

- JSON lines with `ts`, `level`, `logger`, `message`.
- Only allow-listed context fields are emitted.
- Credential-shaped strings are replaced with `[REDACTED]`.
- Request bodies, prompts, file names and document text are never logged.
- A canary test plants a unique string in a prompt and asserts it never appears in logs.
- Rotation: 5 MB × 3 files, local only.

## 5. Audit

Every mutation calls `audit.record(...)` in the same transaction. Each row hashes its
canonical payload with the previous row's hash. `verify_chain()` returns the first bad
sequence number. Deleting or editing a row breaks the chain at that point.

Actions recorded in Phase 02: `project.created`, `project.updated`, `project.deleted`,
`task.created`, `task.started`, `task.cancelled`, `file.stored`.

## 6. Error handling

- Problem details include `type`, `title`, `status`, `code`, `detail`, `instance` and
  `request_id`.
- Codes come from a closed enumeration.
- `detail` never contains source text, file paths, prompts or secrets.
- Unexpected exceptions are logged with a type name and a redacted message, not a body.

## 7. Network

- API and gateway default to `127.0.0.1`.
- CORS allows only the configured web origin.
- Security headers: `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`,
  `X-Frame-Options: DENY` (web), `Cache-Control: no-store`.
- The only future outbound request is a user-requested URL fetch (Phase 03, SSRF controls).

## 8. Secrets

- Read from the environment or `.env`; `.env` is gitignored.
- Never written to the database, never logged, never returned by an API.
- `DYNAMISM_LOCAL_TOKEN` and `DYNAMISM_GATEWAY_TOKEN` are compared in constant time.

## 9. Dependencies and supply chain

- Pinned `requirements.txt` / `requirements-dev.txt` and `package-lock.json`.
- Static checks: Ruff. Type checks: mypy configuration present (not yet enforced in the
  test script), TypeScript strict.
- **Not implemented:** ModelScan, OSV/`pip-audit`, `npm audit` in CI, SBOM. These are
  Phase 02 additions listed in PHASE_ROADMAP §18 but need a CI runner, which does not
  exist yet. They are recorded as open work in the implementation report.

## 10. What a reviewer should verify

1. Add a file named `..\..\x.txt`; it is stored as `x.txt`.
2. Send `Origin: https://evil.example` with a POST; it returns 403.
3. Set `DYNAMISM_LOCAL_TOKEN`; requests without the header return 401.
4. Plant a canary in a prompt; grep the log file; the canary is absent.
5. Tamper with an audit row; verification reports the sequence number.

All five are automated in `tests/security/`.

---

## 11. Phase 04 — untrusted media text and local models

Phase 04 adds OCR and speech output. That text is untrusted input, exactly like source text.

| Control | Implementation | Test |
|---|---|---|
| Untrusted marker on every OCR and transcript result | `services/security/untrusted.py`, applied in `image.py`, `pdf_pages.py`, `media.py`, `document.py` | `test_prompt_injection_text_in_an_image_stays_inert_data` |
| Instruction-signal detection that survives OCR spacing loss | Compact-phrase matching beside the regex list | Same test |
| No execution of source text | Adapters only read bytes and write observations | Design; no eval or shell path exists |
| Malformed media fails locally | Guarded decode with a warning and an unavailable observation | `test_malformed_image_bytes_fail_safely`, `test_speech_reports_unavailable_without_model` |
| Bounded OCR and page work | `max_ocr_blocks`, `max_ocr_pdf_pages`, `ocr_max_pixels` | `test_ocr_block_limit_is_enforced` |
| Coordinate integrity after resize | Boxes divided by the applied scale | `test_boxes_are_mapped_back_to_original_pixels_after_downscale` |
| No storage path in output | Serialisers return stored references only | `test_observation_response_does_not_leak_storage_paths` |
| Local-only models | ONNX Runtime and CTranslate2 with local files; no network client in any adapter | `test_capability_report_is_local_and_honest` |
| Model weights are opt-in | `scripts/fetch_asr_model.py`; the app never downloads weights | Code review; probe reports a missing model |
| No secrets or content in logs | Adapters log nothing; events carry identifiers and counts | Event payload review |
| Owned vision prompts | The adapter owns every question; image text is never inserted into a prompt | `services/understanding/vision.py`; no format call builds a prompt from content |
| Vision answers are untrusted model output | `untrusted_content: true`, instruction signals, `confidence: null`, status `unvalidated` or `candidate` | `test_vision_answers_are_untrusted_model_output` |
| Nothing is promoted to a verified fact | No writer sets `validation_status = verified` | Same test asserts it across every row |
| Bounded model work | Pixel cap before encode, token cap per answer, wall-clock budget per image, frame and turn caps | `config.py` vision and diarization limits |
| Model load cannot kill the API | Models load inside the worker process, so a crash fails one job | ADR-042; job retry rules unchanged |
| Model runtime import is restricted | Only the gateway and `services/understanding/` may import a model runtime; a cloud client is an error anywhere | `test_no_runtime_client_outside_gateway` |
| Diarization models are permissively licensed | pyannote segmentation 3.0 (MIT), 3D-Speaker CAM++ (Apache-2.0), sherpa-onnx (Apache-2.0), Moondream 2 (Apache-2.0) | Model table in the implementation report |
| Worker memory is visible | Benchmark records 4.8 GB RSS with vision loaded; the model can be disabled by setting | `docs/PHASE_04_PERFORMANCE_BENCHMARKS.md` |

Residual risk: instruction signals are pattern-based and can miss paraphrase. A vision
model may also repeat text from an image in its own words. The defence that matters is
that no Phase 04 code treats source text or model text as an instruction, and no model
output is ever marked verified.

## 12. Phase 08 — orchestration controls

| Control | Implementation | Test |
|---|---|---|
| Policy actions for workflows | `workflow:read`, `workflow:write`, `workflow:approve`, `workflow:cancel`, plus project scope on every route | `tests/security/test_workflows_security.py` |
| Cross-project isolation | Enforcer checks project scope on workflow, plan, task, result, checkpoint, event and action routes | `test_cross_project_workflow_access_is_denied` |
| Read-only principal cannot mutate | Approve, execute, cancel refused for a read-only principal | Security tests |
| Model plan is untrusted input | Deterministic validation against the registry before any task row exists; unknown agent keeps a placeholder so validation reports `AGENT_NOT_FOUND`; limits and cycles checked | `test_model_plan_cannot_inject_unregistered_agent` |
| Missing capability fails closed | Unsupported request ends `BLOCKED` with `MISSING_CAPABILITY`; no task runs | Security tests |
| Forged identifiers refused | Unknown or malformed task/workflow IDs return typed 404/422 errors; no cross-workflow task access | Security tests |
| Events and checkpoints hold no content | Payload and checkpoint assertions for prompts, evidence, model output and source text | `test_events_and_checkpoints_hold_no_content` |
| Approval cannot be self-granted | Agents have no workflow tools or routes; approval requires `workflow:approve` and is audited; model tasks above threshold require approval before execution | Workflow and security tests |
| No governance write by agents | Workflow tasks call Phase 07 agents only; agents never write CES or approve anything | Phase 07 tests plus workflow security tests |
