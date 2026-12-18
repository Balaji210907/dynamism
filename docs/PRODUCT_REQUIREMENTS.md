# DYNAMISM — Product Requirements

| Field | Value |
|---|---|
| Document | PRODUCT_REQUIREMENTS.md |
| Version | 1.0.0 (Phase 01) |
| Status | Specified — no implementation exists |
| Owner | Product + Architecture |

---

## 1. Purpose and scope

This document defines what DYNAMISM must do across Phases 01–12. It is the source of
truth for product scope. Technical designs live in the architecture documents and must
satisfy the requirements here.

**In scope:** the full platform described in §3 of the master prompt plus the 32
capabilities in §5 of this document.

**Out of scope for Phase 01:** code, UI, models, deployment, benchmarks, certification.

---

## 2. Confirmed requirements (product level)

| ID | Requirement | Why it is non-negotiable |
|---|---|---|
| R-001 | All AI inference is local. No inference request leaves the machine. | Privacy promise; product positioning. |
| R-002 | One Model Router is the only path from the product to a model runtime. | Control, auditability, portability. |
| R-003 | URL, typed prompt and file input are all first-class, and mixable in one task. | Core workflow. |
| R-004 | Every source keeps provenance: URL, retrieval time, hash, extractor version, location. | Trust and traceability. |
| R-005 | Canonical Evidence State (CES) is stored apart from generated interpretation. | "Protect the truth." |
| R-006 | Every generated factual claim is linked to evidence or marked `UNSUPPORTED`, `INFERRED` or `NEEDS_VERIFICATION`. | Prevent confident invention. |
| R-007 | Audience-specific outputs are filtered from protected evidence, not re-summarised from an unfiltered draft. | Disclosure control. |
| R-008 | Deterministic backend policy decides classification and release. AI only proposes. | Security cannot depend on a model. |
| R-009 | Human review and approval are required before any deliverable is `EXPORT_READY`. | Governance. |
| R-010 | Every manual edit creates a new immutable version; approval does not carry over. | Integrity. |
| R-011 | Approved deliverables can be downloaded locally, as single files or a ZIP. | User ownership of output. |
| R-012 | Every state change on a protected object writes an audit event. | Accountability. |
| R-013 | Operational data stays on the local machine by default. No telemetry carries content. | Privacy. |
| R-014 | Fail-closed: if a mandatory security check cannot run, release is blocked. | Defence in depth. |
| R-015 | Do not claim a capability works without an automated test that demonstrates it. | Honesty of the product and of this repo. |

---

## 3. Users and roles

| Persona | Need | Primary surfaces |
|---|---|---|
| **Individual analyst** | Turn mixed sources into audience-ready documents, quickly | New Task, Review, Output Library |
| **Team member** | Contribute sources and review deliverables, without seeing restricted material | Projects, Review |
| **Reviewer / approver** | Check evidence, security findings, then approve or reject | Review workspace, verification panel |
| **Security officer** | Set classifications and disclosure policy; audit releases | Settings, Security, Audit |
| **Workspace owner** | Manage models, skills, templates, users and retention | Model Management, Settings |
| **Organisation admin** (Phase 12+) | Enforce policy across users | Admin surface |

Identity is local by default: a single local account on first run. Multi-user,
role-based access and organisation tenancy are **planned (Phase 12)**, not available
earlier. Documents that mention reviewers or roles describe the *designed* model; the
Phase 02–11 build runs in single-user mode with the data model already in place.

---

## 4. The 32 capabilities

Each capability has a stable ID (C01–C32), an assigned phase, and acceptance criteria
that can be tested. A capability is only "delivered" when its acceptance tests pass.

Column key: **Ph** = implementation phase. **Dep** = hard dependency.

### 4.1 Capability index

