# DYNAMISM — Development Setup (Windows 11)

| Field | Value |
|---|---|
| Document | DEVELOPMENT_SETUP.md |
| Phase | 02 |
| Verified on | Windows 11 build 26300, Git Bash, PowerShell 5.1 |
| Time | ~5 minutes on this machine after downloads |

---

## 1. Prerequisites

| Tool | Minimum | Check |
|---|---|---|
| Python | 3.12 | `python --version` |
| Node.js | 20 | `node --version` |
| npm | 10 | `npm --version` |
| Git | any recent | `git --version` |

Docker is not needed. No model is downloaded in Phase 02.

## 2. First setup

Open PowerShell in the repository root (`dynamism/`):

```powershell
.\scripts\setup.ps1
```

The script:

1. checks Python and Node;
2. creates `.venv`;
3. installs `apps/api/requirements-dev.txt`;
4. runs `npm install` in `apps/web` (lockfile committed);
5. copies `.env.example` to `.env` if `.env` is absent;
6. applies database migrations.

If PowerShell blocks scripts:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup.ps1
```

Git Bash equivalent:

```bash
./scripts/setup.sh
```

## 2a. Local media and vision models (Phase 04)

Installing the Python packages is not enough: the models are separate files, downloaded
once, on purpose. The application never downloads a weight by itself, and
`models/whisper/`, `models/vision/` and `models/diarization/` are gitignored.

```bash
.venv/Scripts/python.exe -m pip install -r apps/api/requirements-media.txt
# GPU build of PyTorch when an NVIDIA card is present (8 GB or more):
.venv/Scripts/python.exe -m pip install --index-url https://download.pytorch.org/whl/cu128 torch
# Without a CUDA card, use the CPU index instead of cu128.

.venv/Scripts/python.exe scripts/fetch_asr_model.py                 # 75 MB, MIT
.venv/Scripts/python.exe scripts/fetch_diarization_models.py        # 34 MB, MIT + Apache-2.0
.venv/Scripts/python.exe scripts/fetch_vision_model.py              # 3.6 GB, Apache-2.0
```

Every model is optional. Without one, the capability probe reports the missing model and
the understanding run stores an `unavailable` observation instead of guessing. To check
what is installed:

```bash
curl http://127.0.0.1:8000/api/v1/multimodal/adapters
```

`visual_semantics.device` reports `cuda` or `cpu`; `DYNAMISM_VLM_DEVICE=auto` picks CUDA
when PyTorch sees a device. Set `DYNAMISM_VISION_ENABLED=false` or
`DYNAMISM_DIARIZATION_ENABLED=false` to turn a model off.

## 3. Run the stack

```powershell
.\scripts\dev.ps1
```

Three windows start: API (`:8000`), worker, web (`:3000`). The script waits for the
health endpoint and prints the result.

| URL | Purpose |
|---|---|
| http://127.0.0.1:3000 | Web app |
| http://127.0.0.1:8000/api/docs | OpenAPI docs (Swagger UI) |
| http://127.0.0.1:8000/api/v1/health | Component health |

Stop a process by closing its window. Nothing is installed as a service.

## 4. Run the checks

```powershell
.\scripts\test.ps1
```

Runs, in order: Python lint, Python tests, frontend typecheck, frontend tests, frontend
build. It stops at the first failure. Git Bash: `./scripts/test.sh`.

Individual commands:

```powershell
$env:PYTHONPATH = "apps/api"
.\.venv\Scripts\ruff.exe check apps services tests benchmarks scripts
.\.venv\Scripts\python.exe -m pytest -q
Push-Location apps\web; npm run typecheck; npm test; npm run build; Pop-Location
```

## 5. Migrations

```powershell
.\scripts\migrate.ps1              # upgrade to head
.\scripts\migrate.ps1 -Down        # downgrade one revision
.\scripts\migrate.ps1 -Revision base
```

The API and the worker also run `upgrade head` at startup. An out-of-date database is
therefore upgraded automatically; the scripts exist for explicit control and rollback.

## 6. Local inference (Phase 06)

Install Ollama once, then pull the two registered models:

```powershell
winget install --id Ollama.Ollama -e
ollama pull qwen3:4b-instruct-2507-q4_K_M   # chat, 2.5 GB, Apache-2.0
ollama pull nomic-embed-text                # embeddings, 274 MB, Apache-2.0
```

Start the gateway (it binds loopback only):

```powershell
$env:PYTHONPATH = "apps/api"
.\.venv\Scripts\python.exe -m services.model_gateway.app
```

Check it:

```powershell
Invoke-RestMethod http://127.0.0.1:8100/health | ConvertTo-Json -Depth 4
```

The models are declared in `models/registry.yaml`. The gateway never downloads one. With
no gateway or no model, the model page and the assistant report `UNAVAILABLE`; the
assistant returns `503 MODEL_UNAVAILABLE` instead of inventing an answer.

Run the live acceptance tests and the benchmark:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/e2e/test_router_local_inference.py -q
$env:PYTHONPATH = "apps/api;."
.\.venv\Scripts\python.exe benchmarks/run_router.py
```

