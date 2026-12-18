# DYNAMISM — Architecture Decision Records

| Field | Value |
|---|---|
| Document | ARCHITECTURE_DECISION_RECORDS.md |
| Version | 1.0.0 (Phase 01) |
| Status | Living record |

Format: Context → Decision → Alternatives → Consequences. Status is
`Accepted`, `Proposed`, `Superseded` or `Rejected`.

---

## ADR-001 — Frontend: Next.js with TypeScript

**Status:** Accepted

**Context:** Complex forms, long-lived review screens, server-side rendering not strictly
needed, but a mature ecosystem for accessible components and typed API clients is.

**Decision:** Next.js (App Router) + React + TypeScript, Tailwind for tokens,
Radix-based accessible primitives.

**Alternatives:** SvelteKit (smaller ecosystem, fewer accessible primitives), Vite SPA
(no server routes, more manual wiring), Remix (viable, less familiar).

**Consequences:** SSR is unused initially; the framework is heavier than a pure SPA.
Benefit: typed routes, strong tooling, large component ecosystem.

---

## ADR-002 — Modular monolith, not microservices

**Status:** Accepted

**Context:** A local single-machine product. Latency and operational cost matter more than
independent scaling.

**Decision:** One API process with strict internal modules and typed protocols. Two
processes split out from day one: model gateway and worker.

**Alternatives:** Microservices from day one (operational burden, no benefit on one
machine), single process including inference (crash and VRAM coupling).

**Consequences:** Boundaries are enforced by import lint and code review rather than the
network. Splitting later requires wrapping an existing protocol in an adapter.
**Review trigger:** any module's measured CPU or memory becomes a bottleneck for the API.

---

## ADR-003 — Backend: Python + FastAPI + Pydantic

**Status:** Accepted

**Context:** Local ML tooling (PyMuPDF, faster-whisper, OCR, model clients) is
Python-first. The backend needs strict schemas and async I/O.

**Decision:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic.

**Alternatives:** Node/TypeScript backend (one language, weaker ML ecosystem), Django
(batteries included but heavier, async story weaker), Go (fast but poor ML ecosystem).

**Consequences:** Two languages in the repo. Schemas are generated to JSON Schema for the
web client so types stay in sync.

---

## ADR-004 — Separate Model Gateway process

**Status:** Accepted

**Context:** Inference runtimes are heavy, can crash, and hold VRAM. They also need a
single allow-list.

**Decision:** A separate local process hosts the Model Router and all runtime adapters.
The API talks to it over loopback HTTP with a local token.

**Alternatives:** In-process router (couples crash domains), direct runtime calls from
modules (defeats auditability).

**Consequences:** One more process to supervise. A clear seam for future runtime swaps.
Gateway can restart without killing the app.

**Amended by:** ADR-042. Phase 04 understanding adapters load local ASR, diarization and
vision models in the worker process. Chat and completion inference still goes through the
gateway only.

---

## ADR-005 — Sandboxed worker processes for parsing and rendering

**Status:** Accepted

**Context:** Uploaded files are untrusted; renders can be CPU-heavy or crash.

**Decision:** Parsing and rendering run in worker processes with time and memory limits,
no network, and a read-only blob mount.

**Alternatives:** Threads in the API (a crash kills the app), in-process subprocess per
file (no queue, no fairness).

**Consequences:** Worker startup cost; needs a job table and lease handling.

---

## ADR-006 — SQLite as the system of record

**Status:** Accepted

**Context:** One machine, one user, transactional needs, no admin desire.

**Decision:** SQLite in WAL mode, SQLAlchemy 2, Alembic migrations. FTS5 for lexical
search, `sqlite-vec` for vectors.

**Alternatives:** PostgreSQL (server, backups, port), DuckDB (analytics, not OLTP),
document store (weaker constraints).

**Consequences:** Single-writer limit. Long write transactions must be short. Migrating to
Postgres later requires a repository abstraction and type review.

---

## ADR-007 — Content-addressed filesystem blob store

**Status:** Accepted

**Context:** Files up to 200 MB; dedupe and integrity are valuable.

**Decision:** `blobs/sha256/aa/bb/<hash>` with atomic writes, refcounts and a grace-period
GC.

**Alternatives:** MinIO/S3 (service overhead), SQLite BLOBs (vacuum and memory cost),
plain filenames (no dedupe, collision risk).

**Consequences:** Must manage refcounts and GC carefully. Encryption adds a per-blob
header.

