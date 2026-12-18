# DYNAMISM — Phase 12 Baseline Audit

| Field | Value |
|---|---|
| Date | 2026-12-16 |
| Scope | Phases 01–11 implementation, tests, performance, security, reliability, deployment |
| Method | Repository inspection, existing reports, test execution, and new Phase 12 measurements |
| Project root | `dynamism/` (not a git repository in this workspace) |

This audit records what existed before Phase 12 changes. Later sections also record the
defects found by Phase 12 tests, because those findings change the baseline assessment.

---

## 1. Implemented capabilities (verified in code and tests)

| Capability | Actual state | Evidence |
|---|---|---|
| Input ingestion | Files, URLs, manual text, multimodal extraction, archives limits | API routes under `apps/api/dynamism/api/v1`, ingestion and understanding tests; Phase 12 scenarios 1–4 and dataset checks |
| Canonical Evidence State | Evidence, claims, quantities, dates, contradictions, revisions, evidence links | `services/ces`, migrations through `c1b8f30d4a62`; CES flow tests |
| Local model routing | Central Model Router and gateway on loopback `127.0.0.1:8100`; one local Ollama runtime | `services/model_gateway/app.py`, `services/models/router.py`, `models/registry.yaml`; gateway live start verified |
| Agents and skills | Versioned agent manifests, deterministic skills, execution records | `agents/`, `skills/`, Phase 07 tests |
| Orchestration | Validated plans, sequential/parallel DAG, approval, retries, lease recovery, cancellation | Phase 08 tests, workflow reliability tests, Phase 12 scenarios 11–16 |
| Deliverable catalogue | 170 definitions (49 production-ready, 100 defined, 21 blocked by design) | `catalog/`, Phase 09 report, catalogue tests |
| Content validation and rendering | Structured content validation, 13 operational renderers, 15 formats, artefact hashing | `services/deliverables`, Phase 09/11 tests, Phase 12 scenario 5/22 |
| Security and privacy | Classification, sensitive detection, audience disclosure, prompt-injection handling, output inspection, fail-closed release gate, CES verification, audit chain, optional static principals and local token | `services/security`, security tests, Phase 12 scenarios 9/10/24 |
| Human review and approval | Review workspace, comments, edits as new version, regeneration, version history, approval bound to `(version_id, content_hash)`, revocation/revalidation | `services/review`, Phase 11 tests, Phase 12 scenarios 17–24 |
| Export | Hash-verified single-file and ZIP export of approved versions, source/policy drift refusal | `services/export`, Phase 11 tests, Phase 12 scenario 22/23 |
| Frontend | Next.js app with projects, tasks, sources, review, deliverables, agents, skills, workflows, assistant, models, settings, help | `apps/web/app`, 20 Vitest tests, typecheck and build |
| Health and observability | Deep `/api/v1/health` and component endpoints; structured JSON logs; request IDs; metrics and stage timings | `api/v1/health.py`, `logging_config.py`, `services/metrics` |

## 2. Incomplete or limited capabilities at baseline

| Item | Status | Impact |
|---|---|---|
| User accounts and organisation tenants | Not implemented | Single local principal by default; optional static `DYNAMISM_SECURITY_PRINCIPALS_JSON` provides roles, scopes and clearance, but no account lifecycle UI |
| Encryption at rest | Not implemented | SQLite, blobs, logs and backups are plain local files; OS user permissions are the boundary (ADR-037) |
| Deferred output formats | 21 catalogue definitions remain blocked by design | Audio, video, subtitle, archive, STIX, SQL, notebook and script renderers are unavailable; no bypass exists |
| Live gateway model test | Excluded from normal regression | `tests/e2e/test_agents_local_inference.py` depends on the local gateway/runtime; live inference is measured by `benchmarks/run_phase12.py` |
| OS process supervision | None at baseline | A crashed process stayed down until manual restart; Phase 12 start scripts add start/stop and PID files, not an OS service or automatic crash restart |
| Backup before Phase 12 | Offline copy instructions only | Online consistent backup was not implemented; Phase 12 adds `scripts/backup_restore.py` and verifies restore |
| Deep health cost | `/api/v1/health` probes gateway, worker, blob walk | Measured p50 415.72 ms with gateway down; not suitable as a fast readiness probe |

