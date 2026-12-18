# DYNAMISM — API and Event Contracts

| Field | Value |
|---|---|
| Document | API_AND_EVENT_CONTRACTS.md |
| Version | 1.0.0 (Phase 01) |
| Status | Specified |
| Phase | 02 (skeleton), extended per phase |

---

## 1. Boundaries

| Boundary | Transport | Auth | Notes |
|---|---|---|---|
| Web → API | HTTPS on loopback (HTTP in dev), JSON | Session cookie + CSRF header | One origin, no CORS in production |
| API → Model Gateway | HTTP on loopback | Shared local token from the OS keychain | Not reachable off-machine |
| API → workers | SQLite job table | None (same OS user) | Jobs claimed atomically |
| API → blob store | Filesystem | OS permissions | Not an HTTP surface |
| Web → API events | Server-Sent Events (`text/event-stream`) | Session cookie | Progress and status |
| Export download | `GET` stream | Session cookie | `Content-Disposition: attachment` |

Versioning: URLs are unversioned while the product is pre-1.0; the OpenAPI document is the
contract. Breaking changes require a version bump in `openapi.yaml` and a note in
ARCHITECTURE_DECISION_RECORDS.md.

---

## 2. Conventions

| Topic | Rule |
|---|---|
| Media type | `application/json; charset=utf-8` |
| IDs | ULID strings with type prefix |
| Time | ISO-8601 UTC with `Z` |
| Pagination | `?limit=50&cursor=<opaque>` → `{ items, next_cursor }` |
| Filtering | Explicit query params only; no query language in v1 |
| Idempotency | Mutating `POST`s that create resources accept `Idempotency-Key` header (UUID or ULID); same key within 24 h returns the original response |
| Errors | RFC 9457 problem details + `code` |
| Concurrency | `If-Match` with `ETag` on versioned resources; mismatch → `412` |
| Rate limits | Not needed on loopback in v1; a per-route concurrency cap exists for expensive actions |
| Logging | `X-Request-Id` echoed; request bodies never logged |

### 2.1 Error format

```jsonc
{
  "type": "https://dynamism.local/errors/ssrf-blocked",
  "title": "URL blocked",
  "status": 403,
  "code": "SSRF_BLOCKED",
  "detail": "The address resolves to a private network range.",
  "instance": "/api/tasks/tsk_01HB/inputs",
  "request_id": "req_01HB...",
  "errors": [ { "field": "url", "reason": "private_address" } ]
}
```

`detail` never contains source text, file paths, model prompts or secrets.

### 2.2 Authentication

Phases 02–11:

- `POST /api/session` with the workspace passphrase sets an `HttpOnly; Secure; SameSite=Strict`
  cookie containing a signed session token.
- Every mutating request needs `X-CSRF-Token`, bound to the session.
- Session idle timeout 8 h, absolute 24 h, configurable.
- `DELETE /api/session` ends it.

Phase 12 adds local user accounts; the route shape stays.

---

## 3. Endpoint catalogue

### 3.1 Session and settings

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/session` | Create session |
| DELETE | `/api/session` | End session |
| GET | `/api/settings` | Effective settings (redacted) |
| PATCH | `/api/settings` | Update settings |
| GET | `/api/system/health` | Component health |
| GET | `/api/system/hardware` | Hardware profile |
| GET | `/api/system/capabilities` | Which features are available in this build |

### 3.2 Projects and tasks

| Method | Path | Purpose |
|---|---|---|
| GET/POST | `/api/projects` | List / create |
| GET/PATCH/DELETE | `/api/projects/{id}` | Read / update / soft delete |
| GET/POST | `/api/tasks` | List / create (with inputs) |
| GET | `/api/tasks/{id}` | Task with inputs and status |
| POST | `/api/tasks/{id}/start` | Enqueue the workflow |
| POST | `/api/tasks/{id}/cancel` | Cancel |
| POST | `/api/tasks/{id}/retry` | Retry failed steps |
| GET | `/api/tasks/{id}/plan` | Execution plan preview |
| POST | `/api/tasks/{id}/inputs` | Add an input |
| DELETE | `/api/tasks/{id}/inputs/{input_id}` | Remove an input |
| GET | `/api/tasks/{id}/events` | SSE stream |
| GET | `/api/tasks/{id}/evidence` | Filtered evidence |
| GET | `/api/tasks/{id}/contradictions` | Contradictions |

### 3.3 Uploads

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/uploads` | Multipart init: returns `upload_id`, limits |
| PUT | `/api/uploads/{upload_id}/parts/{n}` | Chunk upload |
| POST | `/api/uploads/{upload_id}/complete` | Finalise, hash, create source |
| DELETE | `/api/uploads/{upload_id}` | Abort |

Chunked upload exists because a 200 MB body in one request is fragile on laptops.

### 3.4 Skills, agents, models

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/skills` | Catalogue with activation hints |
| POST | `/api/skills/suggest` | Suggest for a partial task |
| GET | `/api/skills/{id}` | Detail and versions |
| POST | `/api/skills/{id}/enable` / `disable` | Lifecycle |
| GET | `/api/agents` | Registry |
| GET | `/api/models` | Registry with probe and fit |
| POST | `/api/models/detect` | Ask the gateway to discover models |
| POST | `/api/models/{id}/probe` | Capability probe |
| POST | `/api/models/{id}/benchmark` | Local benchmark |
| GET/PUT | `/api/routing` | Read / update routing rules |

### 3.5 Deliverables and review

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/deliverables` | Library list with filters |
| GET | `/api/deliverables/{id}` | Detail with versions |
| GET | `/api/deliverables/{id}/versions/{n}` | Content and artefacts |
| POST | `/api/deliverables/{id}/versions` | Create a version from an edit |
| POST | `/api/deliverables/{id}/regenerate` | Body: `{scope: "section"\|"full", section_id?, comment?}` |
| GET | `/api/reviews/{version_id}` | Review session |
| POST | `/api/reviews/{version_id}/comments` | Add a comment |
| POST | `/api/reviews/{version_id}/comments/{cid}/resolve` | Resolve |
| POST | `/api/reviews/{version_id}/approve` | Approve |
| POST | `/api/reviews/{version_id}/reject` | Reject |
| GET | `/api/deliverables/{id}/diff?from=1&to=2` | Diff |
| GET | `/api/deliverables/{id}/versions/{n}/citations` | Anchor map |

