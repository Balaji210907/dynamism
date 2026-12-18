# DYNAMISM — Access Control Specification (Phase 10)

---

## 1. Current principal model

Phase 02 ships one local principal, `prf_local`. The Phase 10 engine keeps that model but
strengthens its interface:

- `Principal` carries an identifier, display name, optional `project_scope` and a fixed
  `allowed_actions` set.
- `PolicyEnforcer.enforce(action, project_id=...)` is called by every route.
- Absent permission means deny. An out-of-scope project returns
  `PROJECT_SCOPE_DENIED`; a missing action returns `FORBIDDEN`.

## 1a. Role principals and token authentication

The seven phase-brief roles now exist as deterministic action sets in
`ROLE_ACTIONS` (`services/security/policy.py`). A role receives exactly its listed
actions; there is no implicit grant.

| Role | Can write content | Approve release | Change security policy | Read clearance |
|---|---|---|---|---|
| administrator | yes | yes | yes | RESTRICTED |
| owner | yes | yes | no | CONFIDENTIAL |
| security_officer | no | no | yes | RESTRICTED |
| reviewer | no | yes | no | CONFIDENTIAL |
| contributor | yes | no | no | INTERNAL |
| viewer | no | no | no | INTERNAL |
| export_approver | no | yes | no | CONFIDENTIAL |

A registry entry may set `clearance` to `PUBLIC`, `INTERNAL`, `CONFIDENTIAL` or
`RESTRICTED`. It cannot exceed `RESTRICTED`: credential protection is not a read level.
The local principal holds `RESTRICTED`.

When `DYNAMISM_SECURITY_PRINCIPALS_JSON` is empty, the single local principal keeps its
existing all-actions behaviour. When it is set, every API request must send
`Authorization: Bearer <token>` and is resolved to one principal:

```json
[{"id": "prf_rev", "name": "Reviewer", "role": "reviewer",
  "tenant": "tnt_a", "projects": ["prj_a"], "clearance": "CONFIDENTIAL",
  "token_sha256": "<sha256 hex>"}]
```

- Tokens are compared as SHA-256 digests with a constant-time compare; a raw token is
  never stored or logged.
- A missing, unknown or malformed token returns `401 UNAUTHORIZED`. There is no fallback
  to the local principal.
- A malformed registry fails closed: every request is refused until the configuration
  is valid.
- `tenant` is the outer ABAC boundary. A tenant principal may only reach projects whose
  `project.tenant_id` matches. The effective project scope is the tenant's projects,
  narrowed by `projects` when given. The project list, artifact list and version list
  apply the same scope.
- `clearance` limits reads inside an allowed project. Evidence, claims, artifacts,
  artifact previews, deliverable versions and the security detail route refuse a
  resource above the caller's clearance with 403 `FORBIDDEN` ("Clearance denied"). Lists
  omit those resources rather than returning them.
- `projects` is the ABAC scope. A resource in another project returns
  `PROJECT_SCOPE_DENIED`, even when the caller knows the object id.
- Every refused action writes one `access.denied` audit row with the principal id, the
  action and the project id only.

This is authentication and authorisation for the API, not an account system. Account
creation, password reset, role administration and organisation tenants remain Phase 12
work; the enforcement interface does not change when they arrive.

## 2. Actions

| Area | Actions |
|---|---|
| Projects and tasks | `project:read/write/delete`, `task:read/write/start/cancel` |
| Files and evidence | `file:read/write`, `evidence:read/write`, `claim:review` |
| Models | `model:read`, `model:admin` |
| Assistant | `assistant:read/write` |
| Agents and skills | `agent:read/run/admin`, `skill:read/admin` |
| Workflows | `workflow:read/write/approve/cancel` |
| Deliverables | `deliverable:read/write` |
| Settings and audit | `settings:read/write`, `audit:read`, `metrics:read` |
| Security | `security:read`, `security:write`, `release:approve` |

## 3. Attribute evaluation

The effective decision uses:

1. The principal's action set.
2. The project scope, if one is set.
3. The resource's project from the database row.
4. For release: classification, audience ceiling, approval state and stored gate result.

## 4. Route enforcement evidence

| Route group | Actions | Test |
|---|---|---|
| `/security/*` reads | `security:read` and project scope | `test_security_findings_are_project_scoped` |
| `/security/*` revalidate | `security:write` and project scope | `test_clean_transformation_passes_and_is_downloadable` |
| `/artifacts/{id}/download` | `file:read` + stored gate result + clearance | Gate integration tests; `test_scenario_4_a_foreign_project_cannot_download_an_artifact`; `test_evidence_and_artifacts_above_clearance_are_refused` |
| `/evidence/*`, `/claims/*` | `evidence:read` + project scope + clearance | `test_evidence_and_artifacts_above_clearance_are_refused`; `test_clearance_limits_classified_reads` |
| `/projects` list | `project:read` + effective project scope | `test_project_list_hides_projects_outside_the_principal_scope` |
| Token principal resolution | every route | `test_token_registry_matches_hashes_and_refuses_unknown_tokens`, `test_refused_action_writes_an_identifier_only_audit_row` |
| Role action sets | every route | `test_every_role_is_default_deny` |
| `/transformations` | `deliverable:write`, `workflow:write`, `agent:run`, `task:read` | Existing Phase 09 test |
| All other routes | Existing action per route | Existing Phase 02–09 security tests |

## 4a. Tenant boundary

The `project` table has a `tenant_id` column (default `tnt_local`, migration
`c2d3e4f5a6b7`). A tenant principal is resolved to its tenant's project ids before any
route check, so every existing project-scoped query and every list is inside the tenant.
A project created by a tenant principal is stored in that tenant. There is no API that
sets a foreign tenant.

Test: `test_tenant_principals_are_isolated` (tenant A cannot read or list tenant B).

## 5. Default deny and failure

If a permission check cannot be evaluated, the route raises. There is no "allow on
error" branch. A missing artifact security state is treated as PENDING and download is
refused.

## 6. Known limitations

- No user accounts, sessions or per-user passwords. Tokens are configured statically.
- No multi-tenant organisation table. Project scope stands in for tenant isolation.
- Role administration is a Phase 12 item. Roles are configuration, not database rows.
- The local single-user mode has no authentication by design (loopback-only default).
