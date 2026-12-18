# DYNAMISM — Local Deployment

| Field | Value |
|---|---|
| Document | LOCAL_DEPLOYMENT.md |
| Deployment model | One machine, one local user, four loopback processes |
| Status | Implemented and exercised in Phase 02 |

---

## 1. What is deployed

| Process | Command | Port |
|---|---|---|
| API | `python -m uvicorn dynamism.main:app --app-dir apps/api` | 8000 |
| Worker | `python -m dynamism.worker` | none |
| Web | `npm run start` (after `npm run build`) | 3000 |
| Gateway (optional) | `python -m services.model_gateway.app` | 8100 |

The API and worker run migrations at startup, so a fresh data directory becomes usable
without extra steps.

## 2. Production-style run

```powershell
# Build the frontend once
cd apps\web
npm run build
cd ..\..

# API
$env:PYTHONPATH = "apps/api"
.\.venv\Scripts\python.exe -m uvicorn dynamism.main:app --host 127.0.0.1 --port 8000 --app-dir apps/api

# Worker (second terminal)
$env:PYTHONPATH = "apps/api"
.\.venv\Scripts\python.exe -m dynamism.worker

# Web (third terminal)
cd apps\web
npm run start
```

## 3. Health and readiness

| Endpoint | Meaning |
|---|---|
| `GET /api/v1/health` | Application plus every subsystem, in one object |
| `GET /api/v1/health/database` | SQLite reachable |
| `GET /api/v1/health/storage` | Storage writable, free space |
| `GET /api/v1/health/worker` | Heartbeat age |
| `GET /api/v1/health/models` | Gateway and registered models |

The application reports `application: available` when the database works. Subsystems
report `ok`, `degraded` or `unavailable` separately. A missing model never makes the app
look healthy.

`scripts\check-health.ps1` exits non-zero when the application is unavailable.

## 4. Data locations

| Data | Location |
|---|---|
| Database | `<data root>/dynamism.db` |
| Blobs | `<data root>/blobs/sha256/...` |
| Staging | `<data root>/tmp` (swept at startup for files older than one hour) |
| Logs | `<data root>/logs/api.jsonl` (rotated at 5 MB, 3 files) |
| Backups | `<data root>/backups` |

`<data root>` defaults to `%LOCALAPPDATA%\Dynamism` and is overridable with
`DYNAMISM_DATA_DIR`.

## 5. Backup

The supported procedure is an offline copy:

1. Stop the API and the worker.
2. Copy `dynamism.db`, `dynamism.db-wal`, `dynamism.db-shm` (if present) and `blobs/`.
3. Store the copy outside the data root.

An online copy of a WAL database without the `-wal` file can lose recent commits. The
app does not claim an online backup API in Phase 02. This is recorded as a limitation.

## 6. Restore

1. Stop all processes.
2. Replace the data root contents with the backup.
3. Start the API. Migrations bring an older schema to head.
4. Run `scripts\check-health.ps1` and open `/settings`.

Blob integrity is verified on read only by size in Phase 02; full SHA-256 verification on
restore is Phase 03 work.

## 7. Upgrade

1. Stop the processes.
2. Pull the new code and run `scripts\setup.ps1` (it re-installs dependencies).
3. Start the API; migrations run automatically.
4. Run `scripts\test.ps1`.

## 8. Security posture of this deployment

- All sockets bind to `127.0.0.1`. A non-loopback bind requires explicit consent.
- There is no user account system in Phase 02. The machine user is the security boundary.
- An optional `DYNAMISM_LOCAL_TOKEN` adds a shared-secret gate for the API.
- Mutating requests with a foreign `Origin` are rejected.
- Secrets are read from the environment, never written to the database.
- Encryption at rest is **not** implemented. SQLite is stored as plain bytes. ADR-037
  records this and the Phase 12 decision point.

Do not expose port 8000 or 8100 to a network. If you must, set a token, use a reverse
proxy with TLS and understand that Phase 02 has no multi-user authorisation model.

## 9. Known limits

| Limit | Effect |
|---|---|
| Postgres not supported | SQLite only; a repository layer exists but no dialect abstraction is tested |
| One writer | Long write transactions block other writers; busy timeout is 5 s |
| No process supervisor | A crashed process stays down until restarted by hand |
| No auto-update | Upgrades are manual |
| 200 MB per upload, 50 GB workspace | Configurable |