### 3.6 Export and downloads

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/exports` | Body: `{version_ids:[], formats:[]}` |
| GET | `/api/exports/{job_id}` | Status and gate results |
| GET | `/api/exports/{job_id}/files/{artifact_id}` | Stream a file |
| GET | `/api/exports` | Export history |
| GET | `/api/downloads` | Download history |

### 3.7 Audit

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/audit` | Filter by actor, action, resource, time |
| GET | `/api/audit/{id}` | One event |
| POST | `/api/audit/verify` | Verify the hash chain |

---

## 4. Representative request and response

### 4.1 Create task

```http
POST /api/tasks
Idempotency-Key: 8f14e45f-ea4b-4f2e-9a62-3f0f0c1c2d11
Content-Type: application/json
X-CSRF-Token: ...
```

```jsonc
{
  "project_id": "prj_01HA",
  "title": "Vendor advisory review",
  "inputs": [
    {"kind": "URL", "url": "https://example.org/advisory", "role": "SOURCE"},
    {"kind": "PROMPT", "text": "Summarise the risk for my manager", "role": "INSTRUCTION"}
  ],
  "audience": "MANAGEMENT",
  "options": {
    "tone": "NEUTRAL", "language": "en", "detail": "BRIEF",
    "objective": "RISK_EXPLAIN", "style": "PLAIN"
  },
  "deliverable_definitions": ["writ.executive_brief"],
  "skills": {"selected": ["executive.summarisation"], "auto_detect": true}
}
```

```jsonc
// 201 Created
{
  "id": "tsk_01HB2...",
  "status": "QUEUED",
  "inputs": [
    {"id": "tsi_01HB", "kind": "URL", "status": "PENDING", "order_index": 0},
    {"id": "tsi_01HC", "kind": "PROMPT", "status": "READY", "order_index": 1}
  ],
  "plan_summary": {"sources": 1, "instructions": 1, "skills": 1, "deliverables": 1},
  "created_at": "2026-12-13T10:22:31Z"
}
```

### 4.2 Approve

```http
POST /api/reviews/ver_01HD/approve
If-Match: "sha256:9f2c..."
```

```jsonc
{
  "decision": "APPROVED",
  "reason": "Reviewed sections 1-4; evidence checked.",
  "content_hash": "sha256:9f2c..."
}
```

```jsonc
// 200
{
  "approval_id": "apr_01HE",
  "version_id": "ver_01HD",
  "status": "EXPORT_READY",
  "gates": [
    {"gate": "approval_binding", "result": "PASS"},
    {"gate": "secrets", "result": "PASS"},
    {"gate": "hidden_content", "result": "PASS"},
    {"gate": "integrity", "result": "PASS"}
  ]
}
```

```jsonc
// 409 when a gate blocks
{
  "type": "https://dynamism.local/errors/blocked-by-security",
  "title": "Export blocked",
  "status": 409,
  "code": "BLOCKED_BY_SECURITY",
  "detail": "Gate secrets failed in section 2.",
  "errors": [{"gate": "secrets", "section": "\"findings\"", "count": 1}]
}
```

---

## 5. Internal service interfaces

Each module exposes a typed Python protocol. These are the seams along which future
services split.

```python
class IngestionService(Protocol):
    def add_url(self, task_id: str, url: str, role: Role) -> TaskInput: ...
    def add_text(self, task_id: str, text: str, role: Role) -> TaskInput: ...
    def add_file(self, task_id: str, upload: UploadRef, role: Role) -> TaskInput: ...

class ParsingService(Protocol):
    def parse(self, source_version_id: str) -> ExtractedDocument: ...

class EvidenceService(Protocol):
    def build(self, task_id: str) -> EvidenceSnapshot: ...
    def project(self, snapshot_id: str, audience: Audience,
                principal: Principal, policy: Policy) -> EvidenceProjection: ...

class ModelGateway(Protocol):
    def infer(self, request: InferenceRequest) -> InferenceResult: ...

class Orchestrator(Protocol):
    def start(self, task_id: str) -> WorkflowExecution: ...
    def cancel(self, execution_id: str) -> None: ...
    def resume(self, execution_id: str) -> WorkflowExecution: ...

class VerificationService(Protocol):
    def verify(self, version_id: str) -> VerificationReport: ...

class ReviewService(Protocol):
    def approve(self, version_id: str, principal: Principal,
                expected_hash: str, reason: str | None) -> ApprovalRecord: ...

class ExportService(Protocol):
    def create_job(self, version_ids: list[str], formats: list[str],
                   principal: Principal) -> ExportJob: ...
```

Rules: protocols use domain types only; no FastAPI imports; no runtime clients.

---

## 6. Application events

Domain events are persisted in an `event_outbox` table in the same transaction as the
mutation, then fanned out to (a) the SSE stream, (b) the audit log where security-relevant,
and (c) internal subscribers. This avoids lost events and duplicate side effects.

| Event | Payload core | Consumer |
|---|---|---|
| `task.created` | task_id, project_id, inputs count | UI, audit |
| `input.received` | task_id, input_id, kind | UI |
| `ingestion.started` | task_id, input_id | UI |
| `ingestion.completed` | task_id, input_id, source_id, status | UI, orchestrator |
| `ingestion.failed` | task_id, input_id, code | UI |
| `evidence.created` | task_id, snapshot_id, counts | UI, orchestrator |
| `classification.completed` | task_id, items, levels | UI, policy |
| `workflow.started` | execution_id, task_id | UI |
| `workflow.transitioned` | execution_id, from, to, actor | UI, audit |
| `agent.started` | execution_id, agent_run_id, agent_id | UI |
| `agent.completed` | agent_run_id, status, tokens, ms | UI |
| `agent.failed` | agent_run_id, code | UI |
| `verification.completed` | version_id, summary | UI |
| `review.required` | deliverable_id, version_id | UI, notification |
| `review.approved` | version_id, approval_id, approver | UI, export |
| `review.rejected` | version_id, reason_code | UI |
| `approval.revoked` | version_id, cause | UI, export |
| `export.ready` | job_id, artifacts | UI |
| `export.blocked` | job_id, gate, reason | UI, audit |
| `download.completed` | job_id, artifact_id, bytes | UI, audit |

### 6.1 Event envelope

```jsonc
{
  "id": "evt_01HF...",
  "type": "agent.completed",
  "occurred_at": "2026-12-13T10:24:02.113Z",
  "sequence": 41,                  // per aggregate, monotonic
  "aggregate": {"type": "workflow_execution", "id": "wfe_01HB"},
  "correlation_id": "tsk_01HB",
  "producer": "orchestrator",
  "schema_version": 1,
  "payload": { "agent_run_id": "agr_01HG", "status": "ok", "tokens": 12043, "ms": 8400 }
}
```

