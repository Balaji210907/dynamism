# DYNAMISM — Phase 12 Reliability Report

| Field | Value |
|---|---|
| Date | 2026-12-16 |
| Evidence | `benchmarks/results/phase12-evaluation-latest.md`, existing reliability suites, new `tests/integration/test_phase12_reliability.py`, `tests/integration/test_phase12_backup_restore.py` |
| Current Phase 12 test additions | 5 passed (2 reliability/backup-adjacent + 2 backup/restore + 1 security) |
| Full regression | **418 passed in 519.42 s (8:39), exit 0** (excluding the existing environment-dependent live gateway test) |

---

## 1. Required failure and recovery scenarios

| # | Required scenario | Test / evidence | Result | Notes |
|---:|---|---|---|---|
| 1 | Backend restart during a task | Existing workflow/job persistence tests plus restart recovery tests; SQLite state persists across process start; production start/stop verified on fresh data dir | PASS | No lost task/approval records observed; startup migrations are idempotent when run sequentially |
| 2 | Worker crash | `tests/integration/test_workflow_reliability.py` real child-process kill/restart; evaluation scenario 13 lease expiry | PASS | Expired leases recovered; job fails with `LEASE_EXPIRED` instead of hanging |
| 3 | Model runtime unavailable | Evaluation scenario 12; model-unavailable tests | PASS | Workflow `FAILED`; task errors `MODEL_UNAVAILABLE` and dependent `DEPENDENCY_FAILED`; no fabricated output |
| 4 | Model loading failure | Existing router/gateway tests (`test_router_security.py`, agents tests) | PASS | Routed failure returned as structured error; no silent fallback to cloud |
| 5 | Database interruption | Existing DB/session failure tests; corrupted DB rejected by backup verification; API health returns unavailable when DB fails | PASS | SQLite integrity checked in backup; no claim of online DB repair |
| 6 | Insufficient storage | Existing storage quota tests (`StorageLimitReached`) and readiness 503 threshold; upload capacity check | PASS | Controlled error, no partial blob committed |
| 7 | Network interruption during URL ingestion | Existing URL ingestion timeout/redirect/SSRF tests | PASS | Controlled failure; private addresses blocked unless explicit test flag |
| 8 | Browser refresh during processing | Existing task page/API polling and event stream tests; Phase 11 frontend tests | PASS (backend/API level) | Browser refresh re-fetches persisted task state; no full real-browser long-run test in Phase 12 |
| 9 | Duplicate task submission | Existing idempotency-key tests for projects/tasks/deliverables/workflows; evaluation export repeat behavior | PASS | Repeated mutation with same key returns original result, no duplicate records |
| 10 | Event disconnection | Existing event stream reconnect and Last-Event-ID tests | PASS | Events replay from persisted stream; no lost terminal status in tests |
| 11 | Export failure | Existing export failure/cleanup tests; evaluation unapproved export 409 | PASS | Failed export creates no valid release; approved export hash-verified |
| 12 | Partial agent failure | Existing workflow dependency tests; evaluation scenario 12 dependent failure | PASS | Failed task blocks dependents; workflow terminal state recorded |
| 13 | Interrupted regeneration | Existing review remediation/regeneration tests; Phase 11 E2E | PASS | New version appended only after validation; prior version preserved |
| 14 | Invalid or corrupted input | Evaluation dataset: malformed PDF -> `FILE_PARSE_FAILED`; new failed-upload test returns 415 and does not corrupt stored bytes | PASS | Controlled failure; no crash |
| 15 | Recovery after application restart | Production start/stop test; restored data dir starts real app and serves restored project; workflow/job restart tests | PASS | Data persisted; new backup/restore adds verified recovery path |

## 2. Defects found and fixed in Phase 12

1. **Fresh deployment race between API migration and worker.** Starting API and worker
   simultaneously on a new SQLite data directory caused worker `OperationalError: table
   agent already exists`. `scripts/start-prod.sh` and `scripts/start-prod.ps1` now start
   gateway + API, wait for `/api/v1/health/ready`, then start worker and web. Verified
   twice on fresh temporary data directories (bash and PowerShell).
