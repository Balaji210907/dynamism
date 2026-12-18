# DYNAMISM — Phase 08 Implementation Report

| Field | Value |
|---|---|
| Phase | 08 — Multi-Agent Orchestrator |
| Date | 2026-12-15 |
| Status | **COMPLETE** — backend, restart recovery, tests, Workflows UI, benchmark and documentation pass. The Workflows UI built and typechecked; it was not click-through reviewed in a browser in this session (see §12). |
| Specification | `PHASE_ROADMAP.md` §9, `AGENT_ARCHITECTURE.md`, `API_AND_EVENT_CONTRACTS.md` §16 |
| Runtime | Existing FastAPI app, SQLite (WAL, `BEGIN IMMEDIATE`), existing Phase 07 agent runtime and Model Router |
| Baseline | 3 new tables (`workflow`, `workflow_plan`, `workflow_task`, plus `workflow_checkpoint`, `workflow_event` link and `agent_execution` reference), 1 migration `e5f2a3b4c6d7` |

---

## 1. Overall result

Phase 08 adds a bounded multi-agent workflow engine on top of Phase 07. A user submits one
objective for a project task. A planner produces a task plan (deterministic fallback, or a
model proposal through the local Model Router), the plan is validated against the agent
registry, and the executor runs the task graph: dependencies in order, independent tasks in
bounded parallel branches, retries for retryable failures, task timeouts, pause/resume,
cancellation, checkpoints and restart recovery. Results are aggregated into a validated
internal result with findings, conflicts, limitations and provenance.

No task can be run by an agent outside the controlled runtime, no agent can approve its own
plan or change governance decisions, and no deliverable file is produced (Phase 09 scope).

---

## 2. What was verified in this session

| Area | Result |
|---|---|
| Previously failing workflow tests | Fixed; all 15 tests in `tests/integration/test_workflows.py` pass |
| Restart recovery | Implemented (`executor.recover_running_workflows`, called from `main.create_app`) and proven with a real child-process crash/restart test |
| Missing tests | Added 22 unit tests, 6 security tests and 2 reliability tests (crash/restart recovery, task timeout) |
| Workflows UI | New `/workflows` page, Workflow Console, navigation item, chat workflow panel, Vitest tests; typecheck, Vitest (13 tests) and production build pass |
| Benchmark | `benchmarks/run_orchestration.py` executed; real numbers in §8 and `benchmarks/results/orchestration-latest.md` |
| Concurrency defect found by the benchmark | Fixed (see §3.7): parallel workers could deadlock on SQLite lock order; 40 repeated parallel workflow runs now complete with no lock wait or failure |

---

## 3. Fixes and changes in this session

### 3.1 Cancellation blocked by SQLite write lock
`services/agents/runtime.py` held an uncommitted SQLite write transaction (tool/audit rows)
across the long model call, so cancel/poll requests waited up to the 5 s busy timeout.
The runtime now commits before each model call call (`ctx.session.commit()` in `_model_skill`)
and after deterministic skills, releasing the write lock for the duration of inference.

### 3.2 Schema-validation retry owned by one layer
The agent runtime no longer retries router-raised `SCHEMA_VALIDATION_FAILED` internally; it
raises `ExecutionFailed`, and the orchestrator decides retry. The invalid-reply repair path
for a parsed-but-invalid model reply is unchanged (Phase 07 acceptance still passes).

### 3.3 Retryable failures and blocked tasks
Executor now retries retryable codes (`MODEL_UNAVAILABLE`, `TASK_TIMEOUT`, `INFERENCE_TIMEOUT`,
`RATE_LIMITED`, `INTERNAL_ERROR`) even when the runtime marked the execution `BLOCKED`;
permanent blocks (missing capability, tool denied, agent not ready) are never retried.
A retryable failure that exhausts attempts ends `FAILED`.

### 3.4 Planner validation rules
- Unknown agents requested by a model plan stay in the plan as placeholder tasks so
  deterministic validation reports `AGENT_NOT_FOUND` (planner warning `MODEL_PLAN_REJECTED:AGENT_NOT_FOUND`)
  instead of silently dropping them.
- Missing-capability precedence: a request that is purely unsupported ends `BLOCKED` with
  `MISSING_CAPABILITY` when no plan selection exists.

### 3.5 Phase marker
`api/v1/system.py` `build.phase` is now `08` (health already returned `08`); the legacy
assertion in `tests/integration/test_agents_api.py` was updated.

### 3.6 Restart recovery
`executor.recover_running_workflows()` finds `RUNNING`/`CANCELLING` workflows that are not
active in this process, resets interrupted `RUNNING`/`QUEUED` tasks (attempt counted,
warning `RECOVERY_INTERRUPTED_TASK_RESET:<key>`), preserves already completed tasks, and
resumes the coordinator. Called once at app creation with typed logging on failure. The
crash test starts a real child process, kills it mid-task (`SIGKILL`-equivalent terminate),
restarts it, and checks with the router call log that completed tasks never repeat and the
interrupted task runs again.