## 3. Existing test coverage at baseline

- Phase 11 recorded full Python regression: **413 passed in 500.09 s**, excluding
  `tests/e2e/test_agents_local_inference.py` (environment-dependent live gateway test).
- Phase 10 security report recorded 393 passed before Phase 11 additions.
- Frontend: 4 Vitest files, **20 tests passed**; TypeScript typecheck passed; Next.js
  production build passed.
- Phase 11 acceptance: 7 integration + 9 remediation + 3 E2E journey tests passed.
- Earlier phases cover ingestion, understanding, CES, model router, agents, skills,
  orchestration, deliverables, security and review/export.
- Pre-existing Ruff debt: full-repo Ruff reported 46 errors before Phase 12, mostly in
  tests and benchmark helpers. New/changed Phase 12 files are kept Ruff-clean.

## 4. Baseline performance measurements (2026-12-16, same machine)

From `benchmarks/results/phase12-baseline-20261216T120545Z.json`:

| Measurement | n | p50 (ms) | p95 (ms) |
|---|---:|---:|---:|
| `GET /health` deep, gateway down | 10 | 415.72 | 493.75 |
| `GET /metrics/summary` (4,000 requests + 2,000 stage rows) | 10 | 179.32 | 213.35 |
| `POST /uploads` with 300 existing blobs | 3 | 32.03 | 33.89 |
| Transformation wall (1 deliverable, 3 files, stub) | 3 | 108.43 | 222.74 |
| Security verification (`verify_content`) | 20 | 6.77 | 7.71 |
| Output inspection (markdown) | 50 | 0.26 | 0.27 |
| Release gate composition | 50 | 0.11 | 0.12 |
| Orchestration workflow wall (3 stub tasks, 50 ms delay) | 2 | 368.16 | 396.60 |
| Review workspace | 5 | 39.14 | 98.57 |
| Approve | 1 | 59.25 | 59.25 |
| Export 3 formats | 1 | 38.05 | 38.05 |
| Download exported file | 3 | 23.98 | 24.31 |
| Live local model cold call | 1 | 7687.31 | — |
| Live local model warm calls | 2 | 761.88 (p50) | — |

Baseline benchmark wall time: 35.26 s; throughput 553.37 transformations/min (stub),
916.6 worker jobs/min; failure rate 0.0; retry rate 0.0; export success rate 1.0.

## 5. Baseline resource consumption

| Resource | Baseline value |
|---|---|
| Hardware | Windows 11, 24 logical CPUs, 24,280 MB RAM, NVIDIA RTX 5060 Laptop GPU 8151 MB VRAM |
| Software | Python 3.12.10, Node.js v24.20.0, SQLite via SQLAlchemy 2.0.36, Ollama local |
| Benchmark process peak RSS | 234.1 MB |
| Benchmark process CPU time | 21.25 s (60.3% of one core) |
| Tracemalloc peak | 55.13 MB |
| Storage growth during generation | 118,723 B |
| Data directory after runs | 220,221 B; database 2,146,304 B |
| GPU VRAM after benchmark | 6292 MB used of 8151 MB |
| Disk free before Phase 12 work | about 627 GB |

Model runtime limits at baseline: registry `max_concurrent: 1`, queue depth 16;
orchestrator default max parallel tasks 2, max tasks 8.

## 6. Security and privacy gaps found at baseline

1. **CES verification crash (fixed in Phase 12).** `verify_content` selected
   `(ClaimEvidence, Claim)` rows and accessed attributes on the tuple. Any task with real
   CES claim-evidence links raised `AttributeError` instead of returning a verification
   result. This blocked verification integrity for normal CES-built tasks. Fixed in
   `services/security/verification.py` and covered by a regression test.
