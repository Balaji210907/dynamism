# DYNAMISM — Phase Roadmap

| Field | Value |
|---|---|
| Document | PHASE_ROADMAP.md |
| Version | 1.0.0 (Phase 01) |
| Status | Specified |

---

## 1. How to read this roadmap

- Phases are **dependency-ordered**, not equal in size. Some are weeks, some are months.
- No calendar estimates are given. Hardware, model choice and scope decisions are still
  open, and invented dates would be misinformation.
- A phase starts only when the previous phase's exit criteria are met.
- Each phase produces a working slice, not a pile of scaffolding.
- Security and review are implemented **with** features, not bolted on at the end. They
  appear early as foundations and complete in Phase 11.

```mermaid
flowchart LR
    P1["01 Contracts"] --> P2["02 Local foundation"]
    P2 --> P3["03 Ingestion"]
    P3 --> P4["04 Multimodal"]
    P4 --> P5["05 Evidence (CES)"]
    P5 --> P6["06 Model Router"]
    P6 --> P7["07 Agents + Skills"]
    P7 --> P8["08 Orchestrator"]
    P8 --> P9["09 Deliverables"]
    P9 --> P10["10 Security + Verification"]
    P10 --> P11["11 Review, Export, Frontend"]
    P11 --> P12["12 Evaluation + Deploy"]
```

Note: Phase 06 depends on Phase 02's hardware discovery and on Phase 05's token needs.
Phase 07 needs 06. Phase 09 needs 05 and 06. Phase 10 cuts across 03–09 and closes the
loop. Phase 11 is the first point where the whole journey is usable end to end.

---

## 2. Phase 01 — Product Definition and Engineering Contracts

**Goal:** a complete, consistent, implementation-ready specification.

| Entry | Exit |
|---|---|
| None (first phase) | 20 documents written; diagrams valid; traceability matrix complete; risks and open questions recorded |

**Deliverables:** this documentation set.

**Definition of done:** every document exists, internal links resolve, Mermaid blocks
parse, no document claims an implemented capability, and the completion report states
what is unverified.

**Not in this phase:** code, models, benchmarks, UI.

---

## 3. Phase 02 — Local-First Infrastructure and Foundation

**Status (2026-12-13): complete with conditions.** Gates checked in
[PHASE_02_IMPLEMENTATION_REPORT.md](PHASE_02_IMPLEMENTATION_REPORT.md). Conditions: accept
ADR-034 to ADR-041, accept deferred encryption and browser E2E, keep the model state
honest. Phase 03 may begin.

**Goal:** a running local skeleton with real persistence, security primitives and the
process model — no AI features yet.

| Item | Detail |
|---|---|
| Entry | Phase 01 complete; hardware profile collected (HARDWARE_DISCOVERY_CHECKLIST) |
| Build | Repo layout; Python/FastAPI app; Next.js shell; SQLite + Alembic; blob store; job table and worker; settings; session auth + CSRF; audit table + hash chain; error model; health and hardware endpoints; launcher |
| Testing | Migrations up/down; backup/restore; launcher start/stop; no-network test; immutability triggers; auth and CSRF tests |
| Exit | App starts on a clean machine; project/task CRUD works with real DB; audit records every mutation; backup and restore verified; typecheck and lint green |
| Risks | Windows path and service quirks; SQLite concurrency under the worker |

**Explicitly not yet:** any model, any parsing beyond plain text, any deliverable.

---

## 4. Phase 03 — Universal File and URL Ingestion

**Goal:** text, URLs and the Phase 03 file formats enter the system safely.

| Item | Detail |
|---|---|
| Entry | Phase 02 exit |
| Build | URL validator + safe fetcher (SSRF controls); upload chunking; blob dedupe; parsers for PDF(text), DOCX, PPTX, XLSX, CSV, TXT, MD, JSON, XML, YAML, HTML; ExtractedDocument; hidden-content findings; source/provenance UI; source cards and errors |
| Testing | IN-01..IN-10; golden files per format; bomb guards; canary log test |
| Exit | A mixed task of 8 inputs ingests with correct provenance and visible per-input failures; SSRF suite blocking-green; no content in logs |
| Risks | SSRF edge cases; parser crashes; encoding detection |

---

## 5. Phase 04 — Multimodal Understanding

**Goal:** images, audio and video contribute evidence.

