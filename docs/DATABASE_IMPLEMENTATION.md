# DYNAMISM — Database Implementation

| Field | Value |
|---|---|
| Document | DATABASE_IMPLEMENTATION.md |
| Engine | SQLite 3 (WAL) via SQLAlchemy 2.0 |
| Migrations | Alembic, `database/migrations/versions/33aa5b7397a9_initial_schema.py` |
| Status | Implemented and tested (upgrade, downgrade, upgrade; foreign keys) |

---

## 1. Why SQLite

One machine, one local user, transactional metadata, zero administration. Files live on
disk, so the database stays small. PostgreSQL is a later option behind the same repository
layer, not a Phase 02 need (ADR-006).

## 2. Connection settings

Applied once, on every new connection:

| Pragma | Value | Reason |
|---|---|---|
| `journal_mode` | `WAL` | Readers do not block the writer |
| `foreign_keys` | `ON` | Referential integrity is enforced. SQLite defaults to OFF. |
| `busy_timeout` | `5000` ms | Avoid spurious "database is locked" |
| `synchronous` | `NORMAL` | Balance of durability and speed for local use |
| `page_size` | `8192` | Larger pages for JSON-bearing rows (new databases only) |

One rule follows from SQLite's single-writer model: **metrics never join a task
transaction**. While a handler transaction is open, stage metrics are buffered and written
after the commit. A test and the benchmark exercise this path.

## 3. Tables (21)

### Identity and containment

| Table | Purpose | Key constraints |
|---|---|---|
| `app_profile` | The single local profile | `id = prf_local`, seeded at startup |
| `project` | Project boundary | soft delete via `deleted_at`, `status` |
| `task` | Unit of work | FK `project_id` RESTRICT, status, plan JSON |
| `task_input` | Prompt, URL or file reference | FK `task_id` CASCADE, `sha256` for files |

### Deliverables and review (schema present, logic later)

| Table | Purpose |
|---|---|
| `deliverable` | Planned or produced output |
| `deliverable_version` | Immutable version with content hash, unique `(deliverable_id, version_number)` |
| `review_session` | One review of one version |
| `approval_record` | Human decision, bound to the version hash |
| `export_job` | Export request and status |

### Registries and configuration

| Table | Purpose |
|---|---|
| `skill` | Declared skills with manifest JSON |
| `agent` | Declared agents with manifest JSON |
| `model_registry_entry` | Models registered through the app (none in Phase 02) |
| `app_config` | Small key/value settings and the worker heartbeat |
| `idempotency_key` | Replays a create request within the retention window |

### Operations

| Table | Purpose | Notes |
|---|---|---|
| `audit_event` | Append-only audit log | `seq` is the physical PK; `id` is a unique ULID; `prev_hash`/`hash` form a chain |
| `job` | Queue row | status, attempts, lease, progress, error |
| `event_record` | Durable event log for SSE | `seq` monotonic, `event_id` unique |
| `stage_metric` | Per-stage durations | content-free, indexed by stage + time |
| `request_metric` | Per-request durations | method, path, status, duration |

### Assistant

| Table | Purpose |
|---|---|
| `conversation` | Conversation with title and status |
| `message` | Turn with role, content, provider, `is_mock`, unique `(conversation_id, seq)` |

## 4. Identifiers and time

- Prefixed ULIDs: `prj_`, `tsk_`, `inp_`, `dlv_`, `ver_`, `skl_`, `agt_`, `mdl_`, `aud_`,
  `job_`, `evt_`, `rvw_`, `apr_`, `exp_`, `cnv_`, `msg_`.
- ULIDs sort by creation time and contain no personal data.
- Timestamps are timezone-aware UTC. JSON converts them to ISO-8601 with `Z`.

## 5. Indexes

| Index | Serves |
|---|---|
| `ix_task_project`, `ix_task_status`, `ix_task_created` | Task lists and filters |
| `ix_job_status_available` | Worker claim query |
| `ix_event_task_seq`, `ix_event_conversation_seq` | SSE replay |
| `ix_stage_metric_stage_created` | Metric summaries |
| `ix_audit_created` | Audit browsing |
| `ix_message_conversation` | Conversation load |