---

## ADR-008 — SQLite job table instead of a message broker

**Status:** Accepted

**Context:** A few job types at modest volume on one machine.

**Decision:** A `job` table with atomic claim, lease timeout, attempts and backoff.

**Alternatives:** Redis + RQ/Celery (extra daemon), in-memory queues (lost on restart).

**Consequences:** Throughput is bounded by SQLite writes. Fine for local use.
**Review trigger:** sustained queue wait above the interactive target.

---

## ADR-009 — Custom deterministic workflow engine, not LangGraph

**Status:** Accepted

**Context:** Security-critical gates, a small state machine, a need to audit every
transition, no desire for framework semantics.

**Decision:** A small explicit state machine (PLAN → ACT → OBSERVE → CRITIQUE → REPAIR →
VERIFY → DECIDE) implemented in the orchestrator module.

**Alternatives:** LangGraph (graph framework, extra dependency, its own checkpoint and
state semantics), Temporal (server), Prefect/Airflow (orchestration for data pipelines).

**Consequences:** We own pause/resume, retries and eventing. That is real work, but it is
work we must control because approval and security gates live in it.

---

## ADR-010 — `sqlite-vec` for embeddings, no vector service

**Status:** Accepted

**Context:** Local corpora are small (thousands to low millions of chunks).

**Decision:** `sqlite-vec` table in the same database.

**Alternatives:** Qdrant (service), pgvector (needs Postgres), FAISS (file-based index, no
transactions with metadata).

**Consequences:** Vector search shares the DB write lock. Acceptable for the expected
scale. **Review trigger:** > ~5M vectors or p95 query > 200 ms.

---

## ADR-011 — Ollama as the first runtime adapter

**Status:** Proposed (needs hardware confirmation)

**Context:** Need a runtime that discovers and manages models, is easy to install, and
works on consumer hardware.

**Decision:** Implement the Ollama adapter first. Keep llama.cpp and vLLM adapters behind
the same interface, implemented when a need is demonstrated.

**Alternatives:** llama.cpp only (more control, more manual model management), vLLM only
(GPU-first, heavier), Transformers in-process (no lifecycle management).

**Consequences:** Ollama becomes a dependency the user must install. The adapter interface
must not leak Ollama specifics. **Not final until benchmarked on the target machine.**

---

## ADR-012 — faster-whisper for ASR, Piper for TTS

**Status:** Proposed

**Context:** Local transcription and speech synthesis with timestamps.

**Decision:** faster-whisper (CTranslate2) for ASR; Piper for TTS. Both behind adapters.

**Alternatives:** whisper.cpp (viable; adapter later), Coqui TTS (heavier, licence check
needed), cloud ASR (forbidden).

**Consequences:** Model downloads are user actions, not automatic. Quality depends on the
model size the hardware can run.

---

## ADR-013 — OCR: PaddleOCR or Tesseract, chosen after a hardware test

**Status:** Proposed

**Context:** Need OCR for images and scanned PDFs; both options are local and licensed
permissively (verify versions).

**Decision:** Benchmark both on representative fixtures; choose one for the first release;
keep the other behind the same adapter.

**Consequences:** Deferred decision is deliberate. The interface exists now.

---

## ADR-014 — Document libraries: PyMuPDF, python-docx, python-pptx, openpyxl, ReportLab

**Status:** Accepted

**Context:** Need reliable local extraction and generation.

**Decision:** These libraries for read/write; LibreOffice headless optional for fidelity.

**Alternatives:** LibreOffice for all conversions (heavy install, better fidelity),
Pandoc (good for text formats, weaker for layout).

**Consequences:** Rendering fidelity for complex DOCX/PPTX is limited; the UI must not
promise pixel-perfect Office output.

---

## ADR-015 — FFmpeg for media processing

**Status:** Accepted

**Context:** Audio/video probing, transcoding, frame extraction.

**Decision:** FFmpeg as an external binary invoked by the worker, with a fixed argument
set and no shell interpolation.

**Consequences:** A packaging dependency per OS. Version pinned and reported in the
environment panel.

---

## ADR-016 — `uv` + `pnpm` + `just`

**Status:** Accepted

**Context:** Two-language monorepo with fast, reproducible installs.

**Decision:** `uv` for Python, `pnpm` for Node, `just` as the task runner.

**Alternatives:** Poetry (slower resolution), npm (slower, looser), Make (poor on Windows).

