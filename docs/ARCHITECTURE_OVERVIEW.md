# DYNAMISM — Architecture Overview (as built in Phase 02)

| Field | Value |
|---|---|
| Document | ARCHITECTURE_OVERVIEW.md |
| Phase | 02 |
| Status | Implemented for the listed components. Later phases add modules. |

---

## 1. Process model

```mermaid
flowchart LR
    B["Browser<br/>127.0.0.1:3000"] --> W["Next.js<br/>dynamism-web"]
    W -->|"JSON + SSE"| A["FastAPI<br/>dynamism-api :8000"]
    A --> DB[("SQLite<br/>WAL")]
    A --> BS[("Blob store<br/>data/blobs")]
    WK["Worker<br/>dynamism.worker"] --> DB
    WK --> BS
    A -->|"health, models, route"| G["Model Gateway :8100"]
    G -->|"probe only"| RT["Ollama runtime<br/>not installed"]
```

Four processes, all bound to loopback:

| Process | Port | Responsibility |
|---|---|---|
| `dynamism-web` | 3000 | UI shell, API client, SSE consumer |
| `dynamism-api` | 8000 | HTTP API, policy, persistence, event log |
| `dynamism.worker` | — | claims jobs, runs handlers, writes stage metrics |
| `services.model_gateway.app` | 8100 | registry, availability, routing decision (no inference yet) |

## 2. Request path

1. Middleware assigns `X-Request-Id`, checks an optional local token, rejects foreign
   `Origin` on state-changing requests, and times the request.
2. A router calls `PolicyEnforcer.enforce(action, project_id)`.
3. The route uses one SQLAlchemy session from `db_session()`; the session commits once.
4. Every mutation writes an audit row in the same transaction.
5. Task state changes write an event row in the same transaction.
6. The response carries `X-Request-Id`, `X-Content-Type-Options` and `Referrer-Policy`.
7. A content-free request metric row is written after the response.

## 3. Data flow for a task

```mermaid
sequenceDiagram
    participant U as User
    participant W as Web
    participant A as API
    participant Q as Job table
    participant K as Worker
    participant D as SQLite
    U->>W: Compose inputs
    W->>A: POST /uploads (files)
    A->>D: blob hash + audit
    W->>A: POST /tasks
    A->>D: task + inputs + plan + audit + event
    U->>W: Start preparation
    W->>A: POST /tasks/{id}/start
    A->>Q: enqueue task.prepare
    K->>Q: claim (conditional UPDATE)
    K->>D: stages, progress events, metrics
    K->>Q: mark SUCCEEDED
    A-->>W: SSE task.progress / task.planned
    W-->>U: Plan ready, 100 %
```

## 4. Storage model

- SQLite holds metadata, events, audit, metrics and conversations.
- Files live in `data/blobs/sha256/aa/bb/<sha256>`; only the hash is stored in SQLite.
- Uploads stream to `data/tmp`, are hashed while writing, then moved atomically.
- The workspace has a per-file limit (200 MB) and a hard cap (50 GB by default).

## 5. Event delivery

Events are rows, not broadcasts. The SSE endpoint tails `event_record` by `seq`, so:

- a page refresh replays from `Last-Event-ID`;
- the worker can be a separate process;
- no broker is needed (ADR-008, ADR-032).

The stream ends with `stream.end` after a terminal task event or a time limit.

## 6. Model Router position

The API has exactly one gateway client. The gateway loads `models/registry.yaml`, probes
the runtime, and refuses with `CAPABILITY_UNAVAILABLE` when nothing is registered.
Phase 02 registers no model, so the honest state is "unavailable". See
[MODEL_ROUTER_FOUNDATION.md](MODEL_ROUTER_FOUNDATION.md).

## 7. Assistant position

The assistant is a module in the API, not a service. It stores conversations and
messages, streams a reply over SSE, and validates every route and action name against
closed YAML registries. Its provider is deterministic and labelled. It cannot approve or
export.

## 8. Deliberate omissions

| Not built | Phase | Consequence |
|---|---|---|
| URL fetching and parsing | 03 | URLs are stored as metadata only; the UI says so |
| Evidence state | 05 | No claims exist, so nothing can be cited |
| Inference | 06 | Model status is unavailable; assistant is a mock |
| Agent orchestration | 07–08 | The plan is a preview, not an execution graph |
| Deliverables and export | 09–11 | The output panel states that no output exists |