| ID | Capability | Ph | Dep |
|---|---|---|---|
| C01 | Multi-source input ingestion | 03 | C02 |
| C02 | Source identity and provenance | 03 | — |
| C03 | Format-specific extraction (text/docs/tables) | 03 | C01 |
| C04 | Multimodal extraction (image/audio/video/OCR) | 04 | C03, C06 |
| C05 | Source understanding (structure, entities, summary) | 05 | C03, C06 |
| C06 | Local Model Router | 06 | C07 (hardware profile) |
| C07 | Model registry, hardware discovery, capability detection | 02–06 | — |
| C08 | Canonical Evidence State build | 05 | C03, C05 |
| C09 | Source traceability and citation anchors | 05 | C08 |
| C10 | Content classification (labels on sources and evidence) | 10 (proto in 03) | C08 |
| C11 | Audience-aware transformation and disclosure filtering | 10 | C10, C08 |
| C12 | Access control (RBAC/ABAC enforcement point) | 10 | C10 |
| C13 | Agent runtime and agent registry | 07 | C06 |
| C14 | Reusable skills library | 07 | C13 |
| C15 | Skill suggestion, selection and `@` invocation | 07 | C14 |
| C16 | Multi-agent orchestration (deterministic state machine) | 08 | C13, C14 |
| C17 | Parallel and sequential execution, queues, retries | 08 | C16 |
| C18 | Task monitoring, progress and cancellation | 08 | C16 |
| C19 | Deliverable registry and catalogue (165+) | 09 | C08, C06 |
| C20 | Deliverable generation pipeline | 09 | C19, C16 |
| C21 | Rendering to file formats (export adapters) | 09, 11 | C20 |
| C22 | Evidence verification | 10 | C08 |
| C23 | Contradiction detection | 10 | C08 |
| C24 | Output quality evaluation | 10 | C20 |
| C25 | Privacy and disclosure checks (PII, secrets, leakage) | 10 | C10 |
| C26 | Human review and editing workspace | 11 | C20, C25 |
| C27 | Version management | 11 | C26 |
| C28 | Approval and rejection workflow | 11 | C27, C25 |
| C29 | Local export, download and ZIP packaging | 11 | C28 |
| C30 | Audit trail and event log | 02, extended 10–11 | — |
| C31 | Project, task history, output library management | 02, 11 | C30 |
| C32 | Model management UI, settings, onboarding, tutorials | 09–11 | C06 |
| C33 | Assistant product knowledge (retrieval over product docs) | 09 | C06 |
| C34 | Assistant navigation and action registry | 09 | C12 |
| C35 | Conversational transformation through the existing engine | 09–10 | C16, C20 |
| C36 | Conversation store, context and memory policy | 09 | C30, C31 |
| C37 | Interactive onboarding and tutorials | 09 | C33, C34 |
| C38 | Performance observability and benchmark harness | 02, 12 | C30 |

### 4.2 Capability detail

For each capability: purpose, user value, inputs, outputs, dependencies, permissions,
failure conditions, acceptance criteria.

---

#### C01 — Multi-source input ingestion

- **Purpose:** Accept URLs, typed prompts and files into one task through one pipeline.
- **User value:** One workspace for every kind of input; no copy-paste between tools.
- **Inputs:** `TaskInput` records of type `url | prompt | file`.
- **Outputs:** `Source` + `SourceVersion` + normalised `ExtractedDocument`.
- **Dependencies:** C02.
- **Permissions:** `task.input.create`; URL fetch requires network permission `net.fetch`;
  file parse runs in a sandboxed worker with no network.
- **Failure conditions:** URL blocked by SSRF policy; file exceeds size limit; format
  unsupported; parser error; checksum mismatch after download.
- **Acceptance:** (a) a task with 2 URLs + 3 PDFs + 1 XLSX + 1 prompt + 1 image produces
  one task with 8 `TaskInput` rows and 8 `Source` rows; (b) each source has an order index,
  a type, and a hash; (c) a blocked URL creates a `FAILED` input with a machine-readable
  reason and does not fail the task; (d) re-submitting the same file hash dedupes the blob
  but creates a new `Source` if the task differs.

#### C02 — Source identity and provenance