**Consequences:** Contributors install three tools. `just check` gives one entry point.

---

## ADR-017 — Capability-based routing instead of model names in agents

**Status:** Accepted

**Context:** Models change; agents should not.

**Decision:** Agents request capabilities and constraints. Routing maps capability + tier
to a model. Model IDs never appear in agent manifests.

**Consequences:** Routing mistakes can degrade quality silently; mitigated by probe
results and recorded model trails in every output.

---

## ADR-018 — Evidence is copied, never paraphrased

**Status:** Accepted

**Context:** Paraphrased "evidence" hides drift and makes verification meaningless.

**Decision:** `Evidence.text` is a verbatim span. Model paraphrases are `Claim`s, and
claims must reference evidence.

**Consequences:** More storage. Much stronger verification and citation.

---

## ADR-048 to ADR-052 — Phase 11 review, approval, export and frontend

**ADR-048 — Extend existing review/export tables and add `review_comment`/`download_event`.**
Context: Phase 02 schema already had `deliverable_version`, `review_session`,
`approval_record` and `export_job`, and Phase 09/10 added content versions, artifacts and
security gates. Decision: migration `d7e8f9a0b1c2` adds lineage, change summary and
supersession to `deliverable_version`; approval hash/role/clearance/policy/gates/revocation
fields to `approval_record`; `content_version_id` to `artifact` (backfilled from
`transformation_output`); export fields to `export_job`; and two new tables
`review_comment` and `download_event`. Alternatives: new parallel tables (rejected:
duplicate identity and split review history), storing comments inside version JSON
(rejected: no per-comment resolution/permission audit). Consequences: existing Phase 09
artifacts gain an exact content-version link; older revisions remain readable via
migration downgrade.

**ADR-049 — Regeneration delegates to the existing transformation pipeline under
`review:regenerate`.** Context: reviewers need full or section regeneration without
creating a second generation path or granting reviewers deliverable-write permission.
Decision: add `Action.REVIEW_REGENERATE`, grant it to `REVIEWER` and `CONTRIBUTOR`, and
have `POST /reviews/{version_id}/regenerate` create a real transformation request from the
original task sources/configuration with reviewer comments quoted as data. Consequences:
section scope is request-level, not a byte-identical surgical replacement; reviewers stay
without `DELIVERABLE_WRITE` as Phase 10 tests require.

**ADR-050 — Approval and export are bound to the exact version hash and freshly checked
gate.** Context: Phase 10 left edit/export revalidation open (RSK-062). Decision: approval
records the content hash, role, clearance, policy version and gate snapshots; approval
requires the latest version, `release:approve`, clearance and current complete gate
decisions; export creation and every download re-check the approval hash, decision,
revocation, clearance, evidence-classification drift and fresh security gate. If evidence
classification changed, revocation is committed before returning 409 `APPROVAL_REVOKED`.
Alternatives: trusting the Phase 10 artifact decision at download only (rejected: misses
approval binding/drift); auto-approving AI output (rejected by product rule). Consequences:
changes always require fresh review; direct artifact links remain review copies under
Phase 10 rules.

**ADR-051 — Browser-download export with real rendered artifacts only.** Context: no
media renderers exist for audio/video/subtitle/archive/STIX/SQL/notebook/script formats.
Decision: export jobs include only artifacts rendered for the approved content version;
single-file and ZIP downloads (fixed timestamp, `MANIFEST.json`, `README.txt`) stream from
stored blobs after revalidation; download records `DownloadEvent` and an identifier-only
event. The UI states that browsers choose the download folder and cannot write arbitrary
paths. Alternatives: fake placeholder files for unsupported formats (rejected: false
capability), native shell save dialog (deferred). Consequences: 15 operational formats
from Phase 09 are exportable; deferred formats stay blocked and are not offered.

**ADR-052 — Next.js review workspace consumes review APIs; no frontend workflow logic.**
Context: the prompt requires integrated, functional controls, not decorative UI. Decision:
add `/review` and `/review/[versionId]` client pages plus `review-types.ts` and review
methods in the existing API client; all permission, eligibility, lifecycle and gating
decisions come from the API. Extend Output Library filters/grouping and review links,
Deliverable Console review links, dashboard real output count, help content, shell nav
and notification count. No new frontend dependency/framework. Consequences: typecheck,
Vitest (18 tests) and production build pass; browser visual/E2E verification remains
outstanding (consistent with ADR-041).

