# DYNAMISM — Troubleshooting

| Field | Value |
|---|---|
| Document | TROUBLESHOOTING.md |
| Phase | 02 |

---

## The header says "API unavailable"

**Cause:** the API process is not running, or it is on another port.

```powershell
.\scripts\check-health.ps1
```

If it fails, start the API window (`.\scripts\dev.ps1`) and read its output. A failed
startup prints a validation error or a traceback; fix that first.

## The API refuses to start with "not a loopback address"

`DYNAMISM_API_HOST` is set to something other than `127.0.0.1`, `localhost` or `::1`.
Either unset it or set `DYNAMISM_ALLOW_NETWORK_EXPOSURE=true` if you accept the risk.
Phase 02 has no multi-user authorisation.

## Every request returns 401

`DYNAMISM_LOCAL_TOKEN` is set. Send it:

```powershell
curl -H "X-Dynamism-Token: <token>" http://127.0.0.1:8000/api/v1/projects
```

The browser does not send this header by default, so either clear the variable for local
use or add the token to the client in a later phase.

## A mutating request returns 403 "Origin rejected"

The request came from an origin other than `DYNAMISM_WEB_ORIGIN`. Open the app at the
configured URL (`http://127.0.0.1:3000` by default), not via a different host name.

## A task stays Queued

No worker is running or the worker crashed. Check `/api/v1/health/worker`; a heartbeat
older than 60 s reports `degraded`.

```powershell
$env:PYTHONPATH = "apps/api"
.\.venv\Scripts\python.exe -m dynamism.worker
```

## A task fails with FILE_MISSING

A file input references a blob that is no longer on disk. Re-upload the file, create a
new task, and start it again. The old task keeps the failure record on purpose.

## "database is locked"

Two writers overlap longer than the 5 s busy timeout. Usually a second worker or a manual
script holds a write transaction. Keep one worker per database and stop stray processes.
The metrics writer never joins a task transaction, so normal operation does not cause
this.

## Migrations fail with "Can't locate timezone: UTC"

This happened on a Windows machine without the IANA tz database when Alembic's
`timezone` option was set. The project removed that option; keep
`database/alembic.ini` free of `timezone = UTC`.

## Migration says the database is not up to date

Run:

```powershell
.\scripts\migrate.ps1
```

If a migration was edited after it was applied, restore the backup and re-apply. Do not
edit an applied migration in place; add a new one.

## `npm run dev` cannot find modules

```powershell
cd apps\web
npm install --no-audit --no-fund
```

The lockfile is committed; use `npm ci` on a clean checkout.

## `next build` fails with `Cannot find module './<hash>.js'` or `/_document`

A `next dev` process was writing to `.next` while the build ran, or it left child
processes behind after its window closed. This is a stale build cache, not a code error.

```powershell
Get-NetTCPConnection -LocalPort 3000 | Select-Object OwningProcess
Stop-Process -Id <pid> -Force
cd apps\web
Remove-Item -Recurse -Force .next
npm run build
```

Stop the dev server before a production build. `scripts\test.ps1` does not stop it for you.

## The web build fails on types

```powershell
cd apps\web
npm run typecheck
```

Fix the reported file. Do not disable strict mode.

## Uploads are rejected with 415

The extension is not accepted, or the bytes do not match the extension. Phase 02 checks
magic bytes for PDF, PNG, JPEG, ZIP-based Office formats, WAV/WebP, MP3 and WebM. A file
named `.pdf` that is not a PDF is rejected.

## Uploads are rejected with 413

The file exceeds `DYNAMISM_MAX_UPLOAD_MB` (200 by default) or the workspace cap.

## Model status is Unavailable

Expected. No runtime is installed and `models/registry.yaml` has no models. Do not add a
fake entry to make the badge green; the gateway reports what it can verify.

## The assistant replies "[MOCK PROVIDER]"

Expected in Phase 02. The provider is deterministic and labelled. Real local inference is
Phase 06 work.

## Port already in use

```powershell
Get-NetTCPConnection -LocalPort 8000 | Select-Object OwningProcess
Stop-Process -Id <pid>
```

Change the port with `DYNAMISM_API_PORT` and set `DYNAMISM_WEB_ORIGIN` to match the web
origin, not the API port.

## Logs

`<data root>/logs/api.jsonl`. Each line is JSON. Content is never logged; only ids,
paths, durations and codes.
