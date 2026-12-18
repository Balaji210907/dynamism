# DYNAMISM — System Architecture

| Field | Value |
|---|---|
| Document | SYSTEM_ARCHITECTURE.md |
| Version | 1.0.0 (Phase 01) |
| Status | Specified — no implementation exists |

---

## 1. Architectural stance

DYNAMISM is a **modular monolith** with hard internal boundaries, deployed on one machine.

| Decision | Rationale | ADR |
|---|---|---|
| One backend process (`apps/api`) with service modules | A local, single-user product does not need network hops between its own parts. Boundaries are enforced by code review, import lint and typed interfaces, not by sockets. | ADR-002 |
| Separate **Model Gateway** process | Inference runtimes are heavy, can crash, and hold VRAM. Isolating them keeps the API responsive and makes the router the only holder of runtime credentials. | ADR-004 |
| Separate **worker** process for parsing and rendering | Untrusted files and heavy renders must not share a process with the API. Limits are set per worker. | ADR-005 |
| Next.js frontend, FastAPI backend | Best-supported local dev loop for each; both type-check strictly. | ADR-001, ADR-003 |
| SQLite as the system of record | Zero administration, transactional, good enough for one machine and one user. Postgres is a later option behind a repository layer. | ADR-006 |
| Filesystem blob store, content-addressed | Large files do not belong in SQLite. Content addressing gives dedupe and integrity for free. | ADR-007 |
| No message broker in Phases 02–07 | A SQLite-backed job table with an in-process dispatcher is sufficient and observable. | ADR-008 |
| Custom workflow engine | The state machine is small, security-critical and must be deterministic. A graph framework adds its own semantics we would have to fight. | ADR-009 |

---

## 2. Context view

```mermaid
flowchart LR
    U["User (browser)"] -->|"HTTPS localhost:3000"| WEB["Web app<br/>Next.js + TypeScript"]
    WEB -->|"JSON over HTTP<br/>127.0.0.1:8000"| API["API<br/>FastAPI"]
    API -->|"internal HTTP<br/>127.0.0.1:8100"| GW["Model Gateway<br/>Model Router"]
    GW --> R1["Ollama runtime"]
    GW --> R2["llama.cpp server"]
    GW --> R3["faster-whisper / Piper sidecar"]
    API --> DB[("SQLite")]
    API --> FS[("Local blob store<br/>filesystem")]
    API --> WK["Worker pool<br/>parse / render / verify"]
    API -->|"egress only when user requests URL fetch"| NET["Internet"]
    subgraph LOCAL["User's machine - no content leaves this boundary"]
        WEB
        API
        GW
        R1
        R2
        R3
        DB
        FS
        WK
    end
```

**Boundary rule:** the only outbound network path is the URL fetcher, and it is
user-initiated, policy-checked and logged. Inference never leaves the machine.

---

## 3. Container view (internal modules of `apps/api`)

```mermaid
flowchart TB
    subgraph API["apps/api (FastAPI)"]
        ROUTES["HTTP routes<br/>/tasks /projects /sources /deliverables<br/>/review /export /models /skills /settings"]
        AUTH["Identity and policy<br/>core/policies"]
        ING["ingestion<br/>URL fetch, upload, normalise"]
        PARSE["parsing<br/>format extractors"]
        EV["evidence<br/>CES builder"]
        SEC["security<br/>classification, redaction, scanning"]
        ORCH["orchestration<br/>workflow engine"]
        AGT["agents<br/>runtime + registry"]
        SKL["skills<br/>registry + resolver"]
        VER["verification<br/>evidence, contradictions, quality"]
        REV["review<br/>versions, comments, approval"]
        EXP["export<br/>renderers, packaging, integrity"]
        AUD["audit<br/>append-only event log"]
        REPO["repository layer<br/>SQLAlchemy + Alembic"]
    end
    ROUTES --> AUTH
    ROUTES --> ING
    ROUTES --> ORCH
    ROUTES --> REV
    ROUTES --> EXP
    ING --> PARSE
    PARSE --> EV
    EV --> SEC
    ORCH --> AGT
    ORCH --> SKL
    ORCH --> VER
    AGT --> GW["Model Gateway"]
    SKL --> GW
    VER --> GW
    EV --> REPO
    REV --> REPO
    EXP --> REPO
    ROUTES --> AUD
    REPO --> DB[("SQLite")]
    ING --> FS[("blob store")]
    EXP --> FS
```

Each module is a Python package with:

- `api.py` — the only public surface (typed request/response models).
- `domain.py` — pure logic, no I/O.
- `store.py` — persistence, only through the repository layer.
- `tests/` — unit and contract tests.