---

## ADR-019 — Project licence: undecided

**Status:** Proposed (open)

**Context:** Distribution model and dependency licences are unresolved.

**Decision:** Do not publish or distribute until the licence is chosen and all dependency
licences are reviewed (model weights especially).

**Consequences:** Blocks Phase 12 packaging decisions for external distribution.

---

## ADR-020 — Single-user identity for Phases 02–11

**Status:** Accepted (revisit in Phase 12)

**Context:** Multi-user adds authentication, tenancy and concurrency before the product
has a working pipeline.

**Decision:** One local account with a passphrase-backed session. The data model already
carries `user`, `role` and `permission` so multi-user is a feature, not a rewrite.

**Consequences:** Role and clearance behaviour is exercised in tests with synthetic
principals. The UI must not imply that role separation protects against the local OS user.

---

## ADR index

| ADR | Title | Status |
|---|---|---|
| 001 | Next.js frontend | Accepted |
| 002 | Modular monolith | Accepted |
| 003 | Python/FastAPI backend | Accepted |
| 004 | Separate Model Gateway | Accepted |
| 005 | Sandboxed workers | Accepted |
| 006 | SQLite system of record | Accepted |
| 007 | Content-addressed blobs | Accepted |
| 008 | SQLite job table | Accepted |
| 009 | Custom workflow engine | Accepted |
| 010 | sqlite-vec | Accepted |
| 011 | Ollama first | Proposed |
| 012 | faster-whisper + Piper | Proposed |
| 013 | OCR choice | Proposed |
| 014 | Document libraries | Accepted |
| 015 | FFmpeg | Accepted |
| 016 | uv + pnpm + just | Accepted |
| 017 | Capability routing | Accepted |
| 018 | Verbatim evidence | Accepted |
| 019 | Licence undecided | Proposed |
| 020 | Single-user identity | Accepted |
| 021 | Keep the custom workflow engine; borrow four framework patterns | Accepted |
| 022 | Docling as the extraction normaliser | Accepted |
| 023 | sqlite-vec in the CES file, BM25 always present | Accepted |
| 024 | Ollama first, llama.cpp second; vLLM and TGI rejected | Accepted |
| 025 | Untrusted-content marking and tool-free reading contexts | Accepted |
| 026 | Skill quarantine before any external skill runs | Accepted |
| 027 | Research Intelligence as a separate, proposal-only process | Proposed (future) |
| 028 | Assistant as a module in `apps/api`, not a service or chat platform | Accepted |
| 029 | Closed navigation and action registry, no generated code | Accepted |
| 030 | Hybrid retrieval on SQLite for product knowledge | Accepted |
| 031 | Assistant gets no approval or export capability | Accepted |
| 032 | SSE for chat streaming, no WebSocket | Accepted |
| 033 | Stage-level performance metrics, local and content-free | Accepted |
| 034 | Phase 02 tooling: `venv` + pip + npm, not `uv` + `pnpm` + `just` | Accepted, deviation |
| 035 | SQLite-friendly primary keys for append-only tables | Accepted |
| 036 | Migrations run automatically at API and worker startup | Accepted |
| 037 | No encryption at rest in Phase 02 | Accepted, risk recorded |
| 038 | SSE delivered by tailing the durable event table | Accepted |
| 039 | Stage metrics buffered outside job transactions | Accepted |
| 040 | Assistant ships with a labelled deterministic mock provider | Accepted |
| 041 | API end-to-end and component tests, no browser E2E suite yet | Accepted, deferred |

---

## ADR-021 to ADR-027 (added after the research workstream)

**ADR-021 — Keep the custom workflow engine.** Context: LangGraph, CrewAI, Haystack,
PydanticAI and the OpenAI Agents SDK were compared. Decision: keep the engine from ADR-009
and adopt four patterns (checkpoint before side effects, explicit interrupt and resume,
typed tool contracts, idempotent steps). Alternatives: adopt LangGraph for durability;
adopt PydanticAI for typed agents. Consequences: more code to write, but approval logic
stays inspectable and the dependency tree stays small. Evidence: AutoGen is archived `[V]`,
Semantic Kernel names a successor `[V]`, LlamaIndex documents at-least-once resume `[V]`.
Revisit if a framework ships approval bound to an artefact hash.

**ADR-022 — Docling as extraction normaliser.** MIT `[V]`, offline, structure and page
provenance. Alternatives: MinerU (licence conditions), Marker (licence conflict), own
parser (months). Rollback: capability interface.

