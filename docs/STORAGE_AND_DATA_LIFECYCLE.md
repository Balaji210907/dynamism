# DYNAMISM — Storage and Data Lifecycle

| Field | Value |
|---|---|
| Document | STORAGE_AND_DATA_LIFECYCLE.md |
| Version | 1.0.0 (Phase 01) |
| Status | Specified |
| Implements | R-013, C30, C31 |

---

## 1. Storage principles

1. **Local by default.** Nothing leaves the machine except a user-requested URL fetch.
2. **One system of record.** SQLite. No second source of truth for metadata.
3. **Bytes live on disk.** Large content never goes into SQLite rows.
4. **Content-addressed.** Every blob is named by its SHA-256. Dedupe and integrity follow.
5. **Explain every dependency.** No service is added without a written reason and an
   alternative that was rejected (ADR-006 to ADR-010).
6. **No browser storage for content.** `localStorage` holds only small preferences.

---

## 2. Storage map

```mermaid
flowchart TB
    subgraph DATA["data root (per OS)"]
        DB[("dynamism.db<br/>SQLite WAL")]
        BLOB[("blobs/sha256/ab/cd/abcd...")]
        DERIVED[("derived/<br/>extracted, renders, thumbs")]
        LOGS[("logs/<br/>rotated jsonl")]
        TMP[("tmp/<br/>per-job, swept")]
        BACKUP[("backups/")]
    end
    API["API"] --> DB
    API --> BLOB
    WORKER["Workers"] --> DERIVED
    WORKER --> TMP
    API --> LOGS
    API --> BACKUP
    EXT[("external backup<br/>user chosen")]
    BACKUP -.->|"user action"| EXT
```

| Location | Windows default | Linux | macOS |
|---|---|---|---|
| Root | `%LOCALAPPDATA%\Dynamism` | `~/.local/share/dynamism` | `~/Library/Application Support/Dynamism` |
| Override | `DYNAMISM_DATA_DIR` | same | same |

The root is chosen at first run. The app refuses to write outside it (except an explicit
user export or backup destination).

---

## 3. Why each store exists

| Store | Purpose | Why not the alternative |
|---|---|---|
| SQLite (WAL) | Transactional metadata, constraints, audit, FTS5, vectors via `sqlite-vec` | Postgres: needs a server, backups, and a daemon on a laptop. DuckDB: analytics-first, weak on concurrent OLTP. |
| Filesystem blobs | Original sources, rendered artefacts | MinIO/S3: a network service for one machine; SQLite BLOBs: vacuum and memory cost for 200 MB files. |
| Derived cache | Extracted JSON, thumbnails, renders | Recomputation is expensive; a cache with a hash check is cheap and safe to delete. |
| Logs | Debugging, local only | No external logging service; content is never logged. |
| Temp | Parser and renderer working space | Isolates crash garbage; swept at startup and on job end. |
| Backups | Recovery | User-controlled copy; the app does not phone home. |

### 3.1 Rejected dependencies (with reasons)

| Dependency | Rejected because | Revisit if |
|---|---|---|
| Redis | A job table plus a worker process covers queueing at this scale; Redis adds a daemon, a port and a backup concern | Job throughput or cross-process pub/sub becomes a measured bottleneck |
| Qdrant | One more service for vectors; `sqlite-vec` in the same file is enough for local corpora | Vector count > ~5M or query latency > 200 ms |
| MinIO | Object storage semantics not needed on one machine | Multi-user server deployment |
| PostgreSQL | Operational cost without a multi-user need | Phase 12 multi-user with concurrent writers |
| Neo4j | CES traversal depth is small; recursive CTEs suffice | Deep multi-hop graph queries become core |

---

## 4. Blob store

```text
blobs/sha256/<aa>/<bb>/<full-sha256>
```

- Write path: stream to `tmp/<job>/part`, compute SHA-256 while streaming, `fsync`,
  atomic `os.replace` into the final path. If the file exists, discard the temp copy
  (dedupe).
- Read path: verify size only by default (hashing every read is expensive); a full hash
  check runs on export and on restore.
- Refcount: `BlobRef` table counts references from `SourceVersion`, `Artefact`, and
  `Derived`. Garbage collection deletes a blob only when the count is zero **and** it is
  older than the grace period.
- Permissions: read-only for the API read path; writes only by the ingestion/export
  service account (same OS user in single-user mode).

### 4.1 Size limits

| Item | Default |
|---|---|
| Single file | 200 MB |
| Task total | 1 GB |
| Workspace soft warning | 20 GB |
| Workspace hard block on new tasks | configurable, default 50 GB |

