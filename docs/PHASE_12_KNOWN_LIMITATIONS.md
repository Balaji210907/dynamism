# DYNAMISM — Phase 12 Known Limitations

| Field | Value |
|---|---|
| Date | 2026-12-16 |
| Scope | Remaining limitations after Phase 12 evaluation, optimisation, reliability, security and deployment work |

This document lists real limits. None is hidden as a passing gate. Upstream limits from
earlier phases remain recorded in their own reports.

---

## 1. Security and privacy limits

- **No encryption at rest.** SQLite, blobs, logs and backup archives are plain local files
  (ADR-037). Protect the data root and backups with OS permissions or an encrypted volume.
- **No user account management or organisation tenancy UI.** Default is a single local
  principal. Optional `DYNAMISM_SECURITY_PRINCIPALS_JSON` supports static roles/project
  scopes/clearances, and `DYNAMISM_LOCAL_TOKEN` adds a shared-secret gate. No identity
  provider, password reset or multi-tenant administration was added.
- **No network-facing TLS/reverse proxy.** The stack binds only to loopback. Do not expose
  ports 8000/8100/3000. The explicit exposure flag is not a secure internet deployment.
- **No absolute privacy guarantee.** Controlled canary/injection tests pass with 0
  confirmed leaks, but pattern-based sensitive data detection can miss new secret formats,
  and reviewer/export decisions remain human-controlled.
- **Dev-only npm advisories remain.** Full `npm audit` reports 6 advisories in the Vitest
  2.1.9/Vite 5 test chain; production `npm audit --omit=dev` is 0. The available fix
  (Vitest 5.1.2) conflicts with `@types/node@22.10.5` and was not forced.
- **Python vulnerability scanning not run.** No approved CVE scanner (such as pip-audit)
  is installed; `pip check` is clean and metadata licences were reviewed on a best-effort
  basis. Re-scan with an approved tool before distributing outside this machine.
- **Licence review is not legal review.** Registry models are marked Apache-2.0 with
  `licence_review: done`; existing media/speech model assets come from earlier phases.
  Model weight licences were read from model cards/registry, not legal texts.

## 2. Deployment and operations limits

- **No OS service or automatic crash restart.** `start-prod.*` / `stop-prod.*` provide
  deterministic loopback start/stop with PID files. An operator or an external supervisor
  must restart a crashed process. No Windows Service/systemd/container packaging was added.
- **Fixed production ports in scripts.** 8000 API, 8100 gateway, 3000 web. Change scripts
  if the host needs other ports.
- **Platform testing.** Production scripts were verified on Windows 11 with both Git Bash
  and PowerShell. Linux/macOS code paths exist in bash/Python but were not executed here.
- **Cold deep-health diagnostic.** Deep `/api/v1/health` probes the gateway and blob
  storage; it can be slower while the gateway warms up or is down. Use `/health/ready`
  (p50 9.24 ms) for supervision. `check-health.*` timeout is 10 s.
- **Model runtime is external.** Live generation needs local Ollama and installed models.
  If the runtime is missing, generation fails with `MODEL_UNAVAILABLE`; the app stays
  available for existing review/export data and reports models `unavailable`.
- **Single PRAGMA / local SQLite only.** No Postgres clustering, job broker or horizontal
  scaling was added; SQLite remains a single-writer local database.

## 3. Backup and recovery limits

- **No automatic backup schedule, rotation or remote replication.** Operator must schedule
  and copy archives; old backups are not pruned automatically.
- **Backups are unencrypted.** They contain the full local database and blobs; store them
  on protected media.
- **Restore requires stopping the app and worker.** Restoring with `--force` replaces the
  target directory; keep a current copy first.
- **No point-in-time recovery.** A backup is one snapshot; writes after it are lost.
- **Configuration and models are not in the backup.** `.env`, environment variables,
  repository code, model registry and model files must be recovered separately.
- **Online backup concurrency.** The SQLite backup API handles active WAL commits, but
  blob consistency relies on immutable content-addressed files; unusual external file
  tampering during backup is out of scope.

## 4. Evaluation and quality limits

- **Generation quality uses deterministic stub outputs.** Functional quality is measured
  with the labelled mock router so checks are repeatable; real local model output quality
  was not judged by a human panel or an AI judge.
- **Subjective readability, tone and human editing effort are not scored.** Deterministic
  proxies (section presence, word count, audience metadata, validation) are reported.
- **Small quality fixture.** Reference output has 4 factual blocks and 32 words; it is a
  structural fixture, not a long-form document quality study.
- **Real model benchmark is small.** One cold and two warm short prompts on one laptop;
  not a model throughput or quality study.
- **Browser interaction.** Phase 12 relies on existing Next.js tests, typecheck, production
  build and API/E2E journeys; no new manual browser click-through or screenshot pass was
  performed in Phase 12.
- **Single-machine benchmark.** FastAPI TestClient timings exclude TCP/TLS and browser
  rendering; single-run laptop measurements under ~10% are treated as noise.

## 5. Functional and upstream limits

- **21 deliverable definitions remain blocked by design** in the Phase 09 catalogue
  (audio, video, subtitle, archive, STIX, SQL, notebook and script formats). Existing
  production-ready definitions (49) and 15 formats are the supported set.
- **Live gateway E2E test excluded from regression.** `tests/e2e/test_agents_local_inference.py`
  depends on a running local gateway/runtime; live inference is measured separately in
  `benchmarks/run_phase12.py`.
- **Pre-existing Ruff debt.** Before Phase 12 the repository had 46 Ruff findings, mostly
  in tests/benchmark helpers. Phase 12 changed/new files pass Ruff; the old 46 were not
  mass-fixed to avoid unrelated churn.
- **No git repository in this workspace.** Change provenance relies on this report's file
  list, not git commits.
- **Prompt-injection testing is not exhaustive.** The pipeline marks untrusted source
  text and warns, but no pattern list can guarantee detection of every adversarial input.