**Import rules (enforced by `ruff`/`import-linter` in CI):**

1. `domain.py` may not import `store.py`, FastAPI, or any runtime client.
2. Nothing except `services/model_gateway/client.py` may import a model runtime library.
3. No module may import another module's `domain.py` internals; use `api.py`.
4. `security` may be imported by everyone; it may not import `orchestration`.

---

## 4. End-to-end task flow

```mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant W as Web
    participant A as API
    participant I as Ingestion
    participant P as Parser worker
    participant E as Evidence
    participant S as Security
    participant O as Orchestrator
    participant R as Model Router
    participant V as Verification
    participant H as Human reviewer

    U->>W: Build task (URLs, files, prompt, audience, deliverables)
    W->>A: POST /tasks
    A->>A: persist Task + TaskInputs, audit task.created
    A-->>W: 201 task_id, status QUEUED
    A->>I: schedule ingestion
    I->>I: validate URL / file, SSRF and type checks
    I->>P: parse each source
    P-->>I: ExtractedDocument blocks
    I->>E: build CES (claims, entities, numbers, dates)
    E->>R: extraction calls via router
    E->>S: classify evidence, scan for PII and secrets
    S-->>E: labels + findings
    A-->>W: event evidence.created
    A->>O: start workflow with plan
    O->>R: agent and skill inference
    R-->>O: results with model metadata
    O->>V: verify evidence, contradictions, quality
    V-->>O: verification report
    O->>A: create DeliverableVersions in AWAITING_HUMAN_REVIEW
    A-->>W: event review.required
    H->>W: open review, inspect evidence, edit, approve
    W->>A: POST /deliverables/{id}/approve
    A->>S: re-run release checks on the exact version
    S-->>A: pass
    A-->>W: status EXPORT_READY
    U->>W: download
    W->>A: GET /exports/{job}/file
    A->>A: integrity check, audit download.completed
```

Key properties:

- Ingestion is resumable and per-source. One bad source does not fail the task.
- Evidence is built before any content agent runs. Content agents read filtered evidence.
- Verification runs before review, and release checks run again at approval time. A
  version approved yesterday with different content is not approved today.
- Every transition writes an audit event in the same database transaction.

---

## 5. Multi-agent orchestration view

```mermaid
flowchart LR
    START(["workflow.start"]) --> PLAN["PLAN<br/>deterministic planner<br/>+ model-assisted outline"]
    PLAN --> ACT["ACT<br/>execute step DAG<br/>(parallel where independent)"]
    ACT --> OBS["OBSERVE<br/>collect results, schema-validate"]
    OBS --> CRIT["CRITIQUE<br/>quality and consistency agents"]
    CRIT -->|"issues found"| REPAIR["REPAIR<br/>targeted regeneration<br/>max 2 rounds"]
    REPAIR --> OBS
    CRIT -->|"acceptable"| VERIFY["VERIFY<br/>evidence, contradictions,<br/>privacy, release checks"]
    VERIFY -->|"hard failure"| FAIL(["FAILED / QUARANTINED"])
    VERIFY -->|"pass or soft issues"| GATE{"Deterministic<br/>gate"}
    GATE -->|"security fail"| QUAR["SECURITY_QUARANTINED"]
    GATE -->|"needs human"| REVIEW(["AWAITING_HUMAN_REVIEW"])
    REVIEW -->|"edit / regenerate"| ACT
    REVIEW -->|"approve"| APPROVED(["APPROVED"])
    REVIEW -->|"reject"| REJECTED(["REJECTED"])
```

Rules:

- The planner is **deterministic first**: a rule-based plan from the deliverable
  definition, skills and sources. A model may propose a plan, but the planner validates
  it against schemas and permissions before execution.
- `GATE` is code, not a model. It evaluates policy objects and returns a decision.
- `REPAIR` is bounded. After the limit, the workflow goes to review with known defects
  listed, never to silent success.
- Only a human action can produce `APPROVED`.

---

## 6. Canonical Evidence State in the system

```mermaid
flowchart TB
    RAW["Sources<br/>src_ + versions"] --> EXTRACT["ExtractedDocument<br/>blocks with locations"]
    EXTRACT --> CLAIMS["Claim candidates"]
    EXTRACT --> ENT["Entities, numbers, dates"]
    CLAIMS --> PERSIST["CLAIM + EVIDENCE<br/>with EvidenceRef"]
    ENT --> PERSIST
    PERSIST --> CES[("Canonical Evidence State<br/>protected objects")]
    CES --> FILTER["Disclosure filter<br/>per audience + clearance"]
    FILTER --> AGENTCTX["Agent context bundle<br/>minimum necessary evidence"]
    AGENTCTX --> OUTPUT["Deliverable content<br/>claim-linked"]
    OUTPUT --> CHECK["Verification<br/>does each claim resolve?"]
    CHECK --> CES
```