### 3.7 SQLite concurrency fix (found by the benchmark)
The orchestration benchmark reproduced intermittent `database is locked` failures and
multi-second stalls with parallel workers. Trace showed a lock-order inversion: a worker
session held the SQLite write lock while waiting for the process-wide audit hash-chain lock
(and vice versa). Fix:
- `db/session.py`: a process-wide SQLite write lock is taken at the first write statement
  of a transaction and released at commit or rollback. Read-only transactions do not take
  it. `acquire_write_lock(session)` lets callers take this lock before another Python lock.
- `services/security/audit.py`: `audit.record` flushes, then takes the SQLite write lock,
  then the audit hash-chain lock, so lock order is always the same.
- SSE endpoints (`events`, `tasks/{id}/events`, `workflows/{id}/events`,
  `assistant/conversations/{id}/events`) commit the request session before returning the
  stream, so a long-lived stream does not hold a read session open.
- Evidence: 40 consecutive parallel workflow runs (two concurrent workers each) with no
  slow statement > 0.5 s and no failures (previously reproduced every ~3–7 runs).
- Tried first and rejected: a global `BEGIN IMMEDIATE` for every transaction. It turned
  read-only sessions into lock holders and broke 5 unrelated tests (health/security/perf);
  the write-only lock keeps readers non-blocking (see ADR-046).

---

## 4. Files

### Backend changed
- `apps/api/dynamism/services/agents/runtime.py` — lock release before model call; router schema error raised
- `apps/api/dynamism/services/orchestration/planner.py` — unknown-agent placeholders; missing-capability precedence
- `apps/api/dynamism/services/orchestration/executor.py` — retryable/blocked classification; `recover_running_workflows()`
- `apps/api/dynamism/main.py` — startup recovery call
- `apps/api/dynamism/api/v1/system.py` — `build.phase = "08"`
- `apps/api/dynamism/db/session.py` — `BEGIN IMMEDIATE` transaction control
- `apps/api/dynamism/api/v1/events.py`, `tasks.py`, `assistant.py`, `workflows.py` — commit before SSE stream

### Frontend added/changed
- `apps/web/lib/workflow-types.ts` — workflow, plan, task, result, checkpoint types
- `apps/web/lib/api.ts` — workflow API client methods and chat workflow route
- `apps/web/lib/format.ts` — workflow status labels and tones
- `apps/web/components/workflows/workflow-console.tsx` — submit form, history, detail, plan/waves,
  task list, approve/reject/execute/pause/resume/cancel actions, consolidated result, checkpoints, polling
- `apps/web/app/workflows/page.tsx` — `/workflows` page
- `apps/web/components/app-shell.tsx` — Workflows navigation item
- `apps/web/components/assistant-workspace.tsx` — explicit chat workflow panel with link to `/workflows`
- `apps/web/tests/workflows.test.ts` — status label/tone/terminal tests

### Tests and benchmark added
- `tests/unit/test_orchestration_units.py` (22 tests)
- `tests/security/test_workflows_security.py` (6 tests)
- `tests/integration/test_workflow_reliability.py` (2 tests) and `tests/wf_worker_helper.py`
- `benchmarks/run_orchestration.py`

### Migrations and dependencies
- Migration: `e5f2a3b4c6d7_phase_08_orchestrator.py` (already present before this session; no new migration added)
- No new Python or npm dependency added.

---

## 5. API and events

Endpoints (`/api/v1`): `POST /workflows`, `GET /workflows`, `GET /workflows/{id}`,
`GET /workflows/{id}/plan`, `GET /workflows/{id}/tasks`, `GET /workflows/{id}/tasks/{key}`,
`GET /workflows/{id}/result`, `GET /workflows/{id}/checkpoints`,
`POST /workflows/{id}/approve|reject|revise|execute|pause|resume|cancel`,
`GET /workflows/{id}/events` (SSE), and `POST /assistant/conversations/{id}/workflows`.
All require workflow policy actions plus project scope. Details in `API_AND_EVENT_CONTRACTS.md` §16.
Events are identifier-only (`workflow.*`, `workflow.task.*`); checkpoints and events carry no
prompt, evidence or output content.

---

## 6. Parallel evidence

See `benchmarks/results/orchestration-latest.md` and the timestamped JSON for real timings.
Parallel evidence from tests: the crash test's router log shows `research.source_analysis`
started/ended once, `evidence.analysis` started twice and ended once (interrupted call never
finished), `content.summarisation` started after the resumed evidence task ended. The
benchmark with a 150 ms simulated task delay measured actual overlap of the two independent
router calls in 5 of 5 parallel runs (max concurrent 2) and 0 of 5 sequential runs.

---

## 7. Scope audit

- No Phase 09 work (no deliverable generation or rendering).
- No new agent framework, no new dependency, no cloud path.
- No agent can approve a plan, cancel a workflow, or write CES rows.
- The model plan is untrusted input: validated deterministically against the registry before
  any task is created; unknown agents/cycles/limits reject the plan.
- Test-only stub routers are labelled `is_mock=true`; no benchmark or test claims real model speed.

---

## 8. Benchmark (stub router, simulated latency)