### 6.2 Ordering, delivery, idempotency

| Property | Rule |
|---|---|
| Ordering | Per aggregate (`sequence`), not global. The UI sorts SSE events by `sequence`. |
| Delivery | At-least-once to SSE; clients de-duplicate on `event.id`. |
| Outbox | Written in the mutation transaction; a dispatcher marks `dispatched_at`. |
| Replay | `GET /api/tasks/{id}/events?from_seq=N` replays persisted events |
| Schema version | Incremented on breaking payload change; consumers tolerate unknown fields |

---

## 7. SSE stream

```
GET /api/tasks/tsk_01HB/events
Accept: text/event-stream

event: agent.completed
id: evt_01HF
data: {"sequence":41,...}

: keepalive
```

Rules:

- Heartbeat every 15 s.
- Reconnect uses `Last-Event-ID`; the server replays from `sequence + 1`.
- The stream carries no source text, only IDs and counts.
- A closed task sends `event: stream.end` and closes.

---

## 8. Job and worker contract

```text
job
  id, kind (PARSE | RENDER | VERIFY | EMBED | EXPORT), payload JSON,
  status (QUEUED | RUNNING | SUCCEEDED | FAILED | CANCELLED),
  attempts, max_attempts, priority, run_after, locked_by, locked_at,
  last_error_code, created_at, updated_at
```

Claim query: `UPDATE job SET status='RUNNING', locked_by=:worker WHERE id = (SELECT id FROM job WHERE status='QUEUED' AND run_after<=now ORDER BY priority, created_at LIMIT 1) RETURNING *`.

- Lease timeout: a `RUNNING` job with a stale `locked_at` (default 10 min) returns to
  `QUEUED` and increments `attempts`.
- `max_attempts` default 3 with exponential backoff.
- Cancellation is checked between steps and at the start of a job.

---

## 9. Contract tests

| ID | Test | Pass condition |
|---|---|---|
| AP-01 | OpenAPI generation | The spec generates from the route models and validates |
| AP-02 | Client generation | The web client types generate from OpenAPI without manual edits |
| AP-03 | Error shape | Every error path returns problem details with a known `code` |
| AP-04 | Idempotency | Two `POST /tasks` with the same key create one task |
| AP-05 | ETag | Approving with a stale `If-Match` returns `412` |
| AP-06 | SSE ordering | Replay by `Last-Event-ID` produces a gap-free sequence |
| AP-07 | No content in errors | A failing parse error body contains no source text (canary test) |
| AP-08 | Auth | Every non-session route without a cookie returns `401` |
| AP-09 | CSRF | A mutation without `X-CSRF-Token` returns `403` |
| AP-10 | Protocol purity | Service protocols import no framework or runtime module |

---

## 10. Open questions

| ID | Question |
|---|---|
| Q-053 | SSE or WebSocket for progress? (SSE chosen for one-way simplicity) |
| Q-054 | Do we version URLs at 1.0, or keep a single `/api` with an OpenAPI version field? |
| Q-055 | Is an internal gRPC boundary worth it for the gateway, or is JSON fine? |
| Q-056 | Should download links be single-use tokens even on loopback? |

---

## 11. Assistant endpoints and events (added by the chatbot workstream)

### 11.1 Endpoints

| Method | Path | Purpose | Effects |
|---|---|---|---|
| POST | `/api/assistant/messages` | Send a message, get a stream | READ or PREPARE |
| GET | `/api/assistant/conversations` | List conversations in a project | READ |
| GET | `/api/assistant/conversations/{id}` | Read a conversation | READ |
| GET | `/api/assistant/conversations/{id}/events` | SSE stream for a long answer or task | READ |
| DELETE | `/api/assistant/conversations/{id}` | Soft delete | MUTATE |
| POST | `/api/assistant/actions/{action_id}/confirm` | Issue a confirmation token | MUTATE, CSRF required |
| POST | `/api/assistant/actions/{action_id}/execute` | Execute a confirmed action | MUTATE, token required |
| GET | `/api/assistant/memory` | Show what is remembered | READ |
| DELETE | `/api/assistant/memory/{id}` | Forget one item | MUTATE |
| GET | `/api/performance/summary` | Dashboard aggregates | READ |
| GET | `/api/performance/stages` | Stage latency table | READ |

There is **no** assistant endpoint for approval, export, classification change, model
install or skill install.

### 11.2 Request

```json
{
  "conversation_id": "cnv_01HG",
  "project_id": "prj_01HG",
  "message": "Turn this PDF into a 12-slide executive deck",
  "attachments": [{"kind": "file", "upload_id": "upl_01HG"}],
  "route_context": {"route_id": "route.tasks.new", "object_id": null},
  "stream": true
}
```

### 11.3 Stream events

| Event | Payload |
|---|---|
| `assistant.delta` | `{message_id, text_delta, index}` |
| `assistant.block` | `{kind: steps\|table\|citation\|feature_state, data}` |
| `assistant.action.proposed` | `{action_id, args_hash, effect_class, requires_confirm}` |
| `assistant.plan.ready` | `{draft_id, steps, deliverables, estimate}` |
| `assistant.task.linked` | `{task_id, deliverable_ids}` |
| `assistant.fallback` | `{mode: retrieval_only, reason}` |
| `assistant.error` | `{code, retryable}` |
| `assistant.done` | `{message_id, citations, feature_states, usage}` |

Rules:

- No source text in any event. IDs, counts and hashes only.
- `assistant.done` is sent exactly once, so the client can stop a typing state.
- A task started from chat reuses the existing `task.*` events; the assistant does not
  duplicate them.
- Reconnect uses `Last-Event-ID`, as in §7.

### 11.4 Contract tests

| ID | Test | Pass |
|---|---|---|
| AP-11 | Assistant route census | Every route calls the policy enforcer |
| AP-12 | No release endpoint | The assistant router contains no approval or export path |
| AP-13 | Confirmation binding | Token for arguments A rejected for arguments B |
| AP-14 | Stream single completion | Exactly one `assistant.done` per request |
| AP-15 | Content-free stream | Canary text never appears in any event |
| AP-16 | Fallback contract | `assistant.fallback` precedes a retrieval-only answer |

Performance endpoints expose aggregates only; they never return prompt text or file names.

---

## 12. Phase 04 implementation note — understanding endpoints and events

This section records what the code actually serves. It extends, and does not replace, the
contracts above. Source text is never returned in an event.

### 12.1 Endpoints (prefix `/api/v1`)