| Item | Detail |
|---|---|
| Entry | Phase 03; at least one OCR and one ASR capable model detected |
| Build | OCR path for images and scanned PDFs; vision captioning; ASR with timestamps; keyframes; media limits; capability-unavailable UX |
| Testing | Fixture image/audio/video; box mapping; transcript timing; no-model path |
| Exit | An image, an audio clip and a video produce located, evidence-ready blocks; absence of a capable model is handled explicitly |
| Risks | Model availability on modest hardware; ASR quality; media size |
| Status | **COMPLETED 2026-12-14.** See `PHASE_04_FINAL_ACCEPTANCE_REPORT.md` |

---

## 6. Phase 05 — Canonical Evidence State

**Goal:** the CES is real, validated and protected.

| Item | Detail |
|---|---|
| Entry | Phase 03 (and 04 for media) |
| Build | Evidence extraction with locations; claim proposal; entity/number/date normalisation; claim-evidence links; contradiction records; CES schema and constraints; FTS5 + sqlite-vec; corrections flow; evidence UI |
| Testing | CES-01..CES-09; public projection property test |
| Exit | Any task produces a CES; every FACT claim has support or `UNSUPPORTED`; projections are deterministic and filtered; immutability enforced |
| Risks | Extraction quality; claim granularity; schema drift |
| Status | **COMPLETE 2026-12-14** for the CES core. FTS5/vector search and disclosure projections deferred (see `PHASE_05_IMPLEMENTATION_REPORT.md` §10) |

---

## 7. Phase 06 — Local Model Router

**Goal:** all inference goes through one gateway, with capability routing and scheduling.

| Item | Detail |
|---|---|
| Entry | Phase 02 hardware profile; Phase 05 token needs known |
| Build | Gateway process; registry and routing YAML; runtime adapters (start with one); capability probes; feasibility and scheduling; context management; fallback; inference log; model management UI; benchmark panel |
| Testing | MR-01..MR-12; import-boundary lint; no-egress test |
| Exit | Agents can request capabilities; routing respects hardware; timeouts and fallbacks recorded; no module outside the gateway imports a runtime |
| Risks | Hardware variance; VRAM estimation error; runtime instability |
| Status | **COMPLETE 2026-12-14** for local text, embeddings and vision registration. Ollama is the runtime (Q-027 answered); `qwen3:4b-instruct-2507-q4_K_M` and `nomic-embed-text` are registered. See `PHASE_06_IMPLEMENTATION_REPORT.md` for the two documented limits |

---

## 8. Phase 07 — Reusable Agent and Skills Framework

**Goal:** versioned agents and skills, with permissions and tests.

| Item | Detail |
|---|---|
| Entry | Phase 06 |
| Build | Agent manifest schema + loader + validator; runtime with limits; context builder with filtering; tool registry; skill manifest + loader; auto-detection; `@` parsing; skills UI; first 5 skills and 3 agents |
| Testing | AG-01..AG-08; SK-01..SK-10 |
| Exit | An agent runs through the router on filtered evidence; explicit skills bind; permissions are enforced; manifests reject unsafe declarations |
| Risks | Prompt quality; over-broad context; skill sprawl |
| Status | **COMPLETE 2026-12-15** — 4 agents, 7 skills, 2 read-only tools, execution history and UI; live local model passed. See `PHASE_07_IMPLEMENTATION_REPORT.md` |

---

## 9. Phase 08 — Multi-Agent Orchestrator

**Goal:** deterministic workflows with parallel steps, retries, cancellation and progress.

| Item | Detail |
|---|---|
| Entry | Phase 07 |
| Build | Workflow definition and state machine; planner (deterministic + validated model plan); step DAG execution; parallel scheduling; progress events; cancel/resume; partial success; gating hooks |
| Testing | Illegal transitions; cancel within a tick; resume after crash; partial success; gate ownership |
| Exit | A multi-source task runs a 6-step workflow with two parallel branches; kill and resume works; an agent cannot change a gate decision |
| Risks | State machine complexity; event ordering; deadlocks |
| Status | **COMPLETE 2026-12-15** — planner, validated DAG executor, parallel branches, retries, timeouts, approval gate, pause/resume/cancel, checkpoints, crash recovery, Workflows UI and benchmark. See `PHASE_08_IMPLEMENTATION_REPORT.md` |

---

## 10. Phase 09 — 165+ Deliverable Engine

**Goal:** a registry-driven catalogue produces real files.

