# DYNAMISM — AI Transformation Workspace

> An evidence-controlled, privacy-first, local AI transformation platform that converts
> information into multiple audience-specific deliverables through coordinated specialist
> agents, reusable skills and verifiable workflows.

**Core principle:** We do not just transform content. We protect the truth while transforming it.

---

## Status

| Item | Value |
|---|---|
| Current phase | **Phase 12 — Evaluation, Performance Optimisation & Production Deployment** |
| Phase 01 | Complete: specifications, research, ADRs, traceability |
| Phase 02 | Complete with conditions. See [the report](docs/PHASE_02_IMPLEMENTATION_REPORT.md). |
| Phase 05 | Complete: canonical evidence state. See [the report](docs/PHASE_05_IMPLEMENTATION_REPORT.md). |
| Phase 06 | Complete: local inference on Ollama. See [the report](docs/PHASE_06_IMPLEMENTATION_REPORT.md). |
| Phase 07 | Complete: 4 specialist agents, 7 reusable skills, controlled tools and individual execution with records. See [the report](docs/PHASE_07_IMPLEMENTATION_REPORT.md). The Agent and Skills pages loaded in a local browser; a full click-through was not done. |
| Phase 08 | Complete: multi-agent orchestrator with validated plans, DAG execution, approval, checkpoints and restart recovery. See [the report](docs/PHASE_08_IMPLEMENTATION_REPORT.md). |
| Phase 10 | Complete: deterministic classification, sensitive detection, audience disclosure, full-file output inspection, CES verification, a fail-closed release gate, privacy-safe security events and access-denial audit, role/token principals with tenant, project scope and clearance, stale-decision refusal, migrations `b9c6d7e8f0a1` and `c2d3e4f5a6b7`, security API and artifact security indicators. Full suite: 393 passed. See [the report](docs/PHASE_10_COMPLETION_REPORT.md). Review, editing and export are Phase 11. |
| Phase 09 | Complete: 170-definition deliverable catalogue (49 production ready, 100 defined, 21 blocked), structured content generation, 15 real output formats through 13 operational renderers, content and artefact validation, exports through the Deliverables and Output Library pages. Audio, video, subtitle, archive, STIX, SQL, notebook and script formats stay blocked until Phase 11. See [the report](docs/PHASE_09_IMPLEMENTATION_REPORT.md). |
| Application code | Running local app: FastAPI, Next.js, SQLite, worker, model gateway with a real router, Agent Library and Skills Library |
| Phase 11 | **Complete.** Review queue and workspace (`/review`, `/review/[versionId]`), evidence/verification/security inspection, comments, edit creating a new validated version with re-render and security recheck, linked full/section regeneration appending version N+1 (section mode preserves other sections), version history/compare, backend-enforced approval bound to `(version_id, content_hash)`, revocation/revalidation, secure single-file and ZIP export with integrity checks and download events, Output Library filters/review links, dashboard real output count, Help, nav/notification count, and chatbot review/export explanation with `/review` navigation. Migrations `d7e8f9a0b1c2` and `e9f0a1b2c3d4`. See [the implementation report](docs/PHASE_11_IMPLEMENTATION_REPORT.md), [test report](docs/PHASE_11_TEST_REPORT.md) and [acceptance report](docs/PHASE_11_ACCEPTANCE_REPORT.md). Deferred Phase 09 renderers and draft XML/JPEG definitions remain unavailable by design. |
| Phase 12 | **Complete.** Functional and output-quality evaluation (25/25 journeys, 4/4 dataset checks), reproducible benchmark framework with baseline/optimised measurements, measured optimisation of metrics summary (−71.3% p50) and upload capacity walk (−46.0% p50), cheap `/health/ready` endpoint, reliability/security verification (84 security tests passed; production npm audit 0 vulnerabilities), verified local production start/stop scripts for PowerShell and bash, online SQLite+blob backup/verify/restore tested, dependency/licence audit and 12 Phase 12 reports. Full suite: **418 passed**; frontend 20 passed, typecheck and build pass. See [final acceptance report](docs/PHASE_12_FINAL_ACCEPTANCE_REPORT.md). |
| Tests | Regression suite: see [PHASE_12_FINAL_ACCEPTANCE_REPORT.md](docs/PHASE_12_FINAL_ACCEPTANCE_REPORT.md) (full suite excluding only the environment-dependent live local-model gateway test). **418 passed in 519.42 s**; Phase 12 evaluation 25/25; security suites 84 passed; frontend 20 passed; typecheck and production build pass. |
| AI inference | Local only, one router, Ollama on loopback. Two approved models installed: `qwen3:4b-instruct-2507-q4_K_M` and `nomic-embed-text` |
| Assistant | Streams real answers from the local model; every reply carries its provider. It can explain agents and runs one only by explicit user choice |
| Agents and skills | Agents and skills are versioned contracts; model-assisted work uses only the Model Router and returned evidence ids are validated |
| Deliverables | Implemented in Phase 09 for the 49 production-ready definitions and 15 formats; Phase 11 adds human review, approval and secure export for those rendered formats. Generation is not approval. |

A feature is listed as available only when code and a passing test back it. The
implementation report states what is missing, and every UI page for a later phase says so
in plain words.

---

## What DYNAMISM is

DYNAMISM accepts information from three first-class input methods — URLs, typed prompts
and uploaded files — in any mix, then:

1. Ingests and normalises every input through one pipeline.
2. Extracts content per format and preserves provenance.
3. Builds a **Canonical Evidence State (CES)**: claims, evidence, sources, locations,
   entities, numbers, units, dates, contradictions and confidence.