| Method | Path | Response |
|---|---|---|
| GET | `/multimodal/adapters` | Adapter list with `available`, `unavailable_reason`, limits and the local capability probe |
| POST | `/tasks/{task_id}/understand` | `{task_id, queued, skipped_active, skipped_existing, not_ready, sources, status}` |
| POST | `/sources/{source_id}/understand` | `{source_id, queued, ..., status}`; body `{force, source_ids}` |
| GET | `/tasks/{task_id}/understanding` | Counts by modality, evidence class and type; job states; adapter payload |
| GET | `/tasks/{task_id}/observations` | `{items[], count, summary}`; filters `observation_type`, `modality`, `source_id`, `limit` (1..1000) |
| GET | `/sources/{source_id}/observations` | `{source_id, ingestion_status, items[], count, counts, adapter_id, latest_job, adapters}` |
| GET | `/observations/{observation_id}` | One observation |
| POST | `/sources/{source_id}/cancel` | Cancels queued or running jobs for the source, including a pending understanding job after completed ingestion |

Every route calls the policy enforcer with `task:read` or `task:start` for the owning
project. `404` is returned for a missing observation; `409` and `422` follow the shared
error model.

### 12.2 Observation object

`schema_version`, `id`, `project_id`, `task_id`, `source_id`, `job_id`, `modality`,
`observation_type`, `label`, `text`, `structured`, `locator`, `related_sources`,
`confidence`, `confidence_basis`, `uncertainty`, `evidence_class`, `extraction_method`,
`adapter_id`, `adapter_version`, `model_id`, `model_version`, `validation_status`,
`warnings`, `created_at`.

`evidence_class` is one of `extracted`, `deterministic`, `heuristic`, `estimated`, `model`,
`unavailable`. `validation_status` is one of `unvalidated`, `candidate`, `unavailable`.
Observations are candidates. Phase 05 owns canonical evidence.

### 12.3 Events

| Event | Payload |
|---|---|
| `multimodal.job.created` | job_id, source_id, force |
| `multimodal.job.started` | job_id, source_id, format |
| `multimodal.modality.detected` | source_id, job_id, modality, format |
| `multimodal.observation.created` | source_id, job_id, observations, cross_modal_links, partial |
| `multimodal.validation.completed` | source_id, job_id, validation_status |
| `multimodal.job.partially_completed` | job_id, source_id, observations, cross_modal_links |
| `multimodal.job.completed` | job_id, source_id, observations, cross_modal_links |
| `multimodal.job.failed` | job_id, source_id, code, detail |
| `multimodal.job.cancelled` | job_id, source_id, reason |

### 12.4 Observation types by adapter

| Adapter | Types | Evidence class |
|---|---|---|
| `document.structure` | `document_structure`, `document_classification`, `document_summary`, `section_summary`, `entity`, `numeric_fact`, `table_structure`, `chart_data`, `page_ocr_text`, `document_figure`, `document_caption` | extracted, deterministic, heuristic |
| `spreadsheet.profile` | `dataset_profile`, `data_anomaly`, `column_relationship`, `column_trend`, `structured_profile` | deterministic, heuristic |
| `image.ocr` | `image_metadata`, `ocr_text`, `ocr_text_summary`, `image_classification` | extracted, heuristic |
| `image.semantics` | `image_description`, `image_scene`, `image_objects`, `chart_interpretation`, `diagram_interpretation`, `visual_semantics_unavailable` | model, estimated, unavailable |
| `audio.asr` | `transcript_segment`, `transcript`, `transcript_empty`, `transcript_insights`, `transcription_unavailable` | model, heuristic, unavailable |
| `audio.diarization` | `speaker_turn`, `speaker_segment`, `diarization`, `diarization_unavailable` | model, unavailable |
| `audio.metadata` | `audio_metadata`, `audio_silence` | extracted, deterministic |
| `video.frames` | `video_metadata`, `video_frames`, `video_scene_change`, `video_frame_text`, `video_summary`, `video_frame_description`, `video_frame_scene`, `video_frame_objects`, `video_chart_interpretation`, `video_diagram_interpretation` | deterministic, extracted, heuristic, model, estimated |
| `cross_modal.link` | `cross_modal_link`, `discrepancy_candidate` | heuristic, always `candidate` |

`chart_interpretation` is `estimated` and `candidate`: its numbers come from pixels.
`diagram_interpretation` is `model`: it names labels and a relationship it can see.

### 12.5 Capability report fields

`GET /sources/{id}/observations` → `adapters.capabilities` now carries:

```json
{
  "speech": {"available": true, "model": "tiny.en", "reason": null},
  "diarization": {"available": true, "engine": "sherpa-onnx (local, CPU)",
                   "model": "pyannote-segmentation-3.0 + 3D-Speaker CAM++", "reason": null},
  "visual_semantics": {"available": true, "engine": "Moondream 2 through PyTorch and Transformers (local)",
                        "model": "moondream2-2025-06-21", "device": "cuda", "reason": null}
}
```

`available: false` always comes with a `reason` that names the missing model and the fetch
script. `device` is reported, not assumed.

### 12.6 Contract tests

| ID | Test | Result |
|---|---|---|
| AP-20 | Observation shape is stable | PASS |
| AP-21 | No source text or storage path in responses or events | PASS |
| AP-22 | Cancelled job writes no observations | PASS |
| AP-23 | Re-run replaces, never duplicates, a source's observations | PASS |
| AP-24 | Understanding refuses a source whose ingestion did not complete | PASS |

---

## 13. Phase 05 implementation note — Canonical Evidence State

This section records what the API actually serves. It extends the contracts above.
`docs/CANONICAL_EVIDENCE_STATE.md` has the model and the rules.

### 13.1 Endpoints (prefix `/api/v1`)