---

## 5. Database

### 5.1 SQLite settings

| Setting | Value | Reason |
|---|---|---|
| Journal | WAL | Concurrent readers with one writer |
| `synchronous` | `NORMAL` | Balance of safety and speed; `FULL` for the audit commit path if configured |
| `foreign_keys` | ON | Referential integrity |
| `busy_timeout` | 5000 ms | Avoid spurious lock errors |
| `page_size` | 8192 | Larger pages for JSON columns |
| Encryption | SQLCipher build, optional | At-rest protection when enabled |

### 5.2 Tables (by module)

`user, organisation, role, permission, role_permission, project, project_member,
task, task_input, task_instruction, source, source_version, extracted_document, block,
evidence, claim, claim_evidence, entity, entity_attribute, quantity, temporal,
contradiction, classification, disclosure_policy, model_runtime, model, model_route,
model_probe, inference_log, agent, agent_run, skill, skill_version, workflow,
workflow_execution, workflow_step, deliverable, deliverable_version, artefact,
verification_result, review_session, review_comment, approval_record, rejection_record,
export_job, download_event, audit_event, job, blob_ref, app_setting, migration_state`

### 5.3 Indexing

| Index | Reason |
|---|---|
| `task(project_id, created_at desc)` | Recent tasks list |
| `task_input(task_id, order_index)` | Composer order |
| `source(project_id, classification)` | Policy filters |
| `evidence(source_version_id)` | Assembling a source view |
| `claim_evidence(claim_id)`, `claim_evidence(evidence_id)` | Both directions of linkage |
| `deliverable_version(deliverable_id, version_number desc)` | Version list |
| `approval_record(version_id)` | Export eligibility check |
| `audit_event(occurred_at desc)`, `audit_event(resource_type, resource_id)` | Audit queries |
| `job(status, priority, created_at)` | Worker claim query |
| FTS5 virtual table on `evidence.text` | Lexical search |
| `sqlite_vec` table on evidence embeddings | Semantic search |

### 5.4 Constraints that matter

- `CHECK (char_start >= 0 AND char_end > char_start)` on evidence.
- `UNIQUE (source_id, content_hash)` on source_version.
- `UNIQUE (deliverable_id, version_number)`.
- `UNIQUE (skill_id, version)` and `(agent_id, version)`.
- Triggers that raise on `UPDATE`/`DELETE` for immutable tables.
- Trigger that prevents `claim.status = 'SUPPORTED'` with zero refs.

---

## 6. Encryption

| Mode | Behaviour |
|---|---|
| Off (default) | Files in the clear inside the data root; relies on OS account permissions and disk encryption |
| On | SQLCipher for the DB; AES-256-GCM per blob with a per-workspace data key; key wrapped by a key derived from an OS keychain secret or a passphrase (Argon2id, 64 MiB, t=3) |

Rules:

- The key is never written to a config file or a log.
- Losing the key means losing the data. The UI says this in one sentence before enabling.
- Startup verifies the key; a wrong key refuses to boot with a clear message.
- Exported files are **not** encrypted by default. The user's local disk protection applies.

---

## 7. Retention

| Object | Default retention | Configurable | On expiry |
|---|---|---|---|
| Task inputs and sources | Project retention, default 365 days | yes | Content deleted, metadata tombstone kept |
| Evidence and claims | Follows source | yes | Deleted with source |
| Deliverable versions | Indefinite while the deliverable exists | yes | Soft-delete, then purge |
| Rendered artefacts | 90 days after supersession | yes | Purged, regenerable from content |
| Inference log | 180 days | yes | Purged (contains no content) |
| Audit events | 2 years | yes (min 1 year) | Metadata-only tombstone retained |
| Logs | 30 days | yes | Rotated out |
| Temp | End of job / 24 h | yes | Swept |
| Backups | Last 5 automatic snapshots | yes | Oldest removed |

Retention is enforced by a scheduled local job, not an external service. The job logs
counts, never content.

---

## 8. Deletion

| Request | Effect |
|---|---|
| Delete a task | Soft-delete task and its inputs; sources stay if referenced elsewhere |
| Delete a source | Content blob ref decremented; pages unlinked; deliverables citing it get `MISSING_EVIDENCE` and approval revoked |
| Delete a deliverable | Soft-delete; versions retained until purge window |
| Delete a project | Soft-delete; content purged after the retention window; audit kept |
| Purge workspace | Requires typed confirmation and passphrase; deletes blobs, DB, derived, logs, tmp |