| Item | Detail |
|---|---|
| Entry | Phases 05, 06, 08 |
| Build | Definition schema and loader; content schema; renderer registry (MD, HTML, TXT, JSON, YAML, CSV, XLSX, XML, PDF, DOCX, PPTX, SVG, PNG); first 25 active definitions across families; catalogue and library UI; export preview |
| Testing | DC-01..DC-09; golden renders; integrity reopen |
| Exit | ≥ 25 definitions active with golden renders; the full catalogue of 170 validates; content/render separation proven by a render failure test |
| Risks | Render fidelity; definition quality; long generation times |

---

## 11. Phase 10 — Security, Privacy and Verification

**Goal:** the security model is enforced, not just documented.

| Item | Detail |
|---|---|
| Entry | Phases 05, 08, 09 |
| Build | Classification service; disclosure policies; RBAC/ABAC enforcement; secret/PII/infrastructure scanners; prompt-injection detection; contradiction and evidence verification; quality evaluation; cross-audience leak check; audit UI; fail-closed gates |
| Testing | SEC-01..SEC-20; RV gates that depend on security; property tests |
| Exit | A secret planted in a source never reaches public output; all release gates enforced; scanners tested; audit verify works; every route enforces policy |
| Risks | False positives frustrating users; detector gaps; model-based checks disagreeing |
| Phase 10 status | **Partially implemented.** The backend engines, gate, API, migration and pipeline enforcement exist and are tested. Automatic revalidation on edit, multi-user RBAC and a standalone audit UI remain open. See [PHASE_10_COMPLETION_REPORT.md](PHASE_10_COMPLETION_REPORT.md). |

---

## 12. Phase 11 — Human Review, Approval, Export and Complete Frontend

**Goal:** the whole journey works: compose, run, review, approve, download.

| Item | Detail |
|---|---|
| Entry | Phases 09, 10 |
| Build | Review workspace with sections, diffs, comments, regeneration; version model and approval binding; revocation; export jobs and renderers for media formats; ZIP + manifest; download and history; onboarding and tutorials; settings; full navigation; accessibility pass |
| Testing | RV-01..RV-14; full journey on a clean install; keyboard and screen reader passes |
| Exit | A new user completes a task end to end and downloads an approved file; no deliverable can be exported without approval; versions and audit are correct |
| Risks | Review UX complexity; renderer coverage for media; time to first value |

**Phase 11 is the first release candidate.**

| Item | Detail |
|---|---|
| Phase 11 status | **Partially implemented / not fully verified.** Backend review, versioning, approval binding, revocation, secure export/download and the review/library UI are implemented with tests. Media renderers (audio/video/subtitle/archive/STIX/SQL/notebook/script), version restoration and browser visual/E2E verification remain open. See [PHASE_11_COMPLETION_REPORT.md](PHASE_11_COMPLETION_REPORT.md). |

---

## 13. Phase 12 — Evaluation, Optimisation and Deployment

**Goal:** measurable quality, performance and a repeatable install.

| Item | Detail |
|---|---|
| Entry | Phase 11 release candidate |
| Build | Evaluation harness; benchmarks per model and hardware profile; performance budgets; packaging and installer; multi-user roles if approved; retention automation; docs refresh; upgrade path |
| Testing | Full suite; performance budgets; clean-machine install; upgrade from 0.9 |
| Exit | Install on a clean machine in one step; all budgets recorded; evaluation results published in-repo; known limitations documented |
| Risks | Packaging across OSes; multi-user scope creep; performance on low-end hardware |

---

## 14. Dependency and critical path

```mermaid
flowchart TB
    HW["Hardware profile (02)"] --> ROUTER["Router decisions (06)"]
    PARSE["Parsers (03)"] --> CES["CES (05)"]
    MM["Multimodal (04)"] --> CES
    CES --> AGENTS["Agents (07)"]
    ROUTER --> AGENTS
    AGENTS --> ORCH["Orchestrator (08)"]
    ORCH --> DELIV["Deliverables (09)"]
    CES --> DELIV
    SEC["Security (10)"] --> REVIEW["Review + export (11)"]
    DELIV --> REVIEW
    REVIEW --> EVAL["Evaluation (12)"]
```

**Critical path:** 02 → 03 → 05 → 06 → 07 → 08 → 09 → 10 → 11.
Phase 04 runs in parallel with 05 after 03. Phase 10 work starts during 05 (scanners) and
finishes after 09.

---

## 15. Cross-phase invariants