- **Purpose:** Give every piece of information a stable identity and a history.
- **User value:** Every statement can be traced back to where it came from.
- **Inputs:** Raw bytes, URL, or prompt text.
- **Outputs:** `Source` (ULID `src_`), `SourceVersion` (content hash), retrieval metadata.
- **Dependencies:** none.
- **Permissions:** read within project scope only.
- **Failure conditions:** hash collision (treated as same content — expected); time source
  unavailable (clock skew logged).
- **Acceptance:** Source hash is SHA-256 of canonical bytes; retrieval timestamp is stored
  in UTC ISO-8601; a source fetched twice with different content creates a second
  `SourceVersion`, never overwriting the first.

#### C03 — Format-specific extraction

- **Purpose:** Turn each supported format into structured text with locations.
- **User value:** Reliable content, not garbled text.
- **Inputs:** `SourceVersion` blob.
- **Outputs:** `ExtractedDocument` (blocks with `block_id`, text, location, page/slide/
  sheet/cell, style hints).
- **Dependencies:** C01.
- **Permissions:** sandbox only; no network; CPU and memory quotas.
- **Failure conditions:** encrypted PDF, corrupt archive, unsupported codec, parser crash,
  password-protected DOCX.
- **Acceptance:** Each format in the Phase 03 matrix has at least one golden-file test.
  A format is marked "supported" only when that test passes. Unsupported formats fail
  with `EXTRACTION_UNSUPPORTED`, never with a partial silent extraction.
- **Supported in Phase 03:** PDF (text layer), DOCX, PPTX, XLSX, CSV, TXT, MD, JSON, XML,
  YAML. **Phase 04:** images (OCR + caption), audio (ASR), video (ASR + keyframes).
  **Deferred:** scanned PDFs without OCR, legacy `.doc`/`.ppt`, archives.

#### C04 — Multimodal extraction

- **Purpose:** Understand images, audio and video locally.
- **User value:** A screenshot, a recorded meeting or a photo of a whiteboard becomes usable evidence.
- **Inputs:** Image, audio and video blobs.
- **Outputs:** OCR text with boxes, image captions, transcripts with timestamps,
  speaker segments (if a diarisation model is available), keyframes.
- **Dependencies:** C03, C06.
- **Permissions:** Model Router capability `ocr | image_understanding | asr`.
- **Failure conditions:** no capable model registered; media longer than the configured
  limit; unsupported codec (FFmpeg probe fails).
- **Acceptance:** OCR output carries per-word bounding boxes mapped to block IDs; a
  transcript segment carries start/end milliseconds; a media file with no capable model
  produces a clear `CAPABILITY_UNAVAILABLE` state, not an empty transcript.

#### C05 — Source understanding

- **Purpose:** Summarise and structure each source into entities, topics and claims.
- **User value:** The system knows what a document is about before it writes anything.
- **Inputs:** `ExtractedDocument`.
- **Outputs:** Candidate claims, entities, topics, dates, numbers, with locations.
- **Dependencies:** C03, C06.
- **Permissions:** Model Router `text_generation`, `information_extraction`.
- **Failure conditions:** model timeout; invalid JSON from model (schema-invalid output
  is rejected and retried once, then degraded to deterministic heuristics).
- **Acceptance:** extraction output validates against `ClaimCandidate` JSON schema;
  no claim without a source location is written as a claim (it becomes a candidate with
  `location: null` and status `UNLOCATED`).

#### C06 — Local Model Router

- **Purpose:** The only gateway to AI models: discovery, routing, scheduling, logging.
- **User value:** Works on the user's hardware; no data leaves the machine.
- **Inputs:** Inference requests with capability, size hint, priority, task context.
- **Outputs:** Inference results with model ID, version, latency, token counts.
- **Dependencies:** C07.
- **Permissions:** internal only; no external network.
- **Failure conditions:** no compatible model; VRAM exhausted; runtime crashed; queue
  full; request timeout.
