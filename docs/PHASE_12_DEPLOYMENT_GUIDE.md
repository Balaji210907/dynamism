# DYNAMISM — Phase 12 Deployment Guide

| Field | Value |
|---|---|
| Date | 2026-12-16 |
| Deployment model | One local machine, one local user, four loopback processes |
| Tested OS | Windows 11 (bash scripts via Git Bash and PowerShell scripts via Windows PowerShell) |
| Verified result | Fresh data directory start, readiness, deep health, web HTTP 200, stop, backup/restore all passed |

---

## 1. Architecture preserved

No cloud hosting, container platform or external AI API was added. Deployment keeps:

- FastAPI backend on `127.0.0.1:8000`
- Background worker (`python -m dynamism.worker`), no listening port
- Local Model Gateway on `127.0.0.1:8100`, routing to local Ollama on `127.0.0.1:11434`
- Next.js web app on `127.0.0.1:3000`
- SQLite metadata DB and content-addressed blobs under the local data root

All network binds are loopback. The gateway refuses non-loopback hosts. The API config
also refuses non-loopback `DYNAMISM_API_HOST` unless `DYNAMISM_ALLOW_NETWORK_EXPOSURE=true`
(explicit risk acceptance, not recommended).

## 2. Prerequisites

- Windows 11 (validated), Python 3.12, Node.js 24.x, npm, SQLite (bundled with Python)
- Local Ollama runtime and approved models already installed, for live generation:
  `qwen3:4b-instruct-2507-q4_K_M`, `nomic-embed-text` (no model downloads happen in
  deployment scripts)
- Repository at `dynamism/` with `.venv/` created by setup script
- Optional local `.env` in repository root for environment overrides

## 3. First-time reproducible setup

```powershell
cd dynamism
.\scripts\setup.ps1
```

or on bash:

```bash
cd dynamism
./scripts/setup.sh
```

The setup scripts create the virtual environment, install pinned Python requirements and
install frontend dependencies. Database migrations run automatically when the API/worker
starts (`ensure_database` -> Alembic upgrade head + local profile seed). To run migrations
explicitly, use `.\scripts\migrate.ps1` (or `scripts/migrate.ps1`).

Fresh deployment check: start with an empty `DYNAMISM_DATA_DIR`; the API creates the
schema, directories (`tmp`, `logs`, `backups`, `blobs`) and local profile on first start.

## 4. Environment configuration

| Variable | Default | Notes |
|---|---|---|
| `DYNAMISM_DATA_DIR` | `%LOCALAPPDATA%\Dynamism` (Windows) or OS app-data path | Database `dynamism.db`, `blobs/`, `tmp/`, `logs/`, `backups/` live here; set a dedicated directory for production or tests |
| `DYNAMISM_API_HOST` | `127.0.0.1` | Must be loopback unless exposure flag is explicitly accepted |
| `DYNAMISM_API_PORT` | `8000` | Production scripts currently pin 8000 |
| `DYNAMISM_WEB_ORIGIN` | `http://127.0.0.1:3000` | Allowed CORS origin |
| `DYNAMISM_GATEWAY_URL` | `http://127.0.0.1:8100` | API client target |
| `DYNAMISM_GATEWAY_HOST` / `DYNAMISM_GATEWAY_PORT` | `127.0.0.1` / `8100` | Used by gateway `main()`; host must be loopback |
| `DYNAMISM_LOG_LEVEL` | `INFO` | `DEBUG/INFO/WARNING/ERROR/CRITICAL` |
| `DYNAMISM_LOCAL_TOKEN` | unset | Optional shared-secret gate for non-health API routes |
| `DYNAMISM_SECURITY_PRINCIPALS_JSON` | unset | Optional static principals with roles, project scope and clearance |
| `DYNAMISM_ASSISTANT_PROVIDER` | `router` | Local model router; mock is test-only |
| `DYNAMISM_ORCHESTRATOR_PLANNER` | `auto` | `auto` or `deterministic` |
| `DYNAMISM_ORCHESTRATOR_MAX_PARALLEL_TASKS` | `2` | Bounded concurrency; do not raise blindly on low-memory hosts |
| `DYNAMISM_URL_ALLOW_PRIVATE_ADDRESSES` | `false` | Test-only escape hatch; keep false in production |
| `DYNAMISM_ALLOW_NETWORK_EXPOSURE` | `false` | Do not enable without TLS/reverse-proxy and risk acceptance |

Model registry limits (`models/registry.yaml`): `max_concurrent: 1`, `queue_depth: 16`,
interactive/normal/batch deadlines. No model is loaded by more than one request at a time.

## 5. Reproducible production start and stop

### Windows PowerShell

```powershell
cd dynamism
.\scripts\start-prod.ps1 -Build        # first time or after frontend changes
# Later starts can use:
.\scripts\start-prod.ps1 -SkipBuild
.\scripts\check-health.ps1
.\scripts\stop-prod.ps1
```