CES is the single source of factual truth in the system. Deliverables reference CES
nodes; they never copy text and call it fact. See EVIDENCE_AND_DATA_MODEL.md.

---

## 7. Deployment architecture

### 7.1 Local development and single-node production

```mermaid
flowchart TB
    subgraph HOST["One machine"]
        subgraph P1["Process: dynamism-web (node)"]
            W["Next.js server, 127.0.0.1:3000"]
        end
        subgraph P2["Process: dynamism-api (uvicorn)"]
            A["FastAPI, 127.0.0.1:8000"]
        end
        subgraph P3["Process: dynamism-worker (python)"]
            WK["parse/render/verify jobs"]
        end
        subgraph P4["Process: dynamism-gateway (python)"]
            G["Model Router control plane, 127.0.0.1:8100"]
        end
        subgraph P5["Process: ollama"]
            O["Ollama runtime, 127.0.0.1:11434"]
        end
        D[("data/<br/>dynamism.db<br/>blobs/")]
        P2 --> D
        P3 --> D
        P4 --> D
        G --> O
        A --> G
        W --> A
    end
```

| Concern | Phase 02–11 approach | Later option |
|---|---|---|
| Process supervision | `dynamism dev` / `dynamism start` launcher that starts and stops the four processes and watches health | systemd / Windows Service / desktop app shell |
| Ports | Loopback only, configurable in `config.toml` | unchanged |
| Data root | `%LOCALAPPDATA%/Dynamism` (Windows), `~/.local/share/dynamism` (Linux), `~/Library/Application Support/Dynamism` (macOS) | unchanged |
| Secrets at rest | OS keychain via `keyring`, or a passphrase-derived AEAD key | TPM/DPAPI-specific wrapping |
| Backup | Copy of `dynamism.db` plus `blobs/` while the app is stopped, or online backup API | encrypted snapshot |

### 7.2 How modules become services later

Each service package already has a typed `api.py`. To split one out:

1. Wrap `api.py` in a thin HTTP/gRPC adapter (no domain change).
2. Replace in-process calls with a client that has the same typed interface.
3. Move the job table rows for that service to its queue.
4. Only split a module when a measured reason exists (VRAM, crash isolation, scale).

Parsing, rendering and inference are split from day one for crash and resource isolation.
Ingestion, evidence, security, verification, review and export stay in-process until a
measurement says otherwise. This is recorded as ADR-002 with a review trigger.

---

## 8. Cross-cutting architecture

### 8.1 Identity and policy

- One `PolicyEnforcer` object, constructed per request, that answers
  `can(principal, action, resource) -> Decision`.
- Every route calls `enforce()` before touching a resource. A route-census test asserts
  every mutating and every classified-resource route calls it.
- Audience selection is a **request parameter**, never a permission. Permissions come from
  the principal and the resource classification.

### 8.2 Transactional audit

`AuditEvent` rows are written through `audit.record(...)` inside the same SQLAlchemy
session as the mutation. The app database role has `INSERT` and `SELECT` on the audit
table only. A startup check asserts the grants.

### 8.3 Error model

All API errors use RFC 9457 problem details plus a DYNAMISM `code` field from a closed
enumeration (`SSRF_BLOCKED`, `EXTRACTION_UNSUPPORTED`, `CAPABILITY_UNAVAILABLE`,
`NOT_APPROVED`, `BLOCKED_BY_SECURITY`, …). Error bodies never contain source text.

### 8.4 Observability

- Structured JSON logs to `data/logs/`, rotated, local only.
- Log fields are allow-listed. Content fields are hashed or omitted. A test asserts that
  a known canary string in a source does not appear in any log line.
- Metrics are counters and histograms written to a local table and shown in the UI.

### 8.5 Configuration

`config.toml` plus environment variables with a `DYNAMISM_` prefix. Validated at startup
by a Pydantic settings model; an invalid config refuses to boot.

---

## 9. Technology choices (summary; full evaluation in ADRs)