- **Acceptance:** see MODEL_ROUTER_SPECIFICATION.md §12 test list. Key test: no module
  other than the router can import a runtime client (enforced by an import-boundary lint
  test).

#### C07 — Model registry and hardware discovery

- **Purpose:** Know what hardware exists and which models can run on it.
- **Acceptance:** `dynamism doctor` outputs CPU, RAM, GPU name, VRAM, disk, runtime
  availability and a compatibility verdict per registered model — without downloading
  any model.

#### C08 — Canonical Evidence State

- **Purpose:** The structured, evidence-linked representation of all source information.
- **Acceptance:** see EVIDENCE_AND_DATA_MODEL.md §11. Key test: a claim generated by an
  agent cannot be persisted with `status = VERIFIED_BY_SOURCE` unless it has at least one
  `EvidenceRef` whose source location exists.

#### C09 — Source traceability

- **Purpose:** Reach from any statement back to the exact place in the source.
- **Acceptance:** a rendered deliverable contains citation anchors that resolve to
  `(source_id, source_version_id, block_id, char_start, char_end)`; a broken anchor fails
  the verification report with `BROKEN_CITATION`.

#### C10 — Classification

- **Purpose:** Label content by sensitivity so downstream filtering can decide.
- **Acceptance:** a document containing an API key is labelled at least `CREDENTIALS`;
  the label is recorded on the evidence item, not on the whole document only.

#### C11 — Audience-aware transformation

- **Purpose:** Produce materially different outputs for different audiences from the same
  protected evidence.
- **Acceptance:** an integration test with a secret in the source produces four
  deliverables (public, management, technical, restricted); the public and management
  outputs contain zero secret substrings; the restricted output contains the secret and
  is only readable by a principal with clearance.

#### C12 — Access control

- **Purpose:** Make authorisation explicit and enforced, not implied by audience choice.
- **Acceptance:** a request to read restricted evidence by a principal without clearance
  returns `403` from the API and writes an audit event `access.denied`; the check is a
  single shared policy function used by every read path (tested by a route-census test
  that enumerates endpoints and asserts each calls the policy guard).

#### C13 — Agent runtime

- **Acceptance:** an agent is loadable only if its manifest validates, its declared
  capabilities exist in the Model Router, and its tool allowlist is a subset of the
  grant it requests.

#### C14 — Skills library

- **Acceptance:** see SKILLS_ARCHITECTURE.md §9.

#### C15 — Skill activation

- **Purpose:** Three ways to activate a skill, with user choice respected.
- **Acceptance:** (a) automatic recommendation lists at most 5 skills with a reason
  string each; (b) a manually deselected skill is not re-added by auto-detection;
  (c) typing `@Cybersecurity-Analysis` binds that skill explicitly and records
  `activation = EXPLICIT` in the execution plan.

#### C16 — Orchestration

- **Acceptance:** the workflow state machine rejects illegal transitions
  (`APPROVED → GENERATING`), an agent cannot transition a workflow into `APPROVED`,
  and a failing step produces `PARTIAL` or `FAILED` with a reason, never a silent success.

#### C17 — Parallel execution

- **Acceptance:** two independent agents run concurrently when the scheduler grants
  capacity; a third that needs the same single-slot model queues and reports `QUEUED`.

#### C18 — Task monitoring

- **Acceptance:** progress events arrive in order per workflow; cancelling a task stops
  new agent starts within 1 scheduler tick and marks in-flight steps `CANCELLED`.

#### C19 — Deliverable catalogue

- **Acceptance:** the catalogue loads all definitions, each validates against the
  deliverable schema, and count ≥ 165 is asserted by a test. Definitions without a
  renderer are `DRAFT` and cannot be selected for production use.

#### C20 — Deliverable generation

- **Acceptance:** content generation and rendering are separate steps; a generation
  failure never leaves a rendered file; a render failure keeps the generated content
  version and reports `RENDER_FAILED`.

#### C21 — Rendering

- **Acceptance:** each renderer has a golden comparison test (structural, not pixel) and
  a corrupted-output check (file opens in the target library).