### Bash (Git Bash on Windows, or Linux/macOS shell)

```bash
cd dynamism
./scripts/start-prod.sh --build        # first time or after frontend changes
./scripts/start-prod.sh --skip-build   # later starts
./scripts/check-health.sh
./scripts/stop-prod.sh
```

Startup order implemented by both scripts:

1. Build frontend if `.next/BUILD_ID` is missing or `--build`/`-Build` is given.
2. Start gateway (`python -m services.model_gateway.app`) and API (`uvicorn
   dynamism.main:app --app-dir apps/api`).
3. Wait for `GET /api/v1/health/ready` HTTP 200.
4. Start worker (`python -m dynamism.worker --poll-interval 1`) and web (`next start`).
5. Wait for web HTTP response on `127.0.0.1:3000`.
6. On failure, stop started processes and print the log directory.

The API is waited on before the worker because concurrent schema setup on a brand-new
SQLite file previously caused a worker `table agent already exists` race.

Logs are written to `<data dir>/logs/<name>.out.log`, `<name>.err.log`, plus JSONL API
logs (`api.jsonl`). PID files are in `.run/`. Stop scripts read only those PIDs and kill
the process tree; they do not kill unrelated processes.

### Verified deployment test (2026-12-16)

Using temporary `DYNAMISM_DATA_DIR` and `--skip-build` after a successful production build:

- Bash `start-prod.sh`: started gateway/API/worker/web; `/health/ready` returned
  `{"status":"ready","application":"available",...}`; `/api/v1/health` returned
  `application: available`, status `ok` with database/storage/worker/models all `ok`
  (3 usable models); web returned HTTP 200; stop script closed all ports.
- PowerShell `start-prod.ps1 -SkipBuild`: same four processes started; readiness ready;
  deep health all `ok`; web HTTP 200; `stop-prod.ps1` stopped all four PIDs and ports
  were closed.
- Project creation through live API succeeded (`POST /api/v1/projects` HTTP 201).

## 6. Health checks and observability

| Endpoint / tool | Purpose |
|---|---|
| `GET /api/v1/health/ready` | Fast readiness for supervision (DB + staging write + free disk > 16 MB); HTTP 200/503; p50 9.24 ms in benchmark |
| `GET /api/v1/health` | Deep diagnostics: database, storage usage/free, worker heartbeat, model gateway/models; returns `ok`/`degraded`/`unavailable` per component |
| `GET /api/v1/health/{database,storage,worker,models}` | Component detail |
| `scripts/check-health.ps1` / `.sh` | Deep health summary; exit non-zero if application unavailable; 10 s curl/request timeout for cold gateway warm-up |
| `GET /api/v1/metrics/summary` | Request/stage metrics (p95 etc.); optimized in Phase 12 |
| `<data dir>/logs/api.jsonl` | Structured request/error logs with request ids; no tokens or bodies; rotated 5 MB, 3 files |

Use `/health/ready` for process supervision. Deep `/health` may be slower while the
gateway warms up or is down; a missing model is reported `unavailable` and never healthy.

## 7. Upgrade procedure

1. Stop the stack with `stop-prod.*`.
2. Create and verify a backup (see `PHASE_12_BACKUP_AND_RECOVERY.md`).
3. Update application code and dependency lock files. Run `scripts/setup.*` if Python
   requirements changed; run `npm install`/build in `apps/web` if frontend changed.
4. Start the API first (or the full stack with `start-prod`). Alembic migrations run on
   startup; existing data is upgraded in place.
5. Run `check-health.*` and smoke-test the web app. Keep the backup until verification
   passes.

## 8. Rollback procedure

1. Stop the stack.
2. Restore the previous application code/release (including prior `package.json` and
   lockfile if frontend changed).
3. If the database schema migrated incompatibly, restore the verified pre-upgrade backup:
   `python scripts/backup_restore.py restore --backup <archive.zip> --target <data-dir> --force`
   (stop all processes first; keep a copy of current data).
4. If only code rolled back and schema is backwards-compatible, keep the database; do not
   restore an older backup unless needed, to avoid losing newer user data.
5. Start the stack and run health checks.

## 9. Backup and recovery pointer

Use `scripts/backup_restore.py` for online SQLite snapshot + blobs + manifest hashes and
verified restore. Full procedure, limitations and tested commands are in
`PHASE_12_BACKUP_AND_RECOVERY.md`.

## 10. Deployment limitations

- No Windows service, systemd unit, container image or process supervisor auto-restart
  was added. Scripts provide deterministic start/stop, not crash auto-healing.
- Ports 8000/8100/3000 are fixed in the production scripts; change scripts only if the
  local machine needs different ports.
- Bash script tested in Git Bash on Windows 11; Linux/macOS paths are implemented but not
  run in this environment.
- No TLS/reverse proxy is configured. Do not expose loopback services to a network.
- Local model inference requires Ollama and installed models outside the app process; the
  API correctly reports model unavailability if they are missing.