## 7. Useful environment variables

Copy `.env.example` to `.env` and edit. The API reads `.env` from its working directory;
the scripts set the important values already. Never commit `.env`.

Common ones:

```text
DYNAMISM_DATA_DIR=C:\path\to\data
DYNAMISM_LOCAL_TOKEN=optional-local-token
DYNAMISM_API_PORT=8000
```

Full list: [ENVIRONMENT_VARIABLES.md](ENVIRONMENT_VARIABLES.md).

## 8. First-run checklist

- [ ] `scripts\setup.ps1` completed without errors
- [ ] `scripts\dev.ps1` printed `API: ok` or `API: degraded`
- [ ] `/settings` shows database `ok` and worker `ok`
- [ ] Create a project, then a task, then start it; status reaches `Plan ready`
- [ ] `/assistant` replies with a `[MOCK PROVIDER]` label
- [ ] Model status is `Unavailable` (correct, no model registered)
- [ ] `scripts\test.ps1` ends with `All checks passed.`

## 9. Specialist agents and skills (Phase 07)

The app loads agent manifests from `agents/*.yaml` and skill packages from
`skills/*/skill.yaml` at startup. Enable/disable choices are stored in
`<data_dir>/agent_state.json`. One Alembic migration adds the `agent_execution` table;
the API upgrades on startup or run `./scripts/migrate.ps1`.

Open `/agents` to inspect an agent contract, choose a project task, get optional skill
suggestions, run one agent and inspect its execution record. Open `/skills` to search,
filter, inspect and enable/disable skills (needs `skill:admin`). The Chat Workspace has
a **Run specialist agent** panel that uses the same backend runtime after explicit user
selection.

Verify Phase 07:

```powershell
$env:PYTHONPATH = "apps/api;."
.\.venv\Scripts\python.exe -m pytest tests/unit/test_agents_unit.py tests/integration/test_agents_api.py tests/integration/test_agents_features.py tests/integration/test_agents_acceptance.py tests/security/test_agents_security.py -q
.\.venv\Scripts\python.exe -m pytest tests/e2e/test_agents_local_inference.py -q   # needs the installed local model
.\.venv\Scripts\python.exe benchmarks/run_agents.py
.\.venv\Scripts\python.exe docs/tools/validate_docs.py
```

There is no agent queue in Phase 07: individual execution is synchronous. A missing
local model or capability returns `BLOCKED` (`CAPABILITY_UNAVAILABLE` or
`MODEL_UNAVAILABLE`), never a mock or fabricated answer. External skills stay
quarantined. See [PHASE_07_IMPLEMENTATION_REPORT.md](PHASE_07_IMPLEMENTATION_REPORT.md).

## 10. Human review, approval and export (Phase 11)

The API applies migration `d7e8f9a0b1c2` at startup (or run `./scripts/migrate.ps1`). Open
`/review` to see versions awaiting human review, then open a version to inspect content,
evidence, verification, security gates, comments, versions and export.

Verify Phase 11:

```bash
PYTHONPATH=apps/api .venv/Scripts/python.exe -m pytest tests/integration/test_review_export.py -q
cd apps/web && npm run typecheck && npx vitest run && npm run build
```

Optional full backend suite:

```bash
PYTHONPATH=apps/api .venv/Scripts/python.exe -m pytest -q
```

Notes:

- Generated versions start as `AWAITING_HUMAN_REVIEW`; generation is never approval.
- Export requires an approved latest version and fresh security gates. Browser downloads
  go to the browser's download folder only.
- The default local principal has `RESTRICTED` clearance; `CREDENTIALS_SECRETS` content
  requires a principal with sufficient clearance (`DYNAMISM_SECURITY_PRINCIPALS_JSON`).
- Deferred audio/video/subtitle/archive/STIX/SQL/notebook/script renderers remain blocked
  and are not offered for export.
- No browser E2E/visual suite exists yet (ADR-041); component and API tests cover the
  review workspace logic. See [PHASE_11_TESTING_REPORT.md](PHASE_11_TESTING_REPORT.md).