#### C22 — Evidence verification

- **Acceptance:** every claim in an output is classified as `SUPPORTED`, `PARTIAL`,
  `UNSUPPORTED` or `CONTRADICTED`; the report lists counts and per-claim detail.

#### C23 — Contradiction detection

- **Acceptance:** two sources asserting different values for the same attribute of the
  same entity produce a `Contradiction` record linked to both evidence items.

#### C24 — Quality evaluation

- **Acceptance:** rubric scores (coverage, structure, audience fit, clarity, length) are
  produced by a local model with a documented rubric, and low scores flag the deliverable
  for review; scores are advisory, never approval.

#### C25 — Privacy checks

- **Acceptance:** the PII/secret scanner runs before export; a hit above policy threshold
  blocks export with `BLOCKED_BY_SECURITY` unless a recorded, authorised override exists.

#### C26–C28 — Review, versions, approval

- **Acceptance:** see HUMAN_REVIEW_AND_EXPORT_SPECIFICATION.md §9. Key test: editing an
  approved deliverable creates version N+1 in `AWAITING_HUMAN_REVIEW` and the old
  approval remains attached only to version N.

#### C29 — Export and download

- **Acceptance:** a single approved deliverable downloads with a meaningful filename and
  a SHA-256 manifest; a multi-select produces a ZIP with a manifest; a download of a
  non-approved deliverable is refused with `409 NOT_APPROVED`.

#### C30 — Audit trail

- **Acceptance:** every protected mutation writes exactly one `AuditEvent` in the same
  transaction as the mutation (tested with a transaction rollback test); audit rows are
  append-only (no UPDATE/DELETE grant for the app role).

#### C31 — Project and library management

- **Acceptance:** a task always belongs to exactly one project; deleting a project is a
  soft delete that preserves audit; output library filters by project, status and type.

#### C32 — Model management, settings, onboarding

- **Acceptance:** settings persist locally; theme preference persists; onboarding can be
  skipped and replayed; every control shown either works or is visibly disabled with a
  reason ("not available until Phase X").

---

#### C33–C37 — Conversational assistant

The assistant is specified in five parts, each with its own document:

| ID | Capability | Spec | Key acceptance |
|---|---|---|---|
| C33 | Product knowledge assistant | [AI_CHATBOT_PRODUCT_SPECIFICATION.md](AI_CHATBOT_PRODUCT_SPECIFICATION.md), [CHATBOT_KNOWLEDGE_AND_RAG_SPECIFICATION.md](CHATBOT_KNOWLEDGE_AND_RAG_SPECIFICATION.md) | 120-question set, ≥ 90 % state-correct, zero planned-as-available |
| C34 | Navigation and actions | [CHATBOT_NAVIGATION_AND_ACTION_REGISTRY.md](CHATBOT_NAVIGATION_AND_ACTION_REGISTRY.md) | 100 % of navigation requests resolve to a registered route or an explicit refusal |
| C35 | Conversational transformation | [CHATBOT_CONVERSATIONAL_TRANSFORMATION_SPECIFICATION.md](CHATBOT_CONVERSATIONAL_TRANSFORMATION_SPECIFICATION.md) | Chat-created task equals composer-created task, field by field |
| C36 | Context and memory | [CHATBOT_CONTEXT_AND_MEMORY_POLICY.md](CHATBOT_CONTEXT_AND_MEMORY_POLICY.md) | Zero cross-project leaks; every stored memory is visible to the user |
| C37 | Onboarding tutor | [AI_CHATBOT_PRODUCT_SPECIFICATION.md](AI_CHATBOT_PRODUCT_SPECIFICATION.md) §4.5 | 11-step guided flow reaches an approved download, replayable |

Architecture and UX are in [CHATBOT_SYSTEM_ARCHITECTURE.md](CHATBOT_SYSTEM_ARCHITECTURE.md)
and [CHATBOT_UX_AND_INTERACTION_SPECIFICATION.md](CHATBOT_UX_AND_INTERACTION_SPECIFICATION.md).

