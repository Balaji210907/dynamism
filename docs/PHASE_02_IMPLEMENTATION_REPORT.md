# DYNAMISM — Phase 02 Implementation Report

| Field | Value |
|---|---|
| Document | PHASE_02_IMPLEMENTATION_REPORT.md |
| Phase | 02 — Local-First Infrastructure and Engineering Foundation |
| Date | 2026-12-13 |
| Result | **COMPLETE WITH CONDITIONS** (see §8) |
| Recommendation | **Phase 03 may begin** after the three conditions in §9 are accepted |

---

## 1. What was built

A working local application, not a prototype:

| Layer | Delivered |
|---|---|
| Frontend | Next.js 15 + TypeScript + Tailwind shell: sidebar, header, light/dark themes, 11 routes, task composer, plan preview, live progress, assistant workspace, honest planned pages |
| Backend | FastAPI app factory, `/api/v1`, RFC 9457 errors, typed settings, JSON logs, 20 endpoints |
| Data | SQLite + Alembic, 21 tables, 6 migrations-tested behaviours |
| Storage | Content-addressed blob store with validation, quotas, traversal defence |
| Security | Policy enforcer, project scope, optional local token, origin check, audit hash chain, redaction, import-boundary test |
| Jobs | SQLite queue, lease claiming, retry, cancellation, expired-lease recovery, heartbeat |
| Events | Durable event log, SSE with `Last-Event-ID` replay, live UI |
| Model router | Separate gateway process, registry contract, honest unavailability |
| Assistant | Conversation and message persistence, streaming transport, closed route/action/feature registries, labelled mock provider |
| Performance | Request and stage metrics, p50/p95 summary, reproducible baseline harness |
| Quality | Ruff, 59 Python tests, TypeScript strict, 10 frontend tests, production build, one validation script |
| Docs | 13 phase documents plus 8 ADRs |

## 2. Milestones

| # | Milestone | Result | Evidence |
|---|---|---|---|
| 1 | Environment discovery and Phase 01 audit | COMPLETE | ENVIRONMENT_DISCOVERY_REPORT, PHASE_02_IMPLEMENTATION_TRACEABILITY |
| 2 | Repository, stack validation, dev environment | COMPLETE | REPOSITORY_ARCHITECTURE, setup scripts |
| 3 | Frontend shell and design system | COMPLETE | build + browser check |
| 4 | Backend and API foundation | COMPLETE | tests, `/api/docs` |
| 5 | Database and storage | COMPLETE | migration test, storage tests |
| 6 | Security, permissions, audit | COMPLETE | 11 security tests |
| 7 | Background jobs and events | COMPLETE | worker and SSE tests, live browser check |
| 8 | Model Router interfaces | COMPLETE (contracts only) | gateway, registry, import test |
| 9 | Chatbot interfaces and workspace | COMPLETE (shell) | conversation tests, live browser check |
| 10 | Performance, testing, documentation | COMPLETE WITH CONDITIONS | baseline, test scripts, this report |

## 3. Verification actually performed

| Check | Command | Result |
|---|---|---|
| Python lint | `ruff check apps services tests benchmarks scripts` | `All checks passed!` |
| Python tests | `pytest -q` | **59 passed**, 0 failed |
| Frontend typecheck | `tsc --noEmit` | exit 0 |
| Frontend tests | `vitest run` | **10 passed** (2 files) |
| Frontend build | `next build` | 14 routes, exit 0 |
| API live | `GET /api/v1/health` | `application: available`, database ok, storage ok, worker ok, models unavailable |
| Browser: task journey | created project, task, started it | status `Plan ready`, progress 100 %, 6 events received over SSE |
| Browser: assistant | sent a message | reply persisted, `[MOCK PROVIDER]` label visible, no console errors |
| Browser: theme | toggled | `data-theme="dark"`, persisted to `localStorage` |
| Benchmark | `benchmarks/run_baseline.py` | recorded in PERFORMANCE_BASELINE.md |

The browser checks were done in the connected Chromium at 1440×900 and at a ~768 px
viewport. No screen-reader pass and no phone-sized check were done. Do not read more into
the UI result than that.

## 4. Acceptance gates (Part 15 of the brief)