## 6. Migrations

```powershell
.\scripts\migrate.ps1              # upgrade head
.\scripts\migrate.ps1 -Down        # one revision down
```

- `database/migrations/env.py` imports the models from `apps/api`.
- `render_as_batch=True` so future SQLite `ALTER` operations work.
- The app and worker run `upgrade head` at startup (`db/bootstrap.py`).
- A migration must never be edited after it is applied. Add a new one.

## 7. Transaction handling

- One session per request (`api/deps.py`), commit on success, rollback on exception.
- Audit and event rows are written inside the mutation's transaction.
- Idempotency keys are inserted in the same transaction as the created resource.
- The worker commits each job transition separately, so a crash leaves a claimable row.

## 8. Backup and recovery

Offline copy of `dynamism.db`, `dynamism.db-wal`, `dynamism.db-shm` and `blobs/` while the
app is stopped. An online copy without the WAL file can lose recent commits. Recovery is
documented in [LOCAL_DEPLOYMENT.md](LOCAL_DEPLOYMENT.md) §5–6.

## 9. Retention and lifecycle

| Data | Phase 02 behaviour |
|---|---|
| Tasks and inputs | Kept until an explicit delete exists (Phase 03 adds it) |
| Blobs | Kept; no garbage collection until reference counting exists (Phase 03) |
| Events | Kept; unbounded. A retention job is required before long-term use |
| Metrics | Kept; a 30-day trim is specified in PERFORMANCE_OBSERVABILITY_SPECIFICATION |
| Conversations | Soft status field; no deletion endpoint until memory policy lands |
| Audit | Append-only; never trimmed |

Unbounded tables are an accepted Phase 02 risk and are listed in the implementation
report. Nothing here claims retention automation that does not exist.

## 10. Deliberate limits

1. No document bytes in the database. Only `sha256`, size and type.
2. No full-text search tables yet (Phase 05).
3. No vector tables yet (Phase 05, `sqlite-vec`).
4. No encryption at rest. ADR-037 records the decision and its consequence.
5. No multi-tenant isolation; project isolation is enforced by policy code, not by a
   database role.

## 11. Schema tests

| Test | Assertion |
|---|---|
| Upgrade → downgrade → upgrade | Both migrations run cleanly |
| `PRAGMA foreign_keys` | Returns 1 on a new connection |
| Orphan task insert | Raises `IntegrityError` |
| Audit chain | Verification passes, then fails after a tampered row |
| Worker + metrics | Stage metrics persist without a lock error |

---

## 12. Phase 11 schema additions (migration `d7e8f9a0b1c2`)

Follow-up migration `e9f0a1b2c3d4_phase_11_review_remediation.py` (revises `d7e8f9a0b1c2`) adds
`transformation_request.review_source_version_id` and `review_scope_json` so regeneration is
bound to the reviewed version and can append version N+1 to the same deliverable. Upgrade /
downgrade / upgrade is covered by `tests/integration/test_migrations.py`.

This migration revises `c2d3e4f5a6b7` and extends the Phase 02 review/export tables
rather than replacing them.

| Table / column | Change |
|---|---|
| `deliverable_version` | Adds `parent_version_id`, `change_summary`, `superseded_by`; lineage for every edit/version |
| `approval_record` | Adds approval binding fields: version content hash at approval, approver role and clearance, policy version, gates snapshot, revocation timestamp/reason |
| `artifact` | Adds `content_version_id` (indexed), backfilled from `transformation_output.content_version_id`; links rendered files to the exact content version |
| `export_job` | Adds project, requested formats, artifact ids, entries JSON, zip path, requester, error and finish fields |
| `review_comment` | New table: id, version id, section id, body, author, author role, resolved state/timestamp, created time |
| `download_event` | New table: id, export job id, artifact id, actor, filename, bytes, sha256, occurred time |

The migration was verified by the upgrade/downgrade/upgrade test in
`tests/integration/test_migrations.py`. The full-suite result is recorded in
`PHASE_11_TESTING_REPORT.md`.