#### C38 — Performance observability

- **Purpose:** make every stage measurable, locally and without content.
- **Acceptance:** 20 of 20 pipeline stages emit a stage event; metrics overhead ≤ 2 %;
  a canary string never appears in any metric row.
- **Spec:** [PERFORMANCE_OBSERVABILITY_SPECIFICATION.md](PERFORMANCE_OBSERVABILITY_SPECIFICATION.md).

---

## 5. Explicit non-goals (Phases 01–12)

| Not building | Reason |
|---|---|
| Cloud inference or cloud storage | Violates R-001, R-013 |
| Mobile apps | Desktop-first workspace |
| Real-time multi-user collaboration (CRDT) | Not needed; single-writer review model |
| Model training or fine-tuning UI | Out of scope; use pretrained local models |
| Marketplace for third-party skills | Security surface too large before Phase 12 |
| Microservice deployment | Premature; one API process with internal module boundaries |
| Automatic publishing to social platforms | Export is local by design |

## 6. Product-level open questions

| ID | Question | Blocks |
|---|---|---|
| Q-001 | Is single-user mode enough for the first release, or do we need multi-user from Phase 02? | C12 scope |
| Q-002 | What is the retention default for source blobs (30/90/365 days)? | C31, storage |
| Q-003 | Which licence will the project ship under? | Repo, distribution |
| Q-004 | Is Windows the only target OS, or must macOS/Linux be first-class? | Packaging, workers |
| Q-005 | Must deliverables be legally defensible (signed, timestamped)? | C09, C29 |

Each is tracked in RISK_REGISTER.md with an owner and a decision date.

---

## 7. Chatbot requirements (R-016..R-024)

| ID | Requirement | Why |
|---|---|---|
| R-016 | The assistant is an entry point, not a second content engine. Every transformation it starts uses the existing ingestion, evidence, security, orchestration, verification, review and export systems. | One evidence path, one audit path |
| R-017 | If the assistant does not know a feature's state, it says so. It never guesses. | A wrong answer about availability destroys trust |
| R-018 | Every product claim in an assistant answer comes from a retrieved passage or the feature registry. | Model memory is not a source |
| R-019 | Navigation and UI actions come from a closed, versioned registry owned by the product. | A model must not reach arbitrary routes |
| R-020 | The assistant has no approval or export action. Approval stays in the review workspace. | Human approval is not delegable |
| R-021 | A task created in conversation is identical to one created in the composer. | One data model, one gate set |
| R-022 | The assistant asks only for information the task cannot start without, at most two questions before a plan. | Interrogation is a product failure |
| R-023 | No memory tier crosses a project boundary. | Project isolation |
| R-024 | The assistant has two surfaces: a docked panel and a full-page workspace. | Reachable without obstructing the main app |

---

## 8. Performance requirements (R-025..R-030)

| ID | Requirement | Why |
|---|---|---|
| R-025 | No performance number appears in the product or docs without machine, model, version and date. | Numbers without context are marketing |
| R-026 | A benchmark that gains speed by removing a dependency edge or a security check is invalid. | Speed must not buy incorrectness |
| R-027 | A cache key includes every input that can change the result, and no cache entry crosses a project boundary. | Stale or leaked results are worse than slow ones |
| R-028 | A competitive claim in product copy requires a released benchmark report with raw data. | No unproven "fastest" claims |
| R-029 | No document content, prompt text or file name leaves the machine through any observability path. | Privacy applies to metrics too |
| R-030 | No performance threshold may be copied from a vendor claim, blog or competitor. | Thresholds come from our own measurement |

Performance strategy: [PERFORMANCE_ENGINEERING_STRATEGY.md](PERFORMANCE_ENGINEERING_STRATEGY.md).
Acceptance: [PERFORMANCE_ACCEPTANCE_CRITERIA.md](PERFORMANCE_ACCEPTANCE_CRITERIA.md).