**ADR-023 — sqlite-vec plus BM25.** One file, no service, deterministic fallback.
Alternatives: FAISS, Qdrant. Risk: pre-1.0 API, brute-force search. Mitigation: pin,
rebuildable vectors, measured limits.

**ADR-024 — Runtime order.** Ollama first, llama.cpp second. vLLM and TGI rejected for no
native Windows support; TGI is archived. Consequence: throughput is lower than a GPU
server, which is acceptable for one user.

**ADR-025 — Injection posture.** Mark untrusted content, run reading steps without tools,
require approval for side effects. Not adopted: CaMeL full capability tracking (utility
cost), StruQ/SecAlign (need fine-tuning). The product does not claim injection is solved.

**ADR-026 — Skill quarantine.** No external skill runs before source inspection, scanning,
licence check, permission diff, sandbox test and named approval. Consequence: slower
intake, which is intended.

**ADR-027 — Research Intelligence is separate and proposal-only.** No write access to the
product database, no ability to install or execute. Status: Proposed; not in Phases 02–12.

---

## ADR-028 to ADR-033 (added after the chatbot and performance workstream)

**ADR-028 — Assistant as a module, not a platform.** Context: complete chat products
(Open WebUI, LibreChat, Dify, AnythingLLM, RAGFlow) were compared with component
libraries and with a bespoke module. Decision: build the assistant as a module inside
`apps/api`, with a thin Next.js surface. Alternatives: embed Dify (licence forbids
multi-tenant use without permission), embed Open WebUI (application, not a component;
branding clause since v0.6.6), embed LibreChat (large Node app, no component API).
Consequences: we own the UI and the retrieval, which is more work but keeps one data
model, one policy path and one audit trail. Revisit if a headless component library
reaches parity with our policy requirements.

**ADR-029 — Closed navigation and action registry.** Context: the assistant must navigate
and act without becoming an arbitrary-route or code-execution surface. Decision: routes
and actions live in versioned YAML, validated at build; the model selects from at most
five candidates per turn; every `MUTATE` action needs a confirmation token bound to the
argument hash. Alternatives: a generic `navigate(path)` tool (rejected: arbitrary path
access), generated JavaScript or SQL (rejected: unbounded effect, no review surface),
MCP servers (rejected here: third-party tool definitions are untrusted and the protocol
does not enforce authorisation). Consequences: new pages need a registry entry or the
build fails; that cost is the point.

**ADR-030 — Hybrid retrieval on SQLite for product knowledge.** Context: the assistant
needs product knowledge that stays in sync and works with no embedding model. Decision:
FTS5 BM25 plus `sqlite-vec`, fused with RRF, optional rerank only if measured. This
extends ADR-023 from user content to product content. Alternatives: a second vector
service (rejected: operational cost), fine-tuning (rejected: stale on first change, no
citations). Consequences: the index is disposable and rebuildable; retrieval quality must
be measured on our own question set.

**ADR-031 — The assistant has no approval or export capability.** Context: a conversational
interface creates pressure to "just approve it". Decision: the assistant can prepare,
start and explain, never approve, release or reclassify. Alternatives: delegated approval
with confirmation (rejected: approval is not delegable, R-009 and R-020). Consequences: a
user who asks the assistant to approve is redirected to review; this is a feature.

**ADR-032 — SSE for chat streaming.** Context: tokens and progress events flow one way.
Decision: SSE with `Last-Event-ID` replay, 15 s heartbeat, `X-Accel-Buffering: no`.
Alternatives: WebSocket (bidirectional, but no auto-reconnect and no backpressure), polling
(wasteful and slow). Consequences: one-way only; a future voice mode may need a second
channel.

**ADR-033 — Stage-level performance metrics, local and content-free.** Context: speed
cannot be improved or defended without measurement, and telemetry is forbidden. Decision:
stage, router, scheduler and cache metrics in local tables with bounded retention, plus a
read-only dashboard. Alternatives: external APM (violates R-013 and R-029), log scraping
(brittle, leaks risk). Consequences: we build our own dashboard; overhead must stay under
2 % and is itself tested.

---

## Phase 02 implementation decisions

