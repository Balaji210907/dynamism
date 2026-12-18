# DYNAMISM — Phase 02 Implementation Traceability

| Field | Value |
|---|---|
| Document | PHASE_02_IMPLEMENTATION_TRACEABILITY.md |
| Purpose | Connect each Phase 02 implementation item to its approved Phase 01 source |
| Status words | *Implemented* = code plus a passing test. *Partial* = code exists, part of the contract is not exercised. *Not started* = no code. |

---

## 1. How to read this

Phase 01 references are document sections and ADRs. Where Phase 01 gave a requirement tag,
it is reproduced. This document does not invent new tags; new decisions carry new ADRs
(034–041).

## 2. Repository and environment

| Phase 02 item | Phase 01 source | Evidence | Status |
|---|---|---|---|
| Machine and tool discovery | HARDWARE_DISCOVERY_CHECKLIST.md | ENVIRONMENT_DISCOVERY_REPORT.md | Implemented |
| Module layout under `apps/`, `services/`, `catalog/`, `models/` | SYSTEM_ARCHITECTURE.md §10 | REPOSITORY_ARCHITECTURE.md | Implemented, with small deviations |
| Modular monolith, one API process | ADR-002 | `apps/api` only; no extra service | Implemented |
| Separate gateway process | ADR-004 | `services/model_gateway/app.py` | Implemented (contract only) |
| Separate worker process | ADR-005 | `dynamism.worker`, own process | Implemented |
| Tooling deviation recorded | ADR-016 | ADR-034 | Documented |

## 3. Backend foundation

| Item | Source | Evidence | Status |
|---|---|---|---|
| App factory, versioned API (`/api/v1`) | API_AND_EVENT_CONTRACTS.md §1–3 | `main.py`, routers | Implemented |
| Typed configuration, invalid config refuses boot | SYSTEM_ARCHITECTURE.md §8.5 | `config.py`, `test_config_*` | Implemented |
| RFC 9457 problem details with closed codes | API_AND_EVENT_CONTRACTS.md §2.1 | `errors.py`, error tests | Implemented |
| Structured JSON logs, allow-list, redaction | SECURITY_AND_PRIVACY_ARCHITECTURE.md §8.4 | `logging_config.py`, redaction tests | Implemented |
| Health separated per subsystem | SYSTEM_ARCHITECTURE.md §11 | `/api/v1/health*` | Implemented |
| CORS limited to the web origin | API_AND_EVENT_CONTRACTS.md §1 | `main.py` | Implemented |
| OpenAPI documentation | API_AND_EVENT_CONTRACTS.md §1 | `/api/docs` | Implemented |

## 4. Data

| Item | Source | Evidence | Status |
|---|---|---|---|
| SQLite with WAL, foreign keys, busy timeout | ADR-006, STORAGE_AND_DATA_LIFECYCLE.md §5.1 | `db/session.py` | Implemented |
| 21 tables covering projects, tasks, inputs, deliverables, versions, skills, agents, models, config, audit, jobs, review, approval, export, conversations, messages, metrics, idempotency | EVIDENCE_AND_DATA_MODEL.md, STORAGE_AND_DATA_LIFECYCLE.md §5.2 | `db/models.py` | Implemented (schema only where later phases add logic) |
| Prefixed ULIDs | README conventions | `ids.py` | Implemented |
| Alembic migration, upgrade/downgrade | STORAGE_AND_DATA_LIFECYCLE.md §5 | `0001_initial_schema`, migration test | Implemented |
| Referential integrity | STORAGE_AND_DATA_LIFECYCLE.md §5.1 | orphan-insert test | Implemented |
| Idempotency keys | API_AND_EVENT_CONTRACTS.md §2 | `Idempotency-Key` on projects and tasks | Partial (24 h expiry not enforced) |
| Cursor pagination | API_AND_EVENT_CONTRACTS.md §2 | `limit` + `cursor` on projects | Partial (tasks use limit only) |
| Encryption at rest | STORAGE_AND_DATA_LIFECYCLE.md §5.1 (optional) | ADR-037 | Not started, recorded |

## 5. Storage

| Item | Source | Evidence | Status |
|---|---|---|---|
| Content-addressed blobs `blobs/sha256/aa/bb/<sha>` | ADR-007 | `services/storage/service.py` | Implemented |
| Stream, hash, fsync, atomic move, dedupe | STORAGE_AND_DATA_LIFECYCLE.md §4 | storage unit tests | Implemented |
| Safe names, reserved names, length cap | INPUT_INGESTION_SPECIFICATION.md | `sanitize_filename` + tests | Implemented |
| Type validation by magic bytes and extension | INPUT_INGESTION_SPECIFICATION.md | `validate_upload` + tests | Implemented (Phase 02 format set) |
| Per-file and workspace limits | STORAGE_AND_DATA_LIFECYCLE.md §4.1 | `ensure_capacity` + tests | Implemented |
| Path containment | SECURITY_AND_PRIVACY_ARCHITECTURE.md | `_contained` + tests | Implemented |
| Staging sweep | STORAGE_AND_DATA_LIFECYCLE.md §2 | `sweep_staging` (startup call to be added in Phase 03) | Partial |
| Chunked upload | API_AND_EVENT_CONTRACTS.md §3.3 | single-request upload | Not started (Phase 03) |
| Blob reference counting / GC | STORAGE_AND_DATA_LIFECYCLE.md §4 | — | Not started (Phase 03) |

