# DYNAMISM — Phase 12 Backup and Recovery

| Field | Value |
|---|---|
| Date | 2026-12-16 |
| Utility | `scripts/backup_restore.py` (Python standard library only) |
| Backup format | `dynamism-backup/1` ZIP archive with `manifest.json` |
| Restoration test | **PASS** — automated test + live CLI backup/verify/restore verified |

---

## 1. What the backup contains

The backup is one ZIP archive. It records a consistent snapshot of:

| Item | Included | Notes |
|---|---|---|
| SQLite metadata database (`dynamism.db`) | Yes | Snapshot made with the SQLite online backup API; includes committed WAL content; checked with `PRAGMA integrity_check` |
| Uploaded source blobs (`blobs/sha256/...`) | Yes | Content-addressed files copied recursively |
| Derived previews/artifacts (`blobs/derived/...`) | Yes | Included by default; can be omitted with `include_derived=False` in the API |
| Projects, tasks, sources, CES evidence, claims, contradictions | Yes | Stored in the SQLite snapshot |
| Deliverables, versions, approvals, review records | Yes | Stored in the SQLite snapshot |
| Export records and audit records | Yes | Stored in the SQLite snapshot |
| Manifest with SHA-256 hashes and sizes | Yes | `manifest.json` inside the archive |
| Logs and staging temp files | No | Logs are operational; temp files are transient |
| Model/runtime files and `.env` secrets | No | Configuration is environment/repository state; secrets are not copied into backups |

The archive stores plain bytes. It is **not encrypted**; protect the archive with OS
permissions and, where needed, an approved encrypted volume or container.

## 2. Online consistency

The utility opens the SQLite source read-only and uses `sqlite3.Connection.backup()` to
copy committed pages (including WAL commits) into a clean snapshot file. It then runs
`PRAGMA integrity_check` on the snapshot before writing the archive. Blobs are immutable
once written, so copying them while the app runs does not change their content.

**Important:** The restore procedure expects the app and worker to be stopped before
restoring into the live data directory. Backups can run while the app is active, but a
restore should be an exclusive operation.

## 3. Commands

```bash
cd dynamism

# Create backup (default: <data-dir>/backups/dynamism-backup-<timestamp>.zip)
.venv/Scripts/python.exe scripts/backup_restore.py backup \
  --data-dir "C:/path/to/dynamism-data" \
  --output "D:/safe/dynamism-backup.zip"

# Verify manifest hashes, sizes and SQLite integrity
.venv/Scripts/python.exe scripts/backup_restore.py verify --backup "D:/safe/dynamism-backup.zip"

# Restore into a new/empty data directory
.venv/Scripts/python.exe scripts/backup_restore.py restore \
  --backup "D:/safe/dynamism-backup.zip" \
  --target "C:/path/to/new-data-dir"
```

Exit code 0 means success; JSON summary is printed. Non-zero exit prints an error in JSON.

## 4. Integrity verification

`verify` and every `backup`/`restore` command perform these checks:

1. Archive is a valid ZIP and contains `manifest.json` with format
   `dynamism-backup/1`.
2. Every manifest path is safe (no absolute path, drive prefix or `..`).
3. All listed files exist, have the expected byte size and match their SHA-256 hash.
4. Database snapshot passes SQLite `PRAGMA integrity_check = ok`.

The restore also extracts into a temporary sibling directory, verifies hashes and SQLite
integrity again, then moves the directory into place. It refuses a non-empty target unless
`--force` is given. `--force` deletes the existing target, so keep a current copy first.

## 5. Tested results (2026-12-16)

### Automated test — `tests/integration/test_phase12_backup_restore.py`

- Created a real app database with a project and task and stored a content-addressed blob.
- `backup_data` produced a verified archive with `sqlite_integrity = ok` and file count 1.
- `verify_backup` reported `verified = true`, matching database SHA-256.
- `restore_backup` restored the DB and blob, preserved project/task rows and blob bytes;
  started a new real app on the restored data directory and served the restored project.
- Restore to a non-empty target without force was refused with a clear error.
- A tampered archive was rejected by verification.
- Result: part of **5 passed in 18.12 s** for the Phase 12 test set.

### Live CLI test — running production stack on a fresh data directory

1. `start-prod.sh --skip-build` started gateway/API/worker/web; readiness and deep health
   were `ok`; a project `Phase 12 production smoke` was created.
2. `backup` produced a 20,489-byte archive containing the 917,504-byte database snapshot
   (`database_sha256 = 454365a39c...`), `sqlite_integrity = ok`, `verified = true`.
3. `verify` returned the same database hash and `verified = true`.
4. `restore` to a sibling target returned `sqlite_integrity = ok`, `verified = true`.
5. Opening the restored database showed `PRAGMA integrity_check = ok` and the project row
   `('Phase 12 production smoke',)`.
6. `stop-prod.sh` closed all ports. Temporary test data was removed after the test.

### Full recovery check

- Restored data directory is usable by the app (automated test).
- SQLite schema/migrations are not altered by backup/restore.
- No backup or restore step silently creates an empty database on failure.

## 6. Backup frequency options

No backup scheduler was added. Recommended operator policy:

| Event | Suggested backup |
|---|---|
| Before every upgrade, migration or dependency change | Required verified backup |
| Before policy/classification changes | Verified backup |
| Daily or after important review/approval work | Local timestamped backup; copy off-machine |
| Before restoring over existing data | Keep a copy of the current data directory |

Default output location is `<data dir>/backups/` when `--output` is omitted. Copy archives
to a separate location or encrypted volume that follows the organisation's data-handling
rules. Old backups are not automatically deleted.

## 7. Restore procedure

1. Stop the running stack (`stop-prod.ps1` / `stop-prod.sh`) and confirm ports 8000, 8100
   and 3000 are closed.
2. Keep a copy of the current data directory if it contains data you may need.
3. Verify the backup archive with `backup_restore.py verify`.
4. Restore into a new empty directory, or use `--force` only after stopping the app and
   keeping a copy. **Never** force-restore over a live data directory.
5. Point `DYNAMISM_DATA_DIR` at the restored directory (or replace the existing directory
   while stopped).
6. Start the stack with `start-prod.*`. If the backup is from an older schema, startup
   migrations bring it to head.
7. Run `check-health.*` and open the web app to confirm projects, review records and
   exports are present. Re-run a small search/download check.
8. Verify model/runtime configuration separately: models and `.env` are not in the backup.

## 8. Recovery limitations and data retention

- **Restore downtime:** restore is an offline procedure; writes made after the snapshot
  are lost unless separately captured.
- **No encryption:** backup archives are plain ZIP files; use OS/volume protection.
- **No automatic backup rotation or remote replication:** operator responsibility.
- **No point-in-time recovery:** one snapshot represents the state at backup time.
- **Derived artifacts:** included by default, so restored exports/previews remain
  available; excluding them is possible only through the Python API option.
- **Retention:** the app does not automatically delete user data. Staging `.part` files
  older than one hour are swept at startup; JSONL logs rotate at 5 MB with 3 files.
  Backups are never auto-deleted by this utility.
- **Configuration:** environment variables, `.env`, model files and model registry are
  not in the backup; recover them from your deployment configuration and repository.

**Conclusion:** Backup creation, hash/integrity verification, and restoration were
actually tested, including opening the restored data with the real application. Backup
support is claimed only for the tested local data set.
