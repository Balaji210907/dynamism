# DYNAMISM — Repository Architecture

| Field | Value |
|---|---|
| Document | REPOSITORY_ARCHITECTURE.md |
| Phase | 02 |
| Status | Implemented for the directories listed; later phases add files, not new roots |

---

## 1. Layout

```text
dynamism/
├── apps/
│   ├── api/                     # FastAPI application (the single backend process)
│   │   ├── dynamism/
│   │   │   ├── main.py          # app factory, middleware, router wiring
│   │   │   ├── config.py        # typed settings, loopback refusal
│   │   │   ├── logging_config.py# JSON logs, allow-list, redaction
│   │   │   ├── errors.py        # RFC 9457 problem details
│   │   │   ├── ids.py           # prefixed ULIDs
│   │   │   ├── context.py       # explicit singletons (settings, store, registries)
│   │   │   ├── worker.py        # job loop, heartbeat
│   │   │   ├── api/v1/          # HTTP routers, one file per resource
│   │   │   ├── db/              # models, session, migrations runner, bootstrap
│   │   │   └── services/        # domain modules (see §2)
│   │   └── requirements*.txt
│   └── web/                     # Next.js 15 App Router + TypeScript + Tailwind
│       ├── app/                 # routes
│       ├── components/          # design-system components
│       ├── lib/                 # typed API client, formatters, types
│       └── tests/               # Vitest + Testing Library
├── services/
│   └── model_gateway/           # separate process: the only inference entry point
├── catalog/
│   └── ui/                      # routes.yaml, actions.yaml, features.yaml
├── models/
│   ├── registry.yaml            # authoritative model list (empty in Phase 02)
│   └── routing.yaml             # policy skeleton
├── database/
│   ├── alembic.ini
│   └── migrations/              # env.py + versions/0001_initial_schema
├── scripts/                     # setup, dev, test, migrate, health (ps1 + sh)
├── benchmarks/run_baseline.py   # reproducible measurement harness
├── tests/                       # unit, integration, e2e, security, performance
├── data/                        # local runtime data (gitignored)
└── docs/                        # specification and phase documents
```

## 2. Service modules and their boundaries

| Module | Responsibility | May import |
|---|---|---|
| `services/security` | policy enforcer, audit hash chain | db, errors |
| `services/storage` | content-addressed blobs, validation, quotas | errors |
| `services/tasks` | projects, tasks, deterministic plan, lifecycle | storage, jobs, events, audit |
| `services/jobs` | queue claim/complete/fail, handlers | db, events, metrics |
| `services/events` | durable event log, SSE tail | db |
| `services/metrics` | stage and request metrics, percentiles | db |
| `services/models` | gateway client only | config |
| `services/assistant` | conversations, registries, providers | events, db |
| `services/system` | hardware profile | — |

Rules that hold now and are test-enforced where practical:

1. No module outside `services/models/client.py` may reach an inference runtime. A test
   scans for `ollama`, `llama_cpp`, `transformers`, `torch`, `openai`, `anthropic`.
2. The assistant may not import an export/approval path. A test asserts this.
3. `main.py` is the only place that wires routers; routers never import each other.
4. Configuration is read once into `Settings`; nothing calls `os.environ` in domain code
   except the documented defaults in `config.py`.

## 3. Why `services/model_gateway` is outside `apps/api`

It must start and answer even when the API is broken, so a user can see "runtime is up,
app is not". It also owns the runtime allow-list, which no other code may read. This
follows ADR-004.

## 4. Naming and identifiers

- Python packages: lowercase, plural service names.
- React components: PascalCase files exporting one component.
- Database identifiers: prefixed ULIDs (`prj_`, `tsk_`, `job_`, `evt_`, `cnv_`, `msg_`,
  `aud_`). Job ids use `job_` because Phase 01 reserved `job` semantics for jobs; the
  reserved list is extended in ADR-035.
- Timestamps: ISO-8601 UTC with `Z` in JSON; timezone-aware `DATETIME` in SQLite.

## 5. Generated versus source

| Generated | Source |
|---|---|
| `apps/web/.next/` | `app/`, `components/` |
| `apps/web/next-env.d.ts` | `next.config.ts` |
| `database/migrations/versions/*` | `db/models.py` (the migration is reviewed and committed) |
| `data/` | nothing: local runtime only |
| `benchmarks/results/` | `benchmarks/run_baseline.py` |

## 6. Dependency direction

```mermaid
flowchart LR
    ROUTES["api/v1 routers"] --> TASKS["services/tasks"]
    ROUTES --> ASSIST["services/assistant"]
    ROUTES --> METRICS["services/metrics"]
    TASKS --> JOBS["services/jobs"]
    TASKS --> STORE["services/storage"]
    TASKS --> AUDIT["services/security/audit"]
    JOBS --> EVENTS["services/events"]
    JOBS --> METRICS
    ASSIST --> EVENTS
    ROUTES --> MODELS["services/models"]
    MODELS --> GW["model gateway process"]
    TASKS --> DB[("SQLite")]
    ASSIST --> DB
    METRICS --> DB
```

No cycle exists: events and metrics depend only on the database layer.