| Method | Path | Response | Auth action |
|---|---|---|---|
| POST | `/tasks/{id}/ces/build` | `{task_id, snapshot_id, version, observations, evidence_created, skipped_non_claim_observations, claims_created, contradictions_detected, timeline_events, counts, note}` | `evidence:write` |
| GET | `/tasks/{id}/ces` | Counts by status, origin and modality; contradictions; entities; snapshot; classification ceiling | `evidence:read` |
| GET | `/tasks/{id}/claims` | `{items[], next_cursor}`; filters `status`, `origin`, `limit`, `cursor` | `evidence:read` |
| POST | `/tasks/{id}/claims` | Created claim (`201`) | `evidence:write` |
| GET | `/claims/{id}` | `{claim, links[], quantities[], temporals[], contradiction_ids[], history[], supersedes, superseded_by}` | `evidence:read` |
| PATCH | `/claims/{id}` | `{superseded_claim_id, claim}`; body `{text, reason, claim_kind?}` | `evidence:write` |
| POST | `/claims/{id}/links` | `{link, claim}`; body `{evidence_id, role, relationship_type, rationale, confidence?}` | `evidence:write` |
| DELETE | `/claims/{id}/links/{link_id}` | `{link, claim}`; `reason` query parameter required | `evidence:write` |
| POST | `/claims/{id}/verify` | `{claim, history}`; body `{status, reason}` | `claim:review` |
| GET | `/claims/{id}/history` | Revision list | `evidence:read` |
| GET | `/tasks/{id}/evidence` | `{items[], next_cursor}`; filters `modality`, `source_id`, `lifecycle_status`, `limit`, `cursor` | `evidence:read` |
| GET | `/evidence/{id}` | `{evidence, claims[], history[]}` | `evidence:read` |
| GET | `/evidence/{id}/source-context` | `{available, reason?, segments[]}` | `evidence:read` |
| POST | `/evidence/{id}/correction` | `{corrected, original, history}`; `201` | `evidence:write` |
| GET | `/tasks/{id}/contradictions` | `{items[]}` with both claims | `evidence:read` |
| POST | `/contradictions/{id}/resolve` | `{contradiction}`; body `{status, resolution, rationale}` | `claim:review` |
| GET | `/tasks/{id}/entities` | `{items[]}` | `evidence:read` |
| GET | `/entities/{id}` | `{entity, attributes[], relationships[]}` | `evidence:read` |
| GET | `/tasks/{id}/relationships` | Active relationships | `evidence:read` |
| POST | `/tasks/{id}/relationships` | `{relationship}`; `201` | `evidence:write` |
| GET | `/tasks/{id}/timeline` | Timeline events | `evidence:read` |
| POST | `/tasks/{id}/timeline` | `{event}`; `201` | `evidence:write` |
| GET | `/evidence/{id}/history` | Revision list | `evidence:read` |

Rule violations (`CesRuleError`) return `409` with the rule name as `code`, for example
`INVALID_TRANSITION`, `REASON_REQUIRED`, `EVIDENCE_NOT_ACTIVE`, `INVALID_CLAIM_KIND`.
Unknown ids return `404`. Cross-project and cross-task access returns
`403 PROJECT_SCOPE_DENIED`.

### 13.2 Evidence and claim objects

`evidence`: `id`, `project_id`, `task_id`, `source_id`, `observation_id`, `segment_id`,
`source_version`, `source_content_hash`, `modality`, `evidence_kind`, `text`, `text_hash`,
`location{location_type, page_number, slide_number, sheet_name, row_number,
cell_reference, section_path, timestamp_start_ms, timestamp_end_ms, bbox}`,
`provenance{extractor_id, adapter_version, model_id, model_version,
classification_source, correction_of, correction_reason, corrected_by}`,
`extraction_confidence`, `confidence_basis`, `evidence_class`, `uncertainty`,
`classification`, `lifecycle_status`, `version`, `created_at`, `updated_at`.

`claim`: `id`, `project_id`, `task_id`, `text`, `claim_kind`, `origin`,
`verification_status`, `human_review_status`, `verification_basis`,
`extraction_confidence`, `relationship_confidence`, `uncertainty`, `subject_entity_id`,
`time_period`, `classification`, `classification_source`, `source_id`, `observation_id`,
`supersedes_claim_id`, `version`, `verified_at`, `created_at`, `updated_at`.

`origin` is one of `source_derived`, `user_provided`, `ai_extracted`, `ai_inferred`.
`verification_status` is one of `unverified`, `awaiting_review`, `supported`,
`partially_supported`, `contradicted`, `insufficient_evidence`, `rejected`, `superseded`,
`withdrawn`.

### 13.3 Events

| Event | Payload |
|---|---|
| `evidence.created` | evidence_id, source_id, modality, evidence_class, classification (or correction_of, relinked) |
| `evidence.linked` | claim_id, evidence_id, role, relationship_type |
| `claim.created` | claim_id, origin, claim_kind, verification_status |
| `claim.updated` | claim_id, status; plus supersedes or removed_link_id |
| `contradiction.detected` | contradiction_id, kind, status |
| `contradiction.reviewed` | contradiction_id, status, resolution |
| `verification.changed` | claim_id, verification_status, basis |
| `ces.updated` | snapshot_id, version, counts, or evidence_id and change |

No event carries claim text or evidence text.

### 13.4 Contract tests

| ID | Test | Result |
|---|---|---|
| AP-25 | Claim and evidence shapes are stable | PASS |
| AP-26 | AI-derived claims never leave `awaiting_review` through a machine path | PASS |
| AP-27 | Evidence spans are immutable at the database level | PASS |
| AP-28 | Cross-project and cross-task access is refused | PASS |
| AP-29 | No claim or evidence text in events or audit payloads | PASS |

## 14. Phase 06 implementation note — Model Router and inference

Gateway endpoints (loopback only, `127.0.0.1:8100`):

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Status, runtimes, model states, resources, queue |
| GET | `/v1/models` | Registry entries plus installed-but-unregistered names |
| GET | `/v1/capabilities` | Capability → model ids |
| POST | `/v1/route` | Decision with per-model rejected reasons |
| POST | `/v1/infer` | One completion (text or validated JSON) |
| POST | `/v1/infer/stream` | SSE `token` / `done` / `error` |
| POST | `/v1/embed` | Embeddings with a dimension check |
| GET | `/v1/metrics` | Per-model counts, success rate, p50/p95, scheduler |
| GET | `/v1/requests` | Recent metadata: hashes, lengths, tokens, timings |
| POST | `/v1/models/{id}/enabled` | Enable or disable a registered model |
| POST | `/v1/models/{id}/unload` | Unload where the runtime supports it |
| POST | `/v1/refresh` | Re-read the registry |

API surface (`/api/v1`):

| Method | Path | Action | Purpose |
|---|---|---|---|
| GET | `/models` | `model:read` | Gateway state, models, resources, queue |
| GET | `/models/capabilities` | `model:read` | Capabilities of usable models |
| GET | `/models/metrics` | `metrics:read` | Gateway metrics |
| GET | `/models/requests` | `metrics:read` | Recent request metadata |
| POST | `/models/{id}/enabled` | `model:admin` | Enable or disable |
| POST | `/models/{id}/unload` | `model:admin` | Unload |
| POST | `/models/refresh` | `model:admin` | Re-read the registry |
| GET | `/assistant/providers` | `assistant:read` | Active provider and available providers |

Error mapping from the gateway:

| Gateway code | HTTP | API code |
|---|---|---|
| `NO_CAPABLE_MODEL` | 503 | `CAPABILITY_UNAVAILABLE` |
| `MODEL_NOT_INSTALLED`, `RUNTIME_ERROR` | 503 / 502 | `MODEL_UNAVAILABLE` |
| `CONTEXT_TOO_LONG` | 413 | `VALIDATION_FAILED` |
| `TIMEOUT` | 504 | `INFERENCE_TIMEOUT` |
| `CANCELLED` | 408 | `INFERENCE_CANCELLED` |
| `QUEUE_FULL` | 429 | `RATE_LIMITED` |
| `SCHEMA_INVALID_OUTPUT` | 422 | `SCHEMA_VALIDATION_FAILED` |
| `POLICY_BLOCKED`, `ENDPOINT_NOT_ALLOWED` | 403 | `FORBIDDEN` |

No new event type was added. Inference is a synchronous request with a request id, not a
durable workflow step; the gateway request log is the record. Task and conversation events
keep their Phase 02–05 shapes. The assistant stream keeps `message.start`,
`message.delta`, `message.done`, and adds `message.error` for an explicit failure.

| ID | Test | Result |
|---|---|---|
| AP-30 | Model page reports gateway state and never infers from the registry file | PASS |
| AP-31 | Assistant replies through the router; `is_mock` is true only for the test runtime | PASS |
| AP-32 | Streaming keeps the existing SSE frame names | PASS |
| AP-33 | Model admin needs `model:admin`; a read-only principal is refused | PASS |
| AP-34 | A missing gateway or model is a typed 503, not a fabricated answer | PASS |

---

## 15. Phase 07 implementation note — agents, skills, tools and executions

API surface (`/api/v1`):

| Method | Path | Action | Purpose |
|---|---|---|---|
| GET | `/agents` | `agent:read` | List registered agents with state, family, skills, tools, contracts |
| GET | `/agents/{agent_id}` | `agent:read` | Agent detail with skill state and tool contracts |
| POST | `/agents/{agent_id}/skill-suggestions` | `agent:read` | Deterministic keyword suggestions only; never activates |
| POST | `/agents/{agent_id}/executions` | `agent:run` + project scope | Run one agent on a project task; accepts optional `Idempotency-Key` |
| GET | `/agent-executions` | `agent:read` + project scope | List execution records, filter by project/task/agent, limit 1–100 |
| GET | `/agent-executions/{id}` | `agent:read` + project scope | Read one execution record |
| POST | `/agent-executions/{id}/cancel` | `agent:run` + project scope | Cancel an active execution (idempotent on terminal states) |
| GET | `/skills` | `skill:read` | List skills with state, permissions, validation and usage; filters `q`, `category`, `state` |
| GET | `/skills/{skill_id}` | `skill:read` | Skill detail with compatible agents |
| POST | `/skills/{skill_id}/enabled` | `skill:admin` | Enable/disable where lifecycle permits; writes audit `skill.enabled`/`skill.disabled` |
| GET | `/tools` | `agent:read` | Inspect closed read-only tool contracts (no invoke route) |

Request body for `POST /agents/{agent_id}/executions`:
`{project_id, task_id, instruction, focus?, skills?: [skill_id], auto_add_skills?: bool, exclude_skills?: [skill_id]}`.
Response is the execution object: `execution_id`, `agent_id`, `agent_version`, `family`,
`project_id`, `task_id`, `request_id`, `status` (`VALIDATING`, `QUEUED`, `RUNNING`,
`SUCCEEDED`, `PARTIAL`, `FAILED`, `CANCELLED`, `BLOCKED`), `input`, `output` (validated
JSON or null), `output_sha256`, `skills` (id, version, activation, reason), `tool_calls`,
`model_calls` (request id, model id/runtime/digest, prompt hash, usage, timings, mock
flag), `validation`, `warnings`, `context` (counts/withheld/token estimate/security
findings), `suggestions`, `auto_added`, `suppressed_optional`, `unavailable_optional`,
`error_code`, `error_detail`, `is_mock`, timing fields and timestamps.

New error codes: `AGENT_NOT_READY`, `AGENT_LIMIT_EXCEEDED`, `AGENT_CANCELLED`,
`AGENT_EXECUTION_FAILED`, `SKILL_NOT_FOUND`, `SKILL_DISABLED`, `SKILL_INCOMPATIBLE`,
`SKILL_CONFLICT`, `SKILL_LIMIT_EXCEEDED`, `TOOL_DENIED`. Skill resolution failures
return 409/422 and still store a `BLOCKED` execution row. Unknown agent/execution/skill
returns 404. Cross-project access returns 403 `PROJECT_SCOPE_DENIED`; missing permission
returns 403 `FORBIDDEN`.

Chat route: `POST /assistant/conversations/{conversation_id}/agents/{agent_id}/executions`
(body same execution fields, optional `Idempotency-Key`) checks `assistant:write` and uses
the same runtime. It stores a user message `[Agent <name>] <instruction>`, an assistant
message with provider `agent` and the real status/result (or typed failure), and returns
`{user, assistant, execution, agent}`. A JSON-shaped chat reply never starts an agent.

Existing event types `agent.started` and `agent.completed` are used with identifier-only
payloads: `execution_id`, `agent_id`, `agent_version`, `status`, `error_code`. New
audit actions: `agent.started`, `agent.executed`, `agent.cancelled`, `tool.invoked`,
`skill.enabled`, `skill.disabled`. Audit and events never contain prompts, source text,
model statements or output text.

### Phase 07 acceptance checks

| ID | Test | Result |
|---|---|---|
| AP-35 | Agent library and skill library list baseline entries; tool contracts are read-only | PASS |
| AP-36 | Four baseline agents execute and persist a record with versions and timings | PASS |
| AP-37 | Invalid schema is repaired once; a second failure is `FAILED` with no output | PASS |
| AP-38 | Unknown inference citation is removed (`PARTIAL`); missing factual citation fails | PASS |
| AP-39 | Required/optional/explicit skill activation is recorded; disabled skill cannot execute | PASS |
| AP-40 | Idempotency key returns the existing execution; cancellation is terminal and single-event | PASS |
| AP-41 | Cross-project read/run/list/cancel are denied; audit/events carry no content | PASS |
| AP-42 | Live local model runs research and governance agents with `is_mock=false` | PASS |

---

## 16. Phase 08 implementation note — multi-agent workflows

API surface (`/api/v1`):