2. **Production frontend dependency advisories (fixed in Phase 12).** `next@15.1.6`
   reported 1 critical, 2 high and bundled `postcss`/`sharp` advisories through
   `npm audit --omit=dev`. Updated `next` to `15.5.31`, overrode Next's nested
   `postcss` to `8.5.23`, and updated direct `postcss` to `8.5.23` and `vitest` to
   `2.1.9`. Production audit is now 0 vulnerabilities.
3. **Residual dev-only advisories.** The full npm audit (including test tooling) still
   reports 6 advisories in the Vitest 2.x/Vite chain. The available fix is Vitest 5.1.2,
   a major upgrade with a peer conflict against `@types/node@22.10.5`; it is out of
   Phase 12 scope and documented as a limitation. Test tooling is not part of the running
   production stack.
4. **No encryption at rest and no multi-user account system.** This is unchanged from
   Phase 02/10 decisions. The deployment stays loopback-only and single-user by default;
   optional static principals and local token exist. No absolute privacy claim is made.
5. **No secrets in logs verified.** Phase 12 security test confirms the local token canary
   is absent from readiness/deep-health responses and JSON logs.

## 7. Reliability weaknesses found at baseline

1. **Fresh-start worker race (fixed in deployment scripts).** Starting API and worker
   together against a new data directory caused `table agent already exists` in the
   worker while the API was running Alembic migrations. `scripts/start-prod.*` now waits
   for API `/health/ready` before starting the worker.
2. **Gateway launch command was wrong in existing docs (fixed).** The documented
   `uvicorn services.model_gateway.app:app` failed because the module exposes
   `create_app()` and a `main()` entry point, not a module-level `app`. Correct command:
   `python -m services.model_gateway.app`. Scripts and `LOCAL_DEPLOYMENT.md` are fixed.
3. **Cold deep-health diagnostic timeout.** `scripts/check-health.*` used a 5 s timeout;
   immediately after cold start the deep health call can exceed 5 s while the gateway
   warms. Timeout increased to 10 s. Fast supervision should use `/health/ready`.
4. Existing suites cover worker process kill/restart, lease expiry, retry, cancellation,
   model unavailability, duplicate submission keys and event reconnection. Phase 12 adds
   focused tests for verification with CES links and failed-upload cleanliness.

## 8. Deployment readiness at baseline

| Item | Baseline state | Phase 12 action |
|---|---|---|
| Setup/dependency scripts | `setup`, `dev`, `test`, `migrate`, `check-health` for Windows and bash | Kept unchanged except health timeout |
| Production start/stop | Not present | Added `start-prod.ps1`, `stop-prod.ps1`, `start-prod.sh`, `stop-prod.sh` |
| Model gateway startup | Not included in `dev` scripts; documented command was incorrect | Production scripts start it with `python -m services.model_gateway.app` |
| Fast readiness | Not present | Added `GET /api/v1/health/ready` |
| Backup/restore | Offline copy procedure only; no verification | Added online SQLite snapshot + blob archive utility with verify/restore |
| Loopback enforcement | Implemented in config and gateway | Preserved; production scripts bind only 127.0.0.1 |
| Frontend production build | Worked with Next 15.1.6 | Rebuilt and tested with Next 15.5.31 |

## 9. Unresolved dependencies and upstream conditions

- Phase 06/07 local inference requires Ollama and installed models. At audit time Ollama
  was running on 127.0.0.1:11434 with `qwen3:4b-instruct-2507-q4_K_M` and
  `nomic-embed-text`; no new models were downloaded in Phase 12.
- Phase 09 deferred renderers remain unresolved by design; 21 formats stay blocked.
- Phase 10 account/tenant and encryption-at-rest limits remain open; they are not
  bypassed and are recorded in `PHASE_12_KNOWN_LIMITATIONS.md`.
- The live gateway E2E test remains dependent on a running local gateway/runtime and is
  excluded from the normal regression command; live inference is separately verified in
  the Phase 12 benchmark.
- The project is not a git repository in this workspace, so no git history or clean-tree
  evidence is available.

**Conclusion:** Phases 01–11 are implemented with the documented limits above. Two
actual defects in verification and deployment were found and fixed in Phase 12. The
remaining upstream limits are explicit and do not hide failed requirements.