2. **CES verification crash.** `verify_content` raised `AttributeError` for tasks with
   real `ClaimEvidence` rows. Fixed; regression test added. This affects verification
   reliability, not just performance.
3. **Gateway start command.** Existing docs used `uvicorn ...:app`, but the gateway
   module exposes `create_app()` / `main()`. Fixed to `python -m
   services.model_gateway.app`; verified `/health` returns 3 usable models.
4. **Cold diagnostic timeout.** `check-health.*` deep health timeout was 5 s; cold
   gateway warm-up could exceed it. Increased to 10 s; fast supervision uses
   `/health/ready`.

## 3. State safety properties

- **Task state persistence:** task, job, workflow and review records are stored in SQLite;
  restart tests and production smoke confirmed state survives process stop/start.
- **Safe retries:** jobs use attempt counters and lease ownership; retry test produced
  exactly 2 executions and final `SUCCEEDED`.
- **Idempotency:** existing idempotency-key handling tested; duplicate submission with
  the same key did not create duplicate deliverables.
- **No lost approved versions:** approval binds to `(version_id, content_hash)`;
  regeneration appends a new version; previous approvals are not overwritten.
- **No corrupted output records:** SQLite snapshot backup uses consistent backup API and
  `PRAGMA integrity_check`; restore test compares project/task rows and blob bytes and
  starts the app against restored data.
- **No invalid approval state:** empty rejection reason returns 422; unapproved version
  export returns 409; changed audience/policy causes 409 until revalidation.
- **No silent failure:** model unavailability returns structured error codes; malformed
  files fail with explicit `FILE_PARSE_FAILED`; missing gateway is reported
  `unavailable`, never healthy.
- **User-facing errors:** API problem-JSON responses include request id, status, code and
  detail; frontend pages show API errors in existing UI tests.

## 4. New Phase 12 tests (5 passed)

```bash
PYTHONPATH=apps/api .venv/Scripts/python.exe -m pytest -q \
  tests/integration/test_phase12_reliability.py \
  tests/integration/test_phase12_backup_restore.py \
  tests/security/test_phase12_security.py
```

Result: **5 passed in 18.12 s**.

Covered:

- `test_verify_content_handles_real_ces_claim_evidence_links` — regression for CES
  verification crash.
- `test_storage_blob_hash_unchanged_after_failed_upload_attempt` — rejected `.exe`
  returns 415; clean text upload hash/size match bytes.
- `test_backup_verify_and_restore_real_data` — real app DB + blob backup, verify,
  restore, SQLite integrity, restored app serves restored project; refuses non-empty
  target without `--force`.
- `test_backup_detects_tampered_archive` — modified archive fails verification.
- `test_readiness_endpoint_is_cheap_and_does_not_expose_secrets` — readiness 200, deep
  health reports missing gateway as unavailable, canary absent from responses and logs,
  protected route returns 401 without token.

## 5. Recovery behaviour and limitations

- **No OS-level supervisor/service:** start/stop scripts use PID files and loopback
  processes; if a process crashes, it stays down until the operator restarts it. Windows
  Task Scheduler or systemd integration was not added in Phase 12.
- **SQLite single writer:** concurrent writes wait up to the configured busy timeout
  (5 s) and can return controlled failure under sustained contention. No Postgres or
  message broker was added.
- **Worker crash recovery:** expired leases are recovered by the next worker cycle;
  in-flight work may be retried rather than resumed mid-step.
- **Online backup concurrency:** SQLite backup API captures committed WAL contents, but
  the restore procedure expects the app to be stopped. Blobs are content-addressed and
  immutable during backup.
- **Degraded model runtime:** the app remains available for review/export of existing
  approved artifacts while generation fails with `MODEL_UNAVAILABLE`; this is intended.
- **Browser refresh/event reconnect:** verified through API/frontend tests, not a
  long-running real browser session in Phase 12.