**ADR-034 — Phase 02 tooling: `venv` + pip + npm, not `uv` + `pnpm` + `just`.**
Context: ADR-016 selected `uv`, `pnpm` and `just`. Environment discovery found none of
them installed, and Python 3.12.10 with pip and npm 11 already work. Decision: create the
environment with `python -m venv`, pin dependencies in `requirements*.txt`, use npm with a
committed `package-lock.json`, and provide PowerShell and Bash scripts instead of `just`.
Alternatives: install the ADR-016 tools anyway (rejected for Phase 02: an extra install
step with no measured benefit yet; `uv` can replace pip later without code changes).
Consequences: setup is one extra command per language, and the lockfile is npm's rather
than pnpm's. Revisit when install time or dependency resolution becomes a measured
problem. This is a documented deviation, not a silent change.

**ADR-035 — SQLite-friendly primary keys for append-only tables.** Context: `audit_event`
and `event_record` need a monotonic sequence for replay and chain ordering. SQLite cannot
autoincrement a composite primary key. Decision: make the integer `seq` the physical
primary key and keep the prefixed ULID in a unique `id` column. Alternatives: a separate
sequence table (extra write), ULID ordering only (breaks replay cursors). Consequences:
`seq` is internal and stable; `id` remains the public identifier.

**ADR-036 — Migrations run automatically at API and worker startup.** Context: a local
single-user product must not fail because someone forgot a command. Decision: `upgrade
head` runs in `create_app` and in the worker before any request or job, and the scripts
still expose explicit upgrade and downgrade. Alternatives: manual-only migrations
(rejected: a stale database must not produce confusing runtime errors), `create_all` in
production (rejected: no upgrade path). Consequences: startup takes slightly longer; a
broken migration stops the process, which is the correct failure.

**ADR-037 — No encryption at rest in Phase 02.** Context: SQLite is stored as plain bytes;
encryption adds a key-management decision (Q-010, Q-049) that Phase 01 left open.
Decision: do not implement encryption now; document the gap, refuse to claim it, and keep
secrets out of the database. Alternatives: SQLCipher immediately (rejected: build and
licence complexity before a decision), OS-level disk encryption (recommended to the user,
not something the app controls). Consequences: a stolen disk exposes workspace data. This
is recorded as a high-severity risk for the release phase.

**ADR-038 — SSE delivered by tailing the durable event table.** Context: progress must
survive a page refresh and a worker in another process, without a broker. Decision: write
events to `event_record` in the same transaction as the state change, and tail the table by
`seq` for SSE. Alternatives: in-memory pub/sub (rejected: lost on restart, no cross-process
delivery), Redis (rejected: ADR-008), polling from the client (rejected: wasteful and
slower). Consequences: a small polling cost per open stream (0.4 s) and a durable log that
needs retention work later.