| Gate | Status | Note |
|---|---|---|
| Frontend starts | PASS | `next dev` and `next build` |
| Backend starts | PASS | uvicorn, migrations at startup |
| Frontend–backend communication | PASS | browser network log, CORS preflight 200 |
| Navigation works for implemented pages | PASS | 11 routes, sidebar active state |
| Light and dark themes | PASS | toggled and persisted in the browser |
| Responsive layouts usable | PARTIAL | desktop and ~768 px checked; phone not checked |
| Errors and loading states | PASS | composer errors, API offline banner, retry buttons |
| Database initialisation and migrations | PASS | upgrade/downgrade/upgrade test |
| Projects and tasks create/retrieve | PASS | integration tests |
| File metadata stored correctly | PASS | hash, size, type, safe name |
| Project storage boundaries tested | PASS | scope-denial test |
| Files staged safely; validation works | PASS | magic bytes, size, name |
| Path traversal rejected | PASS | upload and blob-path tests |
| Cross-project access denied | PASS | `PROJECT_SCOPE_DENIED` |
| Sensitive values excluded from logs | PASS | canary and redaction tests |
| Secrets not committed | PASS | `.env` gitignored, `.env.example` only |
| Jobs submitted and processed | PASS | worker integration test |
| Job states persist | PASS | state and attempts read back |
| Progress events reach the frontend | PASS | observed in the browser |
| Cancellation and failure states | PASS | cancellation and FILE_MISSING tests |
| Model registry interfaces work | PASS | gateway `/v1/models`, `/v1/route` |
| Model availability honest | PASS | unavailable with two distinct reasons |
| Router contracts tested | PASS | import boundary and unavailability tests |
| No service bypasses the router | PASS | import scan |
| No external AI inference | PASS | no SDK, no key, no network call |
| Chat workspace opens | PASS | browser check |
| Conversations and messages persist | PASS | integration test |
| Deterministic test response displayed | PASS | mock provider test |
| Streaming/event contract works | PASS | SSE delta frames |
| Future navigation/transformation interfaces defined | PASS for navigation; PARTIAL for transformation | registry entries only |
| Baseline measurements recorded | PASS | PERFORMANCE_BASELINE.md |
| Instrumentation works | PASS | stage rows observed, metrics endpoint |
| No major unbounded resource consumption | PARTIAL | event and metric tables are unbounded; uploads are capped |
| Large-file handling foundations validated | PARTIAL | 293 KiB measured; 200 MB limit enforced, not load-tested |
| Automated tests pass | PASS | 59 + 10 |
| Build succeeds / type checks / lint | PASS | all three |
| Documentation accurate | PASS within stated limits | traceability lists what is not done |
| Implementation maps to Phase 01 requirements | PASS | traceability document |

## 5. Deviations from Phase 01

| Deviation | ADR | Effect |
|---|---|---|
| `venv` + pip + npm instead of `uv` + `pnpm` + `just` | 034 | Documented; no code impact |
| Integer `seq` is the physical primary key on audit and event tables | 035 | Internal only |
| Migrations run at startup as well as by script | 036 | Safer local start |
| No encryption at rest | 037 | Risk accepted for now |
| SSE by tailing the event table | 038 | No broker, durable replay |
| Stage metrics buffered and flushed after commit | 039 | Avoids SQLite writer deadlock |
| Assistant uses a labelled mock provider | 040 | No inference is implied |
| No browser E2E suite yet | 041 | UI checked manually |

No approved requirement was changed. Two Phase 01 open questions remain open and block
nothing in this phase: single vs multi-user (Q-001) and target hardware class (Q-061).

## 6. Performance snapshot

| Measurement | p50 | p95 |
|---|---:|---:|
| `POST /projects` | 8.58 ms | 9.69 ms |
| `GET /projects` (20 rows) | 7.21 ms | 7.66 ms |
| `POST /tasks` | 13.00 ms | 21.80 ms |
| `POST /uploads` (293 KiB) | 13.83 ms | 36.21 ms |
| `POST assistant message` (mock) | 11.99 ms | 16.72 ms |
| Worker prepare turn | 30.96 ms | — |

`GET /health` is 368 ms p50 **because it probes an absent gateway**. It is a diagnostic
endpoint, not a hot path. Splitting readiness from deep health is a Phase 06 improvement.
Product thresholds remain **BLOCKED**: no hardware class and no model.

## 7. Known failures and gaps

| Gap | Consequence | Owner phase |
|---|---|---|
| No model registered or runtime installed | Assistant is a mock; no generation | 06 |
| No URL fetching | URLs stored, not read | 03 |
| No parsing or evidence | No claims, no citations | 03, 05 |
| No deliverables or export | Output panel intentionally empty | 09–11 |
| No encryption at rest | Disk theft exposes data | 12 |
| Event and metric tables unbounded | Growth over months | 03, 12 |
| No blob GC or reference counting | Deduped blobs are never removed | 03 |
| Idempotency window not enforced | A key replays forever | 03 |
| No CI, OSV, ModelScan, npm audit | Supply-chain checks are manual | 02 follow-up |
| No browser E2E suite | UI regressions are caught manually | 03 |
| Single-user only | No accounts, no roles | 12 |
| `GET /health` latency | Slow diagnostics, not a task path | 06 |

## 8. Result

**COMPLETE WITH CONDITIONS.** Every Part 15 gate is PASS or a stated PARTIAL with a
recorded reason. Nothing is claimed that was not built and tested. The conditions are:

1. Accept the documented deviations (ADR-034 to ADR-041).
2. Accept that encryption at rest, dependency scanning and browser E2E are deferred.
3. Keep the model state honest: no model is registered and the assistant is a mock.

## 9. Recommendation for Phase 03

**Phase 03 may begin.** The foundation it needs exists: real persistence, project
isolation, validated storage, a job queue with cancellation, durable events, an honest
model boundary, and a validation script that must stay green.

Before Phase 03 work starts, do these two small things:

1. Add OSV/`pip-audit` and `npm audit` to the test script (no CI needed).
2. Add Playwright with one journey before the ingestion UI grows.

Do not start Phase 06 without a hardware decision (Q-061). Do not relax the rule that a
missing model is reported as unavailable.