4. Classifies content and applies audience-specific disclosure policy.
5. Routes every AI call through the **local Model Router**.
6. Runs specialist **agents** that use reusable **skills** under a deterministic
   **Transformation Orchestrator**.
7. Produces one or more **deliverables** from a registry of 165+ output types.
8. Runs automated **verification** (evidence, contradiction, privacy, quality).
9. Requires **human review and approval** before export.
10. Exports approved files locally, with a version history and an audit trail.

## What DYNAMISM is not

- Not a thin wrapper around a cloud AI API. No external inference is allowed.
- Not a general-purpose chatbot. There is a conversational assistant, but it is an entry
  point to the task engine. The unit of work is still a task with sources, evidence and
  deliverables, and the assistant cannot approve or export.
- Not a prompt library. Agents and skills are versioned software contracts.
- Not a claiming system. AI output never becomes "approved" or "verified fact" by itself.

---

## Repository layout (target, built over phases 02–11)

```text
dynamism/
├── apps/
│   ├── web/                 # Next.js + TypeScript frontend
│   └── api/                 # FastAPI application (the single backend entry point)
├── services/                # internal modules of apps/api, separable later
│   ├── ingestion/  parsing/  model_gateway/  orchestration/
│   ├── verification/  security/  review/  export/
├── agents/                  # agent manifests + implementations
├── skills/                  # skill manifests + implementations
├── core/
│   ├── evidence/  schemas/  policies/  provenance/
├── catalog/
│   ├── inputs/  outputs/  templates/
├── models/
│   ├── registry.yaml  routing.yaml  evaluations/
├── workers/                 # background job runners
├── database/                # migrations, seeds
├── tests/  benchmarks/  infrastructure/  docs/
```

The layout exists now for Phase 02, with two documented adjustments: tooling is
`venv` + pip + npm (ADR-034), and tests live in `tests/` as specified. Details:
[`docs/REPOSITORY_ARCHITECTURE.md`](docs/REPOSITORY_ARCHITECTURE.md).

---

## Documentation

Start at [`docs/README.md`](docs/README.md) for the reading order and the document map.

Quick links:

- [Development setup](docs/DEVELOPMENT_SETUP.md)
- [Rebuild local environment after clone](docs/REBUILD_LOCAL_ENV.md), including the Python environments, model weights and database that are too big for GitHub
- [Phase 02 implementation report](docs/PHASE_02_IMPLEMENTATION_REPORT.md)
- [Product requirements](docs/PRODUCT_REQUIREMENTS.md)
- [System architecture](docs/SYSTEM_ARCHITECTURE.md)
- [Security and privacy](docs/SECURITY_AND_PRIVACY_ARCHITECTURE.md)
- [Model router](docs/MODEL_ROUTER_SPECIFICATION.md)
- [Evidence and data model](docs/EVIDENCE_AND_DATA_MODEL.md)
- [Human review and export specification](docs/HUMAN_REVIEW_AND_EXPORT_SPECIFICATION.md)
- [Human review workflow](docs/HUMAN_REVIEW_WORKFLOW.md)
- [Approval and versioning](docs/APPROVAL_AND_VERSIONING_SPECIFICATION.md)
- [Export and download](docs/EXPORT_AND_DOWNLOAD_SPECIFICATION.md)
- [Frontend architecture](docs/FRONTEND_ARCHITECTURE.md) and [design system notes](docs/FRONTEND_DESIGN_SYSTEM.md)
- [User guide](docs/USER_GUIDE.md)
- [Phase 11 implementation report](docs/PHASE_11_IMPLEMENTATION_REPORT.md)
- [Phase 11 test report](docs/PHASE_11_TEST_REPORT.md)
- [Phase 11 acceptance report](docs/PHASE_11_ACCEPTANCE_REPORT.md)
- [Phase 11 known limitations](docs/PHASE_11_KNOWN_LIMITATIONS.md)
- [Phase 12 final acceptance report](docs/PHASE_12_FINAL_ACCEPTANCE_REPORT.md)
- [Phase 12 deployment guide](docs/PHASE_12_DEPLOYMENT_GUIDE.md)
- [Phase 12 backup and recovery](docs/PHASE_12_BACKUP_AND_RECOVERY.md)
- [Phase 12 known limitations](docs/PHASE_12_KNOWN_LIMITATIONS.md)
- [Phase roadmap](docs/PHASE_ROADMAP.md)
- [Requirement traceability matrix](docs/REQUIREMENT_TRACEABILITY_MATRIX.md)
- [AI chatbot specification](docs/AI_CHATBOT_PRODUCT_SPECIFICATION.md)
- [Performance engineering strategy](docs/PERFORMANCE_ENGINEERING_STRATEGY.md)

## Rules that apply to every phase

1. All inference is local, through the Model Router. No exceptions.
2. Every generated factual claim is traced to evidence, or marked unsupported.
3. Human approval is mandatory before export.
4. Protected evidence never reaches an agent that does not need it.
5. Required security checks that cannot run block release (fail closed).
6. Every manual edit creates a new version. Approval does not transfer to it.
7. Do not claim a capability works without an automated test that shows it works.

## License

Unresolved. Recorded in [`docs/RISK_REGISTER.md`](docs/RISK_REGISTER.md) and
[`docs/ARCHITECTURE_DECISION_RECORDS.md`](docs/ARCHITECTURE_DECISION_RECORDS.md) (ADR-019).