| Layer | Choice | Rejected | ADR |
|---|---|---|---|
| Frontend | Next.js (App Router) + TypeScript + React, Tailwind, Radix-based primitives | SvelteKit (smaller ecosystem for complex forms), plain Vite SPA (no server routes) | ADR-001 |
| Backend | Python 3.12 + FastAPI + Pydantic v2 | Node backend (weaker local ML ecosystem), Django (heavier than needed) | ADR-003 |
| Database | SQLite via SQLAlchemy 2 + Alembic | PostgreSQL (operational cost on one machine), DuckDB (OLAP, not OLTP) | ADR-006 |
| Vectors | `sqlite-vec` extension | Qdrant (extra service), pgvector (needs Postgres) | ADR-010 |
| Blobs | Content-addressed filesystem store | MinIO (S3 server for one machine), embedding in SQLite (size, vacuum cost) | ADR-007 |
| Jobs | SQLite job table + worker processes | Redis + Celery/RQ (extra service), in-memory only (no restart safety) | ADR-008 |
| Inference | Ollama as primary runtime; llama.cpp server and vLLM adapters | Direct `transformers` loading (no model lifecycle management), cloud APIs (forbidden) | ADR-004, ADR-011 |
| ASR/TTS | faster-whisper, Piper | cloud ASR (forbidden), `whisper.cpp` (viable alternative, adapter later) | ADR-012 |
| OCR | PaddleOCR or Tesseract, chosen after hardware test | cloud OCR (forbidden) | ADR-013 |
| Documents | PyMuPDF, python-docx, python-pptx, openpyxl, pandas, reportlab | LibreOffice headless (heavy, but kept as optional renderer) | ADR-014 |
| Media | FFmpeg | — | ADR-015 |
| Orchestration | Custom deterministic engine | LangGraph (framework semantics, extra dependency, harder to audit), Temporal (server) | ADR-009 |
| Monorepo tooling | `uv` (Python) + `pnpm` (Node) + `just` task runner | Poetry, npm, Make | ADR-016 |

No choice here is final where hardware is unknown. Model families are **not** selected in
Phase 01; see HARDWARE_DISCOVERY_CHECKLIST.md.

---

## 10. Repository structure (proposed, created progressively)

```text
dynamism/
├── apps/
│   ├── web/                      # Next.js app
│   │   ├── app/                  # routes: (workspace), (library), (settings)
│   │   ├── components/           # design-system components
│   │   ├── lib/                  # API client, types generated from OpenAPI
│   │   └── tests/
│   └── api/
│       ├── dynamism/
│       │   ├── main.py
│       │   ├── routes/
│       │   ├── services/         # ingestion, parsing, evidence, security, ...
│       │   ├── core/             # schemas, policies, provenance, ids, config
│       │   └── db/               # models, migrations, repository
│       └── tests/
├── services/
│   └── model_gateway/            # separate process, router implementation
├── workers/                      # parser, renderer, verifier entrypoints
├── agents/                       # manifests + implementations, one folder per agent
├── skills/                       # manifests + implementations, one folder per skill
├── catalog/
│   ├── inputs/formats.yaml
│   ├── outputs/families/*.yaml   # 165+ deliverable definitions
│   └── templates/
├── models/
│   ├── registry.yaml
│   ├── routing.yaml
│   └── evaluations/
├── packages/
│   └── shared-schemas/           # JSON Schema generated from Pydantic, consumed by web
├── database/                     # alembic env, seeds
├── tests/
│   ├── contract/  integration/  security/  golden/
├── benchmarks/
├── infrastructure/               # launcher scripts, packaging
├── docs/                         # this document set
└── README.md
```

**Why `services/model_gateway` is outside `apps/api`:** it must be able to start even when
the API is broken, so a user can see "inference is up, app is not". It also holds the
runtime allow-list, which no other code may read.

**Why `agents/` and `skills/` are top-level:** they are content-like assets with their own
versioning, review and test suites. Burying them in application code hides that they are
executable policy.

---

## 11. Failure and degradation model

| Failure | Behaviour | User sees |
|---|---|---|
| No compatible model for a capability | Task step `CAPABILITY_UNAVAILABLE`; other steps continue | "Image understanding is not available. Add a vision model in Model Management." |
| Inference timeout | Retried once with the fallback model, then step fails | Step marked failed, retry button, other outputs unaffected |
| Runtime crash | Gateway restarts, queue pauses, requests fail fast | Banner: "Model runtime restarted. 2 steps need a retry." |
| Parser crash | Worker isolates the file, marks source `PARSE_FAILED`, task continues | Source card shows the reason and the option to re-upload |
| Disk full | API refuses new tasks with `INSUFFICIENT_STORAGE`, keeps reads working | Clear message and a cleanup link |
| Database corruption | Refuse to start, offer restore from the last backup | Recovery screen |
| Security scanner unavailable | Release blocked (fail closed) | "Export is blocked until the security check completes." |

## 12. Open architectural questions