**ADR-039 — Stage metrics buffered outside job transactions.** Context: writing a metric
from a second connection while the worker holds a write transaction deadlocks SQLite
(observed during Phase 02 testing as `database is locked`). Decision: buffer stage metrics
in a context variable during a handler and flush after commit; request metrics are written
after the response is produced. Alternatives: one shared session (violates the "metrics
never join a task transaction" invariant), dropping metrics (loses the measurement).
Consequences: a crashed process can lose the last few buffered metrics. That is acceptable:
metrics are diagnostic, not accounting.

**ADR-040 — The assistant ships with a labelled deterministic mock provider.** Context:
Phase 02 must prove conversation persistence and streaming without a model. Decision: one
provider, `mock`, deterministic, prefixed `[MOCK PROVIDER]`, `is_mock: true` in the API,
an amber banner in the UI, and no model registered. Alternatives: a template "AI" answer
without a label (rejected: dishonest), wiring a cloud API (forbidden), blocking the shell
until Phase 06 (rejected: loses the integration proof). Consequences: the assistant is
useful only for testing and navigation examples until Phase 06.

**ADR-042 — Phase 04 understanding adapters load their models in-process.** Context:
Phase 04 needs real local speech-to-text, speaker diarization and vision-language
interpretation. ADR-004 routes *generative* inference through the gateway, but the gateway
in Phase 02 has no vision or audio path and Phase 06 owns its runtime adapters. Decision:
the understanding adapters load local models directly in the worker process (faster-whisper,
sherpa-onnx, Moondream 2 through PyTorch and Transformers), keep them cached per process,
and stay offline. No adapter may make a network call. The gateway remains the only path for
chat and completion models. The security test that blocks runtime imports outside the
gateway now exempts `services/understanding/` and still fails for every other module.
Alternatives: extend the gateway now with vision and audio protocols (rejected: it
duplicates Phase 06's router before its design is settled and doubles the deployment
surface), a separate understanding service (rejected: a new process with no measured
benefit at this scale). Consequences: a model crash can take down one worker job, not the
API (jobs fail and retry); worker memory grows by the size of the loaded models; Phase 06
should adopt these adapters behind its router rather than rewrite them.

**ADR-041 — API end-to-end and component tests, no browser E2E suite yet.** Context: the
brief asks for end-to-end tests. A browser suite needs a Playwright install and browser
binaries, adding a large download to a phase that already installs Next.js. Decision:
ship an HTTP end-to-end journey (project → upload → task → worker → events → metrics →
assistant) plus React component and API-client tests; record the browser suite as deferred
and verify the UI manually in this phase. Alternatives: install Playwright now (deferred,
not rejected). Consequences: a UI regression that only a browser can catch is not caught
automatically yet. Phase 03 should add Playwright before the ingestion UI grows.

**ADR-044 — One gateway process owns local inference; models are declared in YAML and
availability is never inferred from the file.** Context: Phase 06 must let every module ask
for a capability while keeping the machine's 8 GB VRAM safe and the inference path local.
Decision: the Phase 02 gateway becomes the only process that opens a model runtime. It
loads `models/registry.yaml`, checks `enabled`, `licence_review` and actual installation in
the runtime on every request, and refuses anything else. Ollama is the only installed
adapter; a Transformers adapter serves local model directories in-process; a mock adapter
exists for tests and is refused unless `DYNAMISM_ALLOW_MOCK_ADAPTER=1`. Concurrency is one
request with a bounded priority queue. Enable/disable is stored in a state file beside the
data directory, so a reviewed registry is not rewritten by the UI. Alternatives: calling
Ollama directly from each module (rejected: no single allow-list, no queue, no consistent
provenance), a database-backed registry (rejected: the YAML is reviewable in a diff and the
gateway has no database), installing llama.cpp as well (rejected: no requirement that Ollama
cannot meet on this hardware), routing through a hosted API (rejected: ADR-005).
Consequences: one process must run for inference; the API reports `MODEL_UNAVAILABLE` when
it does not; a new model requires a registry entry and an `ollama pull`, never an automatic
download. Measured latency and throughput are in `PHASE_06_IMPLEMENTATION_REPORT.md` §8.

**ADR-043 — CES lives in the existing SQLite database, with an append-only revision table
and a database trigger on evidence spans.** Context: Phase 05 must store located evidence,
claims, links, contradictions and history without a second storage engine, and must keep
quoted spans from being rewritten. Decision: 12 tables in the existing database, one row per
CES object, `ces_revision` for change history, `ces_snapshot` per build, and a SQLite
`BEFORE UPDATE OF text, text_hash, source_id, observation_id, segment_id` trigger that
aborts a rewrite of a span. Corrections and claim edits create new rows. Verification
status and lifecycle stay mutable columns so a review is a state change, not a new record.
Alternatives: a graph database (rejected: ADR-010, traversal depth is two), a separate
evidence database file (rejected: cross-file transactions, no measured need), a full
immutable-table trigger like the Phase 01 sketch (rejected: it would block the review
lifecycle the same spec requires), event sourcing every CES row (rejected: duplicates the
revision log without a consumer). Consequences: CES writes serialise with ingestion writes
on SQLite; measured build cost is linear (about 3.5 ms per observation) and p95 reads stay
under 5 ms at 1,000 evidence records.

**ADR-045 — Phase 07 uses a small native agent/skills runtime on existing dependencies,
closed read-only tools and one execution table.** Context: Phase 07 must run versioned
specialist agents with reusable skills, backend permissions, CES context, Model Router
inference, records, cancellation and UI, without adding a framework or cloud path.
Decision: (1) YAML manifests under `agents/` and `skills/` are authoritative and validated
by strict Pydantic models plus the existing JSON-schema validator; enable state is a file
beside the data directory. (2) One runtime executes one agent for one task synchronously;
skills are in-process handlers with a closed, read-only tool registry (`evidence.list`,
`claims.list`). No shell, filesystem or network tool exists. (3) Model-assisted skills
request a declared capability from the Phase 06 `InferenceRouter`, validate strict JSON,
repair once, validate citations deterministically and label mock metadata. (4) External
skills are quarantined because no sandbox exists. (5) One SQLite table `agent_execution`
via Alembic migration stores metadata, output and hashes, not prompts or source copies.
(6) The UI and chat use the same API/runtime; chat execution requires an explicit user
choice and `agent:run`. Alternatives considered: adopting LangGraph/PydanticAI/CrewAI or
another framework (rejected: new dependency tree, second control plane, no need for a
general multi-agent graph in Phase 07; patterns only — see AGENT_FRAMEWORK_COMPARISON),
reusing unused legacy `Agent`/`Skill` tables (rejected: no contract, would couple new
schema to placeholders), an unrestricted plugin/tool runner (rejected: security boundary),
a queue/job table (rejected: no Phase 07 requirement for asynchronous agent jobs;
`QUEUED` is reserved). Consequences: single-agent execution is synchronous in the request;
Phase 08 owns orchestration/queues; external skills need a future sandbox; model output
is strict JSON; benchmark live p50 was 18.9 s for a 4.6k-char prompt on the installed 4B
local model. Details: `PHASE_07_IMPLEMENTATION_REPORT.md`.

**ADR-046 — Phase 08 orchestrates existing agents through a validated plan and DAG executor
without a new framework.** Context: Phase 08 must run multi-agent workflows with parallel
branches, retries, cancellation, approval, progress and restart recovery using the existing
Phase 07 runtime and SQLite, with no new dependency or cloud path. Decision: (1) Workflow
contracts, graph checks, planner, executor and aggregator stay native in
`services/orchestration/`; each task executes one registered agent with its own idempotency
key. (2) A model plan is untrusted input and is validated deterministically against the
registry before any task row exists; unsupported requests fail closed. (3) Workflows and
tasks persist in new SQLite tables behind migration `e5f2a3b4c6d7`; checkpoints and events
store identifiers and hashes only. (4) Parallel task threads coordinate writes through one
process-wide SQLite write lock held from first write to commit; Python locks such as the
audit hash-chain lock are always taken after that write lock, which removes the lock-order
deadlock observed in the benchmark. (5) Startup runs `recover_running_workflows()` so an
interrupted process resumes with completed tasks preserved and interrupted tasks reset.
Alternatives considered: LangGraph/CrewAI or a task queue service (rejected: new dependency
and second control plane; local single-user SQLite), one global BEGIN IMMEDIATE for every
transaction (rejected: turns read-only requests and SSE sessions into lock holders and
blocked health checks in tests). Consequences: parallel workers serialize only their short
write sections and model calls overlap freely; multi-process writers still rely on SQLite
`busy_timeout`. Details: `PHASE_08_IMPLEMENTATION_REPORT.md`.

**ADR-047 — Phase 09 generates content with one agent and renders files with a closed renderer registry on existing dependencies.** Context: Phase 09 must turn task sources into 170 catalogue deliverables without 170 workflows, without cloud services and without new libraries. Decision: (1) The catalogue is generated from `DELIVERABLE_CATALOGUE_SPECIFICATION.md` §5 into 170 YAML definitions and JSON schemas; capability state is computed from real renderers, so 49 definitions are `PRODUCTION_READY`, 100 are `DEFINED` (not selectable) and 21 are `BLOCKED` (audio, video, subtitle, archive, STIX, SQL, notebook and script formats deferred to Phase 11). (2) One registered agent, `content.deliverable_generation`, produces structured content only; the backend builds the generation instruction from the definition and the requested configuration. (3) Rendering is a pure content-to-bytes step in `services/deliverables/renderers.py`. PDF is written by a small standard-library writer because no new dependency was allowed; other formats use libraries already installed for Phase 03/04 (pypdf, python-docx, python-pptx, openpyxl, Pillow). (4) Each transformation request creates one Phase 08 workflow task per deliverable through the existing orchestrator; requests with more than three deliverables wait for human approval. Content validation, rendering and artefact validation run after the workflow finishes, and each output is isolated so one failure never removes another output. (5) Only `en` is operational in this phase because deterministic validation cannot yet prove another language. Alternatives considered: generic template substitution without a model (rejected: no audience adaptation or evidence-based composition), model-chosen file formats (rejected: no deterministic validation, prompt-driven costs), adding ReportLab/WeasyPrint (rejected: new dependency for a format that the standard library can write correctly). Consequences: audio, video, SRT/VTT, archive, STIX, SQL, notebook and script deliverables stay unavailable until Phase 11; generated files are not approved or exported. Details: `PHASE_09_IMPLEMENTATION_REPORT.md`.