| Method | Path | Action | Purpose |
|---|---|---|---|
| POST | `/workflows` | `workflow:write` + project scope | Plan a workflow for a project task. Accepts optional `Idempotency-Key`. Returns the workflow with its validated plan. |
| GET | `/workflows` | `workflow:read` + project scope | List workflows; filters `project_id`, `task_id`, `status`, `limit` (1–100). |
| GET | `/workflows/{id}` | `workflow:read` + project scope | Workflow detail with plan and tasks (`include_tasks`). |
| GET | `/workflows/{id}/plan` | `workflow:read` + project scope | Current plan version, validation, graph waves and limits. |
| GET | `/workflows/{id}/tasks` | `workflow:read` + project scope | Ordered task rows with status, attempt, execution refs, warnings, timings. |
| GET | `/workflows/{id}/tasks/{task_key}` | `workflow:read` + project scope | One task row. |
| GET | `/workflows/{id}/result` | `workflow:read` + project scope | Consolidated result: completeness, task summaries, findings, conflicts, limitations, blockers, provenance. Available after a terminal state. |
| GET | `/workflows/{id}/checkpoints` | `workflow:read` + project scope | Ordered checkpoints (version, reason, state summary, timestamp). |
| POST | `/workflows/{id}/approve` | `workflow:approve` + project scope | Approve an `AWAITING_APPROVAL` plan; makes the workflow `READY`. Writes audit `workflow.plan.approved`. |
| POST | `/workflows/{id}/reject` | `workflow:approve` + project scope | Reject the plan; terminal `CANCELLED`-style refusal with audit. |
| POST | `/workflows/{id}/revise` | `workflow:write` + project scope | Change objective/focus/approval requirement and re-plan (new plan version). |
| POST | `/workflows/{id}/execute` | `workflow:write` + project scope | Start execution of a `READY` plan; starts the coordinator. |
| POST | `/workflows/{id}/pause` | `workflow:write` + project scope | Request pause after active tasks; workflow becomes `PAUSED`. |
| POST | `/workflows/{id}/resume` | `workflow:write` + project scope | Resume a paused workflow. |
| POST | `/workflows/{id}/cancel` | `workflow:cancel` + project scope | Cancel the workflow; active tasks are cancelled, terminal states are idempotent. |
| GET | `/workflows/{id}/events` | `workflow:read` + project scope | SSE stream of workflow events (`after`/`Last-Event-ID`). |
| POST | `/assistant/conversations/{id}/workflows` | `assistant:write` + `workflow:write` | Explicit chat workflow request: body `{project_id, task_id, objective, focus?, require_approval?, max_parallelism?, auto_start?}`. Stores user and assistant messages and returns `{user, assistant, workflow, started}`. |

Workflow statuses: `CREATED`, `PLANNING`, `VALIDATING`, `AWAITING_APPROVAL`, `READY`,
`RUNNING`, `PAUSED`, `CANCELLING`, `SUCCEEDED`, `PARTIALLY_SUCCEEDED`, `FAILED`, `BLOCKED`,
`CANCELLED`. Task statuses: `PENDING`, `READY`, `QUEUED`, `RUNNING`, `RETRYING`, `SUCCEEDED`,
`SUCCEEDED_WITH_WARNINGS`, `FAILED`, `BLOCKED`, `SKIPPED`, `CANCELLED`. A workflow may be
run again after revision as a new run; each task attempt uses its own Phase 07 execution
with idempotency key `wf:<workflow>:<task>:a<attempt>`.

Workflow object fields: `id`, `project_id`, `task_id`, `conversation_id`, `objective`,
`focus`, `constraints`, `status`, `planner_mode`, `planner_is_mock`, `planner_warnings`,
`plan_version`, `approval_required`, `approval_state`, `approval_reason`, `approved_by`,
`approved_at`, `max_parallelism`, `pause_requested`, `cancel_requested`, `run_count`,
`recovery_warnings`, `error_code`, `error_detail`, `result_available`, `task_counts`,
`plan` (tasks, graph waves, validation, approval, limitations, unsupported operations),
`tasks` when requested, and timestamps.

Event types (identifier-only payloads): `workflow.created`, `workflow.plan.generated`,
`workflow.plan.approved`, `workflow.plan.rejected`, `workflow.started`, `workflow.task.ready`,
`workflow.task.started`, `workflow.task.completed`, `workflow.task.failed`,
`workflow.task.retried`, `workflow.task.blocked`, `workflow.task.skipped`, `workflow.paused`,
`workflow.resumed`, `workflow.cancelled`, `workflow.completed`, `workflow.failed`.
Payloads carry identifiers, status, attempt, durations, hashes and reason codes only —
never prompts, evidence text, model output or checkpoint content.

Errors: the workflow error codes include `WORKFLOW_NOT_FOUND`, `INVALID_WORKFLOW_TRANSITION`,
`PLAN_VALIDATION_FAILED`, `APPROVAL_REQUIRED`, `MISSING_CAPABILITY`, `MODEL_PLAN_REJECTED`,
`UNSUPPORTED_OPERATION`, `AGENT_NOT_FOUND`, `AGENT_VERSION_CHANGED`, `AGENT_NOT_READY`,
`SKILL_DISABLED`, `DEPENDENCY_FAILED`, `TASK_TIMEOUT`, `WORKFLOW_CANCELLED`, `RECOVERY_*
warnings`, and the Phase 07 runtime codes surfaced through task `error_code`.

Contract tests: `tests/integration/test_workflows.py`, `tests/security/test_workflows_security.py`,
`tests/unit/test_orchestration_units.py`, `tests/integration/test_workflow_reliability.py`.

---

## Phase 10 — security API

| Method and path | Purpose | Policy |
|---|---|---|
| `GET /security/meta` | Policy version, classes, detectors, audiences, actions and outcomes | `security:read` |
| `POST /security/scan` | Detect and mask sensitive values; propose a class | `security:read` |
| `POST /security/classify` | Classification decision with provenance | `security:read` |
| `POST /security/disclosure/preview` | Deterministic audience action for a text span | `security:read` |
| `GET /security/findings` | Masked findings, project-scoped | `security:read` |
| `GET /security/gates` | Gate decisions, project-scoped | `security:read` |
| `GET /security/artifacts/{id}` | Gate, findings and latest decision for one file | `security:read` |
| `POST /security/artifacts/{id}/revalidate` | Re-read the stored file and rerun every check | `security:write` |
| `GET /security/decisions` | Classification and disclosure provenance | `audit:read` |
| `GET /security/events` | Security events with identifier-only payloads | `audit:read` |