| ID | Question | Impact |
|---|---|---|
| Q-006 | Single-process gateway in Phase 06, or gateway + separate runtime supervisor from the start? | Startup complexity |
| Q-007 | Do we need a second database for analytics (local metrics) or keep it in SQLite? | Write contention |
| Q-008 | Does the deliverable renderer need LibreOffice for DOCX/PPTX fidelity? | Dependency size, install time |
| Q-009 | Windows packaging: portable folder, MSI, or Tauri shell? | Distribution |
| Q-010 | Encryption-at-rest default on or opt-in? | Usability vs. safety |

Tracked in RISK_REGISTER.md.

---

## 13. Research integration (Phase 01 research workstream)

The technology research changed four component choices. Each has a requirement, an
alternative and a rollback point, as required by R-027.

| Component | Chosen | Alternative | Rollback | Source document |
|---|---|---|---|---|
| Extraction | Docling | MinerU, Marker | `extract()` capability interface | [DOCUMENT_INTELLIGENCE_TOOL_COMPARISON.md](DOCUMENT_INTELLIGENCE_TOOL_COMPARISON.md) |
| Vectors | sqlite-vec in the CES file | FAISS, Qdrant | repository abstraction, BLOB fallback | [STORAGE_AND_DATA_LIFECYCLE.md](STORAGE_AND_DATA_LIFECYCLE.md) |
| Inference | Ollama first, llama.cpp second | vLLM, TGI (both rejected) | runtime adapter in the Gateway | [LOCAL_AI_INFRASTRUCTURE_COMPARISON.md](LOCAL_AI_INFRASTRUCTURE_COMPARISON.md) |
| Keyword retrieval | SQLite FTS5 BM25 | rank_bm25 | already the fallback | [SKILL_DISCOVERY_AND_ROUTING_SPECIFICATION.md](SKILL_DISCOVERY_AND_ROUTING_SPECIFICATION.md) |

Two structural notes:

1. A future Research Intelligence process is specified as a **separate process with no
   write access to the product database**. It is not part of Phases 02–12. See
   [CONTINUOUS_RESEARCH_SYSTEM_SPECIFICATION.md](CONTINUOUS_RESEARCH_SYSTEM_SPECIFICATION.md).
2. Every worker that handles external content must egress through one controlled path.
   This follows the Pipelock mediation idea, not its code
   ([INTEGRATION_OPPORTUNITIES.md](INTEGRATION_OPPORTUNITIES.md) INT-10 context).

Component decisions are recorded in [RESEARCH_DECISION_REGISTER.md](RESEARCH_DECISION_REGISTER.md).

---

## 14. Assistant and performance planes

The assistant adds no process. It is a module in `apps/api`, and it composes existing
modules through their `api.py`.

```mermaid
flowchart TB
    WEB["Web app<br/>panel + /assistant page"] --> ROUTES["Assistant routes"]
    ROUTES --> POLICY["Security<br/>policy enforcer"]
    ROUTES --> CONV["Conversation store"]
    ROUTES --> RET["Knowledge retriever<br/>FTS5 + sqlite-vec"]
    ROUTES --> ACT["Action registry<br/>routes + actions"]
    ROUTES --> ORCH["Orchestration api"]
    ROUTES --> GW["Model Gateway"]
    ORCH --> WORK["Workers"]
    ORCH --> GW
    CONV --> DB[("SQLite")]
    RET --> DB
    ACT --> DB
    WORK --> MET["Stage metrics"]
    GW --> MET
    MET --> DB
```

| Addition | Placement | Why not a new service |
|---|---|---|
| Assistant module | `apps/api/services/assistant` | Uses the same transaction, policy and audit path |
| Knowledge index | Tables in the product database | One backup, one recovery path (ADR-023) |
| Route and action registries | `catalog/ui/*.yaml`, loaded at boot | Build-time validation, no runtime editing |
| Stage metrics | Tables plus a dashboard route | Local, content-free, bounded retention |
| Benchmark harness | `benchmarks/`, runs offline | Not part of the product runtime |

**New invariants:**

1. The assistant never holds a runtime client (import-linter rule 2 extends to it).
2. The assistant cannot reach the export module's release path.
3. The knowledge index is disposable: a full rebuild from files restores it.
4. Metrics writes never join a task transaction.
5. No assistant route skips the policy enforcer (route-census test).

Design detail: [CHATBOT_SYSTEM_ARCHITECTURE.md](CHATBOT_SYSTEM_ARCHITECTURE.md).
Performance strategy: [PERFORMANCE_ENGINEERING_STRATEGY.md](PERFORMANCE_ENGINEERING_STRATEGY.md).