These must hold at the end of **every** phase:

1. All inference goes through the gateway.
2. No module outside the gateway imports a runtime.
3. Every mutation writes an audit event.
4. Every route calls the policy enforcer.
5. No content in logs.
6. No deliverable is approved without a human.
7. Typecheck, lint and the security suite are green.
8. Docs match the code; a change that alters behaviour updates its document.

---

## 16. Scope control rules

- A phase may not grow by borrowing features from a later phase.
- A feature that cannot meet its security gate ships disabled, not unguarded.
- If a phase slips, cut scope, not tests.
- Any cut is recorded in RISK_REGISTER.md with the user-visible consequence.

---

## 17. Open questions that change the plan

| ID | Question | Effect |
|---|---|---|
| Q-001 | Single-user or multi-user first | Phase 12 scope; possibly Route and identity work in 02 |
| Q-027 | Primary runtime | Phase 06 start |
| Q-045 | Native or LibreOffice rendering | Phase 09/11 effort |
| Q-049 | Encryption default | Phase 02 |
| Q-061 | Is there a target hardware class for the first release? | Phases 04, 06, 12 |

---

## 18. Changes from the research workstream

| Phase | Addition | Why |
|---|---|---|
| 02 | ModelScan and OSV gates in CI; licence gate | Cheap now, expensive later |
| 02 | Context-size and warm-up rules in the Gateway | Prevents silent truncation |
| 03 | Docling plus PaddleOCR behind one `extract()` interface | Single normaliser, swappable |
| 03 | PoC-01 and PoC-09 before the ingestion gate | Evidence before default |
| 04 | sqlite-vec pinned, BM25 always on | Deterministic fallback |
| 05 | Skill routing pipeline and quarantine | Security and explainability |
| 05 | Spotlighting and tool-free reading contexts | Cheap injection defence |
| 06 | PoC-05 renderer fidelity before the export gate | Format defects are visible to users |
| 08 | Optional research collector (GitHub, arXiv) | Only if it serves decisions |
| 12 | Research dashboard, only if still valuable | Avoid building research about research |

PoCs are listed in [PROOF_OF_CONCEPT_BACKLOG.md](PROOF_OF_CONCEPT_BACKLOG.md). No PoC is
run in Phase 01, and no PoC result is assumed before it is measured.

---

## 19. Changes from the chatbot and performance workstream

No phase is added. The assistant is built inside existing phases, because it reuses their
modules. Performance work is a thread through every phase, not a phase at the end.

| Phase | Addition | Gate |
|---|---|---|
| 02 | Stage metrics tables; route and action registry files; feature registry skeleton | Metrics emit for one job; registries validate at build |
| 03 | Per-format extraction timing; cold and warm start recorded | Stage events for parse |
| 05 | Knowledge index build from docs; hybrid retrieval working | Recall@8 baseline recorded |
| 06 | Chat capability, low-priority queue class, prefix layout, keep-alive rules | MR-22..MR-28 tests pass |
| 07 | Assistant agent variants; tool budget; no skill execution in chat | AG-12..AG-14 |
| 08 | Interactive slot reservation; cancellation latency measurement | AC-PF-14 |
| 09 | Assistant panel and page; plan card; task draft parity; tutorial | AC-CH-01..07, 13..15, 18 |
| 10 | Verification explanation; memory policy; adversarial set | AC-CH-08..12, 16..17 |
| 11 | Assistant in review; export explanation; full journey | All AC-CH |
| 12 | Benchmark suite W01–W10; dashboard; regression gates; published report | All AC-PF, thresholds measured |

**Sequencing rule:** the knowledge index (Phase 05) and the action registry (Phase 02) are
the two hard prerequisites. Without them, the assistant would have to invent routes and
answers, which R-018 and R-019 forbid. The assistant therefore cannot ship before both
exist, even if the chat UI is ready earlier.

**Performance is not a Phase 12 feature.** Each phase records its stage timings from the
first working job. A phase that adds a stage without a timing event does not pass its gate.

New open questions that change this plan: Q-123 (read-only assistant earlier), Q-146
(per-machine profile), Q-164 (minimum hardware class).

Documents: [PERFORMANCE_ENGINEERING_STRATEGY.md](PERFORMANCE_ENGINEERING_STRATEGY.md),
[CHATBOT_SYSTEM_ARCHITECTURE.md](CHATBOT_SYSTEM_ARCHITECTURE.md).