Artifact responses add `security_status` (`PENDING`, `PASS`, `NEEDS_REVIEW`, `INCOMPLETE`,
`FAIL`, `BLOCKED`) and a `security` object. Download of FAIL, BLOCKED or PENDING returns
409 `SECURITY_GATE_BLOCKED` / `SECURITY_GATE_INCOMPLETE`. A stored decision that no
longer covers the current file hash, current audience or current policy version is
refused as stale with `SECURITY_GATE_INCOMPLETE`. INCOMPLETE is refused only when
`DYNAMISM_SECURITY_BLOCK_ON_INCOMPLETE=true`.

Authentication: with `DYNAMISM_SECURITY_PRINCIPALS_JSON` set, every route requires
`Authorization: Bearer <token>` and the token resolves to one role, tenant, project scope
and clearance. A missing or unknown token returns 401 `UNAUTHORIZED`; an out-of-scope
resource returns 403 `PROJECT_SCOPE_DENIED`; a resource above the caller's clearance
returns 403 `FORBIDDEN` ("Clearance denied"). Project responses now include `tenant_id`.
With the registry unset, the single local principal is used (loopback-only default).
Refused actions and clearance refusals write one `access.denied` audit row.

Event types: `security.gate.evaluated`, `security.finding.recorded`. Payloads contain
artifact and transformation ids, outcome, release flag, finding count, inspection status,
verification status, classification and audience. They never contain source text, a
secret or a personal value.

New tables (migration `b9c6d7e8f0a1`): `security_finding`, `security_gate_result`,
`classification_assignment`, `disclosure_decision`. Artifact gains `security_status` and
`security_json`. Migration `c2d3e4f5a6b7` adds `project.tenant_id` (default `tnt_local`)
and its index.

Contract tests: `tests/integration/test_security_gate.py`,
`tests/security/test_security_phase10.py`, `tests/unit/test_security_engines.py`.

---

## Phase 11 — human review, versioning, approval and export API

All review rules (versioning, eligibility, approval hash binding, security revalidation and
export gating) are enforced in `services/review/service.py`. Routes validate request shape
and translate errors to RFC 9457 responses.

### Review and version routes

| Method and path | Body / query | Policy | Purpose |
|---|---|---|---|
| `GET /reviews/queue` | `project_id?`, `status?`, `search?`, `limit` ≤ 200 | `deliverable:read` | Project/tenant-scoped versions with title, version, status, change summary, hash, approval flag |
| `GET /reviews/compare` | `left`, `right` | `deliverable:read` | Same-deliverable version comparison: `changed`, `section_changes`, `diff` |
| `GET /reviews/activity` | `limit` ≤ 200 | `deliverable:read` | Real stored events (`review.*`, `approval.*`, `export.*`, `security.*`, `transformation.*`) filtered by scope |
| `GET /reviews/{version_id}` | — | `deliverable:read` + scope/clearance | Full workspace: version content, artifacts, versions, evidence/claims/contradictions, verification, security gate/findings (masked), comments, approvals, eligibility, permissions, lifecycle |
| `GET /reviews/{version_id}/export-formats` | — | `deliverable:read` | Rendered formats/artifacts for this exact content version |
| `POST /reviews/{version_id}/edit` | `{content: object, change_summary?: string}` | `deliverable:write` on latest | Validate content; 422 on invalid, 409 on identical content; create version N+1 with re-render and security re-evaluation |
| `POST /reviews/{version_id}/comments` | `{body, section_id?}` | `claim:review` or `deliverable:write` | Add general/section comment (201) |
| `POST /reviews/comments/{comment_id}/resolve` | — | `claim:review` or `deliverable:write` | Mark comment resolved |
| `POST /reviews/{version_id}/approve` | `{note?}` | `release:approve` | Approve latest eligible version; returns workspace; 409 with blockers otherwise |
| `POST /reviews/{version_id}/reject` | `{reason: string}` | `release:approve` | Reject with required reason |
| `POST /reviews/{version_id}/regenerate` | `{mode: "full"\|"section", section_id?, comment?}` | `review:regenerate` | Create a real transformation request linked by `review_source_version_id`; the completed regeneration appends version N+1 under the same deliverable. Section mode merges only the target section; all other sections and top-level content are preserved. Rejects stale/non-latest sources and pending edits/approvals during regeneration |
| `POST /reviews/{version_id}/revalidate` | — | `security:write` or `release:approve` or `deliverable:write` | Re-inspect stored artifacts with current policy/audience, update the Phase 10 gate, return refreshed workspace plus `revalidated`/`revalidated_note`. Never creates or changes an approval |

### Export routes

| Method and path | Body / query | Policy | Purpose |
|---|---|---|---|
| `POST /exports` | `{version_ids: string[], formats?: string[]}` | `release:approve` | Verify approval binding, clearance, classification drift and fresh artifact security gates; create `ExportJob` (201) with entries and `zip_url` |
| `GET /exports` | `project_id?`, `limit` ≤ 200 | `release:approve` (or read grant per service policy) | Scoped export history |
| `GET /exports/{export_id}` | — | `release:approve` | One export job with entries and download events |
| `GET /exports/{export_id}/files/{artifact_id}` | — | `release:approve` + fresh checks | Stream one approved file; headers include `Content-Disposition`, `Content-Length`, `X-Content-Type-Options: nosniff`, `Cache-Control: no-store`, `X-Content-SHA256`; records `DownloadEvent` and `export.downloaded` |
| `GET /exports/{export_id}/download` | — | `release:approve` + fresh checks | Stream ZIP (`MANIFEST.json`, `README.txt`, fixed timestamp); records download |

Key error codes introduced/used: `VALIDATION_FAILED` (422 edit), `APPROVAL_REVOKED` (409,
committed revocation before raise), `NOT_APPROVED_FOR_THIS_VERSION`/blocking reasons (409),
`SECURITY_GATE_BLOCKED`/`SECURITY_GATE_INCOMPLETE` (409), `PROJECT_SCOPE_DENIED`/
`FORBIDDEN` clearance (403). Details never contain content, secrets or file paths.

### Phase 11 events

Identifier-only payloads: `review.requested`, `review.comment.added`,
`review.comment.resolved`, `review.version.created`, `review.approved`, `review.rejected`,
`review.regeneration.requested`, `approval.revoked`, `export.created`, `export.blocked`,
`export.downloaded`. Artifact/responses now include `content_version_id` linking files to
the exact content version.

Contract tests: `tests/integration/test_review_export.py` (7 tests), `tests/integration/test_review_remediation.py` (9 tests), `tests/e2e/test_review_export_e2e.py` (3 journeys), `tests/integration/test_assistant.py`.
