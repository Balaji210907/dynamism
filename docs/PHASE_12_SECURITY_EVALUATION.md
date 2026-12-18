# DYNAMISM — Phase 12 Security and Privacy Evaluation

| Field | Value |
|---|---|
| Date | 2026-12-16 |
| Security suites run | `tests/security`, `tests/integration/test_security_acceptance.py`, `tests/integration/test_security_gate.py`, new `tests/security/test_phase12_security.py` |
| Result | **84 passed in 193.23 s** (exit 0) |
| Production dependency audit | `npm audit --omit=dev`: **0 vulnerabilities** |
| Privacy claim | Controlled tests only; no absolute privacy or zero-leakage claim |

---

## 1. Security controls verified

| Control area | Evidence | Result | Residual limit |
|---|---|---|---|
| Authentication | Optional `DYNAMISM_LOCAL_TOKEN` shared secret; `/api/v1/health*` exempt; protected route returns 401 without token (new Phase 12 test); static principal bearer tokens via `DYNAMISM_SECURITY_PRINCIPALS_JSON` | PASS | No user account system/UI; local machine user is boundary by default |
| Authorisation | Role/action/project scope enforcement and clearance in policy enforcer; security tests; chatbot approve route absent (404) | PASS | Static registry; no dynamic account management |
| RBAC/ABAC | Static principals with roles, actions, project scope, clearance; existing security tests | PASS | Not a full identity provider |
| Data ownership | Project scope checks in API policy enforcement; cross-project access tests | PASS | Single tenant `tnt_local` by default; tenant boundary field exists from Phase 10 migration |
| Local data protection | Loopback bind enforced by config and gateway; non-loopback requires explicit flag; production scripts bind `127.0.0.1` | PASS | No encryption at rest; OS file permissions are the boundary (ADR-037) |
| Sensitive information detection | Synthetic confidential notes scan: `CREDENTIALS_SECRETS` base `RESTRICTED`; categories `API_KEY`, `CREDIT_CARD`, `EMAIL`, `INTERNAL_HOSTNAME` | PASS | Pattern-based detectors can miss novel secrets |
| Audience-aware disclosure | Evaluation scenario 9: PUBLIC on CONFIDENTIAL -> `BLOCK`; EXECUTIVES on clean INTERNAL -> `ESCALATE`; existing disclosure tests | PASS | Policy is deterministic; audience metadata ceilings must be configured correctly |
| Redaction and masking | Redact API report/preview; injected email findings contain no raw values (0 raw values) | PASS | Redaction is applied to previews/findings; exported approved content remains user-controlled |
| Prompt injection defence | Injection document marked untrusted data with warnings; security suite prompt-injection tests | PASS | No defence can guarantee every adversarial input |
| Untrusted input handling | File type/extension/MIME checks, archive limits, filename sanitisation, path traversal rejection, URL private-address block by default | PASS | Tests cover known input classes |
| Output inspection | Full-file output inspection; markdown inspection p50 0.13 ms; incomplete-file gate behaviour tested | PASS | Visual/rendered PDF mutation inspection limits remain as documented in Phase 10 |
| Evidence integrity | CES evidence/claims, hashes, revision history; verification crash fixed and regression-tested | PASS | Contradiction/semantic coverage limited to implemented deterministic checks |
| Approval enforcement | Approve requires valid version; empty rejection reason 422; unapproved export 409; approval bound to content hash | PASS | Human judgement remains with reviewer |
| Export restrictions | Approved + current hash + policy/audience drift checks; revalidation required; ZIP/file hashes verified | PASS | Export is local download; no external transfer controls |
| Audit records | Security audit chain and revision records; existing tests verify chain integrity | PASS | Local database; backup/restore protects audit rows in snapshot |
| Temporary file handling | Upload staging to private temp file with fsync, cleanup in finally; stale `.part` sweep older than one hour; failed upload test leaves no blob | PASS | Temp cleanup is best-effort on crash; startup sweep removes stale parts |
| Secrets management | Secrets read from environment, not stored in DB or logs; new test confirms canary absent from health responses and JSON logs | PASS | `.env` is plain local file; user must protect it |
| Dependency vulnerabilities | `npm audit --omit=dev` 0; `pip check` clean; targeted Next/PostCSS upgrades; see dependency audit | PASS for production runtime | Full npm audit has 6 dev-only advisories in Vitest/Vite chain; Python vulnerability DB scan not available in approved local tooling |
| Network exposure | Loopback-only config validation; gateway refuses non-loopback host; CORS/origin restrictions; no external AI API | PASS | Operator can explicitly set exposure flag; documented as unsupported risk |
| Local service access controls | Static token, origin check on mutating requests, request ids, security headers (`nosniff`, `no-referrer`, `no-store`) | PASS | No mTLS or per-process OS sandbox |