**Hard delete** requires: no audit reference to content (audit stores hashes, not content),
no open export job, and explicit confirmation. Each deletion writes an audit event with
the hash of what was deleted, not its content.

---

## 9. Backup and recovery

| Aspect | Design |
|---|---|
| Automatic snapshot | On app start and every 24 h, if data changed: `VACUUM INTO` a timestamped DB copy plus a blob manifest |
| Integrity | Snapshot records DB hash and blob count; restore verifies both |
| Restore | Stop app, choose snapshot, restore DB and missing blobs from the manifest |
| Retention | Last 5 snapshots; older removed |
| Off-machine | A user action: "Export backup" writes an archive to a chosen folder |
| Test | A restore test runs in CI on a seeded database (Phase 02 gate) |

Recovery limits: a backup taken while the app is running is consistent for SQLite (WAL
snapshot) but blobs written during the backup may be missing; the restore reports missing
blobs instead of failing silently.

---

## 10. Data isolation

| Scope | Rule |
|---|---|
| Workspace | One data root per workspace installation in Phases 02–11 |
| Project | Rows carry `project_id`; all queries filter on it; a test enumerates repositories and asserts a project filter |
| Task | Evidence snapshots prevent cross-task contamination |
| User (Phase 12) | Row-level `owner_id` and `project_member` checks |

Cross-project leakage is a named risk with a test: a repository call without a project
filter fails a lint rule in the data layer.

---

## 11. Failure modes

| Failure | Detection | Behaviour |
|---|---|---|
| Disk full | Preflight free-space check before writes | New tasks blocked, reads continue |
| Corrupt DB | `PRAGMA integrity_check` at start | Refuse to start, offer restore |
| Missing blob | Hash/size check on read | Source marked `MISSING_BLOB`, task continues, UI shows repair |
| Orphan blob | GC sweep with grace period | Deleted after grace |
| WAL growth | Monitor file size | Checkpoint; warn at a threshold |
| Partial write | Atomic replace + fsync | No partial blob is ever visible |

---

## 12. Acceptance tests

| ID | Test | Pass condition |
|---|---|---|
| ST-01 | Blob dedupe | Uploading the same file twice yields one blob and two refs |
| ST-02 | Atomic write | Killing the process mid-write leaves no partial blob visible |
| ST-03 | Immutability | UPDATE on `deliverable_version` and `audit_event` raises |
| ST-04 | Retention job | Expired sources are deleted; audit tombstone remains |
| ST-05 | Restore | A snapshot restores and passes integrity checks |
| ST-06 | Encryption on/off | Both modes store and read correctly; wrong key refuses to boot |
| ST-07 | Disk full | Simulated full disk blocks new tasks and does not corrupt existing data |
| ST-08 | Project isolation | A repository query without a project filter fails the lint test |
| ST-09 | Orphan GC | A blob with zero refs and past grace is deleted; a recent one is kept |
| ST-10 | Audit chain | `audit verify` detects a tampered row |

---

## 13. Open questions

| ID | Question |
|---|---|
| Q-049 | Is encryption-at-rest on by default for a security product, or opt-in for speed? |
| Q-050 | 365 days default retention: too long, too short? |
| Q-051 | Do we need a "portable project export" (task + sources + outputs) for handoff? |
| Q-052 | Should backups be automatic by default, and where do they live? |

---

## 14. Research integration

**Vectors live in the CES database.** sqlite-vec stores float, int8 and binary vectors in
`vec0` virtual tables inside the same SQLite file `[V]`. Metadata columns support
pre-filtering by project and source `[V]`. No extra process, no second backup target.

Constraints recorded as design rules:

- `[ST-11]` sqlite-vec is pinned by exact version; the API is pre-1.0 `[V]`.
- `[ST-12]` Only brute-force search is assumed; no ANN index exists in the released
  version `[V]`. Query cost must be measured before the corpus grows.
- `[ST-13]` Vectors are rebuildable from evidence text and the embedding model record, so
  a vector table is never the only copy of anything.
- `[ST-14]` A BM25 index (FTS5) is always present, so retrieval works with no model.

**Research store.** If Research Intelligence is built, it uses a separate schema in the
same file, with its own retention. It never writes product tables. See
[TECHNOLOGY_DISCOVERY_GRAPH.md](TECHNOLOGY_DISCOVERY_GRAPH.md) §5.

New tests: `ST-11` pinned version check; `ST-12` vector rebuild from text produces equal
nearest neighbours; `ST-13` retrieval works with the embedding model disabled.