Measured 2026-12-15T13:57:08Z with `benchmarks/run_orchestration.py` (after the concurrency
fix). All runs use real routes, SQLite schema, executor, Phase 07 runtime and aggregator.
Model Router is the labelled deterministic stub; these numbers measure orchestration, not
real inference.

| Measure | Result |
|---|---|
| Plan + validate (model proposal, stub) | p50 23.4 ms, p95 37.2 ms (n=10) |
| Plan + validate (deterministic fallback) | p50 10.9 ms, p95 14.2 ms (n=10) |
| 3-task workflow, `max_parallelism=1` | wall p50 595.3 ms, p95 633.9 ms; 5/5 success; no overlap |
| 3-task workflow, `max_parallelism=2` | wall p50 434.4 ms, p95 468.9 ms; 5/5 success; overlap 5/5; max concurrent 2 |
| Wall-time ratio sequential / parallel | 1.37 |
| Aggregation (direct call, 3-task result) | p50 0.9 ms, p95 1.6 ms (n=20); 3 findings, 0 conflicts |
| Cancel latency during 2 s task | p50 52.1 ms, max 76.4 ms (n=3); all `CANCELLED` |
| Retry (one injected retryable error) | final `SUCCEEDED`, t1 attempts 2, retries 1 |

---

## 9. Tests

- Phase 08 test files: `tests/integration/test_workflows.py` (15), `tests/unit/test_orchestration_units.py` (22),
  `tests/security/test_workflows_security.py` (6), `tests/integration/test_workflow_reliability.py` (2) = 45 tests.
- Full suite: `305 passed in 259.07s`, exit code 0 (`.venv/Scripts/python.exe -m pytest -q`).
- Web: `npm run typecheck`, `npx vitest run` (13 tests), `npm run build` pass.
- Lint: `ruff check apps/api/dynamism tests benchmarks scripts` — all checks passed.

---

## 10. Requirement checklist (Phase 08)

| Item | Status | Evidence |
|---|---|---|
| Workflow definition and state machine | PASS | `services/orchestration/contracts.py`, `graph.py`; unit tests |
| Deterministic planner + validated model plan | PASS | `planner.py`; workflow integration and security tests |
| DAG execution with dependencies | PASS | `executor.py`; workflow integration tests |
| Bounded parallel scheduling | PASS | executor admission + benchmark overlap evidence |
| Retries, timeout, pause/resume, cancel | PASS | `test_workflows.py`, reliability tests, benchmark |
| Partial success and blocked outcomes | PASS | workflow integration tests; unit `workflow_outcome` tests |
| Approval gate and revise | PASS | `test_workflows.py`; approve/reject/revise endpoints |
| Crash/restart recovery | PASS | `test_worker_process_crash_and_restart_recovers_without_repeating_completed_tasks` |
| Progress events and checkpoints | PASS | events/checkpoint endpoints; content-free security assertions |
| Cross-project isolation and policy | PASS | `tests/security/test_workflows_security.py` |
| Workflows UI + chat panel | IMPLEMENTED, NOT BROWSER-REVIEWED | build/typecheck/Vitest only |
| Benchmark | MEASURED | `benchmarks/results/orchestration-20261215T135719Z.json` |

---

## 11. Limitations

- Inference is stub-only in tests and benchmark; live local model time depends on Ollama and
  the installed model, and was not re-measured here beyond the existing Phase 07 live tests.
- SQLite remains single-writer; `BEGIN IMMEDIATE` serializes transactions. This is appropriate
  for the local single-user app and bounded parallel task workers, not for a networked
  multi-user deployment.
- A worker process killed while holding an uncommitted SQLite transaction relies on SQLite
  rollback/journal recovery; the crash test validates the orchestration recovery path.
- No browser E2E suite exists (ADR-041); the Workflows UI was not visually reviewed.

---

## 12. Browser/UI status

The `/workflows` route builds and appears in the production route list. It was not opened
in a browser in this session, so layout, polling behaviour against the live API, and the chat
workflow panel remain unverified visually. Recommended manual check: start API, worker and
web dev server, open `/workflows`, submit a workflow on a task with evidence, approve if
asked, watch tasks complete and inspect the consolidated result.

---

## 13. Run instructions

```bash
# from dynamism/
.venv/Scripts/python.exe -m pytest -q                    # full suite
PYTHONPATH="apps/api;." .venv/Scripts/python.exe benchmarks/run_orchestration.py
cd apps/web && npm run typecheck && npx vitest run && npm run build
```

Environment settings (all optional, see `ENVIRONMENT_VARIABLES.md`):
`DYNAMISM_ORCHESTRATOR_PLANNER` (`auto`|`deterministic`), `DYNAMISM_ORCHESTRATOR_MAX_PARALLEL_TASKS` (2),
`DYNAMISM_ORCHESTRATOR_MAX_TASKS` (8), `DYNAMISM_ORCHESTRATOR_TASK_TIMEOUT_SECONDS` (120),
`DYNAMISM_ORCHESTRATOR_MAX_TASK_ATTEMPTS` (2), `DYNAMISM_ORCHESTRATOR_APPROVAL_MODEL_TASKS` (3).

Full suite at the end of this session: 305 passed, 0 failed, 0 errors (259 s).