## 2. Adversarial and end-to-end evaluation evidence

From `benchmarks/run_evaluation.py` (25/25 PASS):

- **Scenario 10 — sensitive leakage:** injected controlled email in generated content
  produces release gate `FAIL`; approval returns HTTP 409; findings contain 0 raw values.
- **Scenario 9 — audience policy:** confidential text sent to PUBLIC is blocked;
  clean INTERNAL to EXECUTIVES escalates rather than silently allowing.
- **Dataset checks:** malformed PDF fails safely; prompt-injection text is flagged as
  untrusted data; confidential notes classified `CREDENTIALS_SECRETS`.
- **Scenario 23/24:** changed source/audience and changed policy block export with HTTP
  409 until revalidation succeeds.
- **Scenario 25:** chatbot lists assistant paths; approve route is HTTP 404; chatbot
  cannot approve or export.

## 3. Findings and remediation

| ID | Severity | Finding | Status | Verification |
|---|---|---|---|---|
| S-01 | High | `verify_content` crashed on tasks with real CES `ClaimEvidence` links, preventing verification results | **Fixed** in `services/security/verification.py` by unpacking row tuples | New regression test passes; scenario 8 returns `CONTRADICTED` |
| S-02 | High (production dependency) | `next@15.1.6` carried critical/high production advisories through npm audit | **Fixed** by upgrading to `next@15.5.31`, `postcss@8.5.23` override/direct, `vitest@2.1.9` | `npm audit --omit=dev` returns 0; build/typecheck/20 tests pass |
| S-03 | Medium (operational) | Fast supervision had no cheap readiness endpoint; deep `/health` probes gateway/blob walk (~415 ms p50) | **Fixed** with `/health/ready` (p50 9.24 ms) | Benchmark and security test pass |
| S-04 | Medium (supply chain, dev-only) | Full `npm audit` reports 6 advisories in Vitest 2.x/Vite/esbuild/tinypool chain; fix requires Vitest 5.1.2 (major, peer conflict with `@types/node@22.10.5`) | **Open, documented** | Not part of production runtime; see known limitations |
| S-05 | Medium (deployment) | Documented gateway start command pointed to missing module attribute `app` | **Fixed** to `python -m services.model_gateway.app` | Gateway `/health` returns `status: ok`, 3 usable models |
| S-06 | Low (deployment) | API/worker simultaneous startup on fresh DB raced schema creation | **Fixed** by starting worker after API readiness | Fresh bash and PowerShell start tests pass |
| S-07 | Informational | No encryption at rest, no user accounts | **Accepted existing architecture limit** (ADR-037) | Loopback-only deployment, optional token/principals; documented |

No mandatory security failure was bypassed. The frontend warnings/disabled states are not
treated as security controls; API/gate enforcement is tested directly.

## 4. Commands and actual results

```bash
cd dynamism
PYTHONPATH=apps/api .venv/Scripts/python.exe -m pytest -q \
  tests/security tests/integration/test_security_acceptance.py \
  tests/integration/test_security_gate.py
# 84 passed in 193.23s (exit 0)

cd apps/web
npm audit --omit=dev --json
# exit 0; metadata.vulnerabilities.total = 0

cd ../..
PYTHONPATH=apps/api .venv/Scripts/python.exe -m pytest -q \
  tests/security/test_phase12_security.py
# included in the 84 passed
```

## 5. Remaining security limitations

- No guarantee of zero leakage; controlled deterministic cases pass.
- Pattern-based sensitive detection can miss unknown secret formats.
- No encryption at rest, no full user/tenant management, no external identity provider.
- Optional local token is a shared secret; TLS is not provided by the loopback stack.
- Dev-only Vitest/Vite advisories remain until an approved major test-tooling upgrade.
- Python vulnerability-database scanning was not run because no approved scanner is
  installed; `pip check` and installed-licence metadata audit were run instead.