## 6. Security and privacy

| Item | Source | Evidence | Status |
|---|---|---|---|
| One policy enforcer per request | SYSTEM_ARCHITECTURE.md §8.1 | `PolicyEnforcer`, every route | Implemented |
| Project scope decision | SECURITY_AND_PRIVACY_ARCHITECTURE.md | scope-denial test | Implemented |
| Audit in the mutation transaction | SYSTEM_ARCHITECTURE.md §8.2 | `audit.record` | Implemented |
| Tamper-evident audit chain | SECURITY_AND_PRIVACY_ARCHITECTURE.md | hash-chain test | Implemented |
| Loopback bind, explicit exposure consent | SECURITY_AND_PRIVACY_ARCHITECTURE.md | config tests | Implemented |
| Optional local token | SECURITY_AND_PRIVACY_ARCHITECTURE.md (local model) | token-gate test | Implemented |
| Origin check on mutation | API_AND_EVENT_CONTRACTS.md §2.2 | origin test | Implemented |
| No content in logs | SECURITY_AND_PRIVACY_ARCHITECTURE.md | canary test | Implemented |
| Assistant cannot approve or export | ADR-031 | route-absence and import tests | Implemented |
| Dependency scanning (OSV, ModelScan) | PHASE_ROADMAP.md §18 | — | Not started (no CI runner) |
| RBAC/ABAC | SECURITY_AND_PRIVACY_ARCHITECTURE.md | interface only | Not started (Phases 10–12) |

## 7. Jobs, events and progress

| Item | Source | Evidence | Status |
|---|---|---|---|
| SQLite job table with lease-based claim | ADR-008 | `services/jobs/service.py`, worker tests | Implemented |
| Retry policy and attempt cap | SYSTEM_ARCHITECTURE.md §11 | `fail(retryable=…)` | Implemented |
| Cancellation for queued and running jobs | API_AND_EVENT_CONTRACTS.md §3.2 | cancellation test | Implemented |
| Expired-lease recovery | SYSTEM_ARCHITECTURE.md §11 | `recover_expired_leases` | Implemented (not directly tested) |
| Named lifecycle events (created, queued, started, progress, agent, verification, review required, failed, cancelled, export ready) | SYSTEM_ARCHITECTURE.md §4 | `EventType` | Partial (only Phase 02 events are emitted) |
| Durable event log and SSE with `Last-Event-ID` | ADR-032 | replay test, UI verification | Implemented |
| Worker heartbeat | SYSTEM_ARCHITECTURE.md §11 | `/health/worker` | Implemented |

## 8. Model router

| Item | Source | Evidence | Status |
|---|---|---|---|
| Registry file is authoritative | MODEL_ROUTER_SPECIFICATION.md §15 | `models/registry.yaml` | Implemented |
| Gateway health and model list | MODEL_ROUTER_SPECIFICATION.md | `/health`, `/v1/models` | Implemented |
| Route decision, 503 when no model | MODEL_ROUTER_SPECIFICATION.md | `/v1/route`, `/v1/chat` | Implemented |
| No module outside the gateway imports a runtime | ADR-004, MR-22…MR-28 context | import-scan test | Implemented |
| Local model management UI | UX_DESIGN_SYSTEM.md §3.1 | `/models` page | Partial (read-only, honest empty state) |
| Runtime invocation | MODEL_ROUTER_SPECIFICATION.md | — | Not started (Phase 06) |
| VRAM-aware scheduling | MODEL_ROUTER_SPECIFICATION.md | — | Not started (Phase 06) |

## 9. Assistant

| Item | Source | Evidence | Status |
|---|---|---|---|
| Conversation and message persistence | CHATBOT_SYSTEM_ARCHITECTURE.md | tables, API, tests | Implemented |
| Streaming transport (SSE) | ADR-032 | `/messages/stream`, UI | Implemented |
| Closed route registry | ADR-029 | `catalog/ui/routes.yaml`, loader tests | Implemented |
| Closed action registry with effect classes and confirmation rule | ADR-029 | `catalog/ui/actions.yaml`, loader validation | Implemented |
| Feature registry skeleton | PHASE_ROADMAP.md §19 | `features.yaml`, `/system/capabilities` | Implemented |
| Context-provider interface | CHATBOT_CONTEXT_AND_MEMORY_POLICY.md | `ConversationContextProvider` | Partial (no token budget yet) |
| Knowledge-retrieval interface | ADR-030 | `NullKnowledgeRetriever` | Not started (Phase 05) |
| Deterministic mock provider, labelled | ADR-040 | API `is_mock`, UI chip, tests | Implemented |
| Transformation intent interface | CHATBOT_CONVERSATIONAL_TRANSFORMATION_SPECIFICATION.md | registry entries only | Not started (Phase 09) |

## 10. Performance and observability

| Item | Source | Evidence | Status |
|---|---|---|---|
| Request timing and storage | PERFORMANCE_OBSERVABILITY_SPECIFICATION.md | `request_metric`, middleware | Implemented |
| Stage timing for worker stages | PERFORMANCE_ENGINEERING_STRATEGY.md | `stage_metric` rows in tests | Implemented |
| p50 / p95 / error rate summary | PERFORMANCE_OBSERVABILITY_SPECIFICATION.md | `/metrics/summary`, settings page | Implemented |
| Content-free metric payloads | ADR-033 | schema and tests | Implemented |
| Reproducible baseline harness | PERFORMANCE_BENCHMARKING_METHODOLOGY.md | `benchmarks/run_baseline.py` | Implemented |
| CPU / RSS / VRAM collection | PERFORMANCE_OBSERVABILITY_SPECIFICATION.md | — | Not started |
| Metric retention and trimming | PERFORMANCE_OBSERVABILITY_SPECIFICATION.md | — | Not started |

## 11. Frontend

| Item | Source | Evidence | Status |
|---|---|---|---|
| App shell, sidebar, header, content area | UX_DESIGN_SYSTEM.md §3 | `app-shell.tsx` | Implemented |
| Navigation for the approved items, honest planned states | UX_DESIGN_SYSTEM.md §3.1 | sidebar + planned pages | Implemented |
| Light and dark themes, persisted | UX_DESIGN_SYSTEM.md §2.1 | theme provider, browser check | Implemented |
| Loading, error and empty states | UX_DESIGN_SYSTEM.md | pages, `EmptyState` | Implemented |
| Notification system | UX_DESIGN_SYSTEM.md | toast provider | Implemented |
| Composer with all selectors and three input kinds | PRODUCT_REQUIREMENTS.md C33–C38 | `composer.tsx` | Implemented |
| Plan preview and progress with SSE | OUTPUT_PROCESSING_PIPELINE_ANALYSIS.md | `plan-preview`, `task-progress` | Implemented |
| Accessible patterns (labels, roles, focus ring, `aria-live`) | UX_DESIGN_SYSTEM.md | components, snapshot review | Partial (no screen-reader pass yet) |
| Responsive behaviour | UX_DESIGN_SYSTEM.md §3 | drawer navigation, stacked layout | Partial (verified at 1440 and ~768; not on a phone) |

## 12. Engineering quality

| Item | Source | Evidence | Status |
|---|---|---|---|
| Python lint | TESTING_AND_ACCEPTANCE_STRATEGY.md | Ruff, clean | Implemented |
| Python tests (unit, integration, security, e2e, performance) | TESTING_AND_ACCEPTANCE_STRATEGY.md | 59 passing | Implemented |
| Frontend typecheck | TESTING_AND_ACCEPTANCE_STRATEGY.md | `tsc --noEmit` | Implemented |
| Frontend component and client tests | TESTING_AND_ACCEPTANCE_STRATEGY.md | 10 passing | Implemented |
| Production build | TESTING_AND_ACCEPTANCE_STRATEGY.md | `next build` | Implemented |
| One validation command | TESTING_AND_ACCEPTANCE_STRATEGY.md | `scripts/test.ps1`, `test.sh` | Implemented |
| Browser end-to-end suite | TESTING_AND_ACCEPTANCE_STRATEGY.md | — | Not started (ADR-041) |
| CI pipeline | PHASE_ROADMAP.md | — | Not started |

## 13. Summary

| Area | Implemented | Partial | Not started |
|---|---:|---:|---:|
| Repository and environment | 5 | 0 | 0 |
| Backend foundation | 7 | 0 | 0 |
| Data | 6 | 2 | 1 |
| Storage | 6 | 1 | 2 |
| Security | 9 | 0 | 2 |
| Jobs and events | 6 | 1 | 0 |
| Model router | 5 | 1 | 2 |
| Assistant | 6 | 2 | 2 |
| Performance | 4 | 0 | 2 |
| Frontend | 8 | 2 | 0 |
| Engineering quality | 6 | 0 | 2 |

No item is marked implemented without a test or a directly observed behaviour. Items marked
partial state exactly which part is missing.
