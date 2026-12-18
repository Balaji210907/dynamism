# DYNAMISM — Requirement Traceability Matrix

| Field | Value |
|---|---|
| Document | REQUIREMENT_TRACEABILITY_MATRIX.md |
| Version | 1.0.0 (Phase 01) |
| Status | Specified |
| Purpose | Prove that every requirement has a home, a test and a phase |

---

## 1. How to read this matrix

Each requirement row has:

- **Source:** where it comes from (`R-` product requirement, `C` capability, `S` master
  prompt section, `D` design decision).
- **Spec:** the document that defines it.
- **Test:** the acceptance test ID that will prove it.
- **Phase:** when it is built.
- **Phase 01 status:** `DOCUMENTED` (specified and validated in Phase 01) or
  `OPEN` (needs a decision).

No row is `IMPLEMENTED`. No code exists.

---

## 2. Non-negotiable requirements (R-001..R-015)

| ID | Requirement | Spec | Test | Phase | P01 status |
|---|---|---|---|---|---|
| R-001 | Local inference only | MODEL_ROUTER §2, SECURITY §2 | MR-02 | 06 | DOCUMENTED |
| R-002 | Single Model Router gateway | MODEL_ROUTER §2 | MR-01 | 06 | DOCUMENTED |
| R-003 | Three first-class inputs, mixable | INPUT_INGESTION §3–7 | IN-07 | 03 | DOCUMENTED |
| R-004 | Full source provenance | EVIDENCE §3.1 | CES-06 | 03/05 | DOCUMENTED |
| R-005 | CES separate from interpretation | EVIDENCE §1–2 | CES-02 | 05 | DOCUMENTED |
| R-006 | Claims linked to evidence or marked | EVIDENCE §3.2 | CES-01 | 05 | DOCUMENTED |
| R-007 | Audience outputs filtered from CES | SECURITY §5 | SEC-05 | 05/10 | DOCUMENTED |
| R-008 | Deterministic policy decides release | SECURITY §4, HUMAN_REVIEW §7 | RV-02 | 10/11 | DOCUMENTED |
| R-009 | Human approval mandatory | HUMAN_REVIEW §1 | RV-01 | 11 | DOCUMENTED |
| R-010 | Edits create versions; approval binds | HUMAN_REVIEW §4 | RV-03, RV-05 | 11 | DOCUMENTED |
| R-011 | Local download, single and ZIP | HUMAN_REVIEW §6 | RV-10 | 11 | DOCUMENTED |
| R-012 | Audit on every protected change | SECURITY §11 | SEC-13 | 02 | DOCUMENTED |
| R-013 | Operational data local by default | STORAGE §1 | ST-06 | 02 | DOCUMENTED |
| R-014 | Fail-closed release | SECURITY §6 | RV-09 | 10/11 | DOCUMENTED |
| R-015 | No claim without a test | TESTING §1 | doc check | all | DOCUMENTED |

---

## 3. Product capabilities (C01..C32)

| ID | Capability | Spec | Acceptance test | Phase | P01 status |
|---|---|---|---|---|---|
| C01 | Multi-source ingestion | INPUT_INGESTION §2–7 | IN-07 | 03 | DOCUMENTED |
| C02 | Source identity and provenance | INPUT_INGESTION §3.1 | IN-02, IN-09 | 03 | DOCUMENTED |
| C03 | Format extraction | INPUT_INGESTION §6 | IN-05 | 03 | DOCUMENTED |
| C04 | Multimodal extraction | INPUT_INGESTION §6.2 | Phase 04 gate | 04 | DOCUMENTED |
| C05 | Source understanding | AGENT §5.1, EVIDENCE §3 | CES-01 | 05 | DOCUMENTED |
| C06 | Local Model Router | MODEL_ROUTER (all) | MR-01..MR-12 | 06 | DOCUMENTED |
| C07 | Registry and hardware discovery | MODEL_ROUTER §5, HARDWARE (all) | MR-10 | 02/06 | DOCUMENTED |
| C08 | CES build | EVIDENCE §3 | CES-01..04 | 05 | DOCUMENTED |
| C09 | Traceability and anchors | EVIDENCE §3.5 | CES-06 | 05 | DOCUMENTED |
| C10 | Classification | SECURITY §3 | CES-05 | 03/10 | DOCUMENTED |
| C11 | Audience transformation | SECURITY §4–5 | SEC-05, SEC-06 | 10 | DOCUMENTED |
| C12 | Access control | SECURITY §8 | SEC-12 | 10 | DOCUMENTED |
| C13 | Agent runtime | AGENT §2–4 | AG-01..AG-08 | 07 | DOCUMENTED |
| C14 | Skills library | SKILLS §1–8 | SK-01..SK-10 | 07 | DOCUMENTED |
| C15 | Skill activation modes | SKILLS §2, §5 | SK-02..SK-04 | 07 | DOCUMENTED |
| C16 | Orchestration | SYSTEM_ARCH §5, AGENT §2 | AG-08, RV-02 | 08 | DOCUMENTED |
| C17 | Parallel and sequential execution | MODEL_ROUTER §8, SYSTEM_ARCH §5 | MR-04 | 08 | DOCUMENTED |
| C18 | Monitoring, progress, cancel | API §7 | AP-06, roadmap 08 gate | 08 | DOCUMENTED |
| C19 | Deliverable catalogue 165+ | DELIVERABLE §2, §5 | DC-01..DC-09 | 09 | DOCUMENTED |
| C20 | Generation pipeline | DELIVERABLE §7 | DC-04 | 09 | DOCUMENTED |
| C21 | Rendering | DELIVERABLE §4 | DC-05, DC-06 | 09/11 | DOCUMENTED |
| C22 | Evidence verification | EVIDENCE §3.2, SECURITY §6 | CES-01, RV-08 | 10 | DOCUMENTED |
| C23 | Contradiction detection | EVIDENCE §3.4 | CES-04 | 10 | DOCUMENTED |
| C24 | Quality evaluation | AGENT §5.3 | Phase 10 gate | 10 | DOCUMENTED |
| C25 | Privacy and disclosure checks | SECURITY §6–7 | SEC-05..SEC-11 | 10 | DOCUMENTED |
| C26 | Review workspace | HUMAN_REVIEW §3 | RV-03, RV-04 | 11 | DOCUMENTED |
| C27 | Version management | HUMAN_REVIEW §4 | RV-03, ST-03 | 11 | DOCUMENTED |
| C28 | Approval and rejection | HUMAN_REVIEW §4, §7 | RV-01, RV-05, RV-07 | 11 | DOCUMENTED |
| C29 | Local export and download | HUMAN_REVIEW §6 | RV-08..RV-14 | 11 | DOCUMENTED |
| C30 | Audit trail | SECURITY §11 | SEC-13, ST-10 | 02/11 | DOCUMENTED |
| C31 | Project, history, library | STORAGE §5, §7 | ST-04, ST-08 | 02/11 | DOCUMENTED |
| C32 | Models, settings, onboarding | UX §3, USER_JOURNEYS §2 | AP-01, RV doc | 09–11 | DOCUMENTED |

---

## 4. Master-prompt section coverage

| Prompt section | Requirement | Document | Status |
|---|---|---|---|
| 2.1 Local AI only | Model Router, no external inference | MODEL_ROUTER, SECURITY §2, ADR-004 | Covered |
| 2.2 Local-first storage | Store map and rejected dependencies | STORAGE §1–3 | Covered |
| 2.3 URL input | Validation, SSRF, limits | INPUT_INGESTION §4 | Covered |
| 2.3 Prompt input | Separation of instruction and source | INPUT_INGESTION §3.2, §5 | Covered |
| 2.3 File input | Format matrix, parsers, limits | INPUT_INGESTION §6 | Covered |
| 2.4 Mixed-input tasks | Assembly and relationships | INPUT_INGESTION §7 | Covered |
| 2.5 Human review mandatory | Lifecycle and gates | HUMAN_REVIEW §1–2 | Covered |
| 2.6 Local downloads | Export and ZIP, browser limits | HUMAN_REVIEW §6 | Covered |
| 3 Product requirements (32) | Capability table | PRODUCT_REQUIREMENTS §4 | Covered |
| 4.1 Visual design | Tokens, typography, themes | UX §2–3, §8 | Covered |
| 4.2 Navigation | Sidebar items and routes | UX §3.1 | Covered |
| 4.3 Central workspace | Composer, selectors, skills, plan | UX §4.1–4.2 | Covered |
| 4.4 Context panel | Tabs and contents | UX §4.3 | Covered |
| 4.5 Onboarding | First run, tooltips, recovery | USER_JOURNEYS §2, UX §6 | Covered |
| 5 Canonical Evidence State | Model, rules, storage | EVIDENCE (all) | Covered |
| 6 Audience-aware security | Levels, RBAC/ABAC, projection | SECURITY §3–5, §8 | Covered |
| 6.3 Evidence protection | Separate projection, transforms | SECURITY §5 | Covered |
| 6.4 Security verification | Detector list and gates | SECURITY §6–7 | Covered |
| 7 Model Router | Full specification | MODEL_ROUTER (all) | Covered |
| 8 Agent architecture | Contract, families, lifecycle | AGENT (all) | Covered |
| 9 Skills architecture | Manifest, activation, permissions | SKILLS (all) | Covered |
| 10 Orchestration | State machine and gates | SYSTEM_ARCH §5, ADR-009 | Covered |
| 11 165+ deliverables | Catalogue of 170, registry | DELIVERABLE §1–5 | Covered |
| 12 Review and versions | Lifecycle, versions, data model | HUMAN_REVIEW §1–5, §8 | Covered |
| 13 Export and release | Flow, gates, browser limits | HUMAN_REVIEW §6–7 | Covered |
| 14 Data model | Entities and relationships | EVIDENCE §4–5, STORAGE §5 | Covered |
| 15 API and events | Endpoints, events, jobs | API (all) | Covered |
| 16 Technology evaluation | Choices with alternatives | SYSTEM_ARCH §9, ADR-001..020 | Covered |
| 17 Repository structure | Proposed layout | SYSTEM_ARCH §10 | Covered |
| 18 Required documents (20) | All present | docs/README.md | Covered |
| 19 Quality and consistency | Cross-document rules | README, docs/README | Covered |
| 20 Roadmap (12 phases) | Gates and dependencies | PHASE_ROADMAP | Covered |
| 21 Execution rules | Inspection, no models, no app | README Status, this doc | Covered |

---

## 5. Mermaid diagram inventory

| Diagram | Location | Purpose |
|---|---|---|
| Context view | SYSTEM_ARCHITECTURE §2 | System boundary and actors |
| Container view | SYSTEM_ARCHITECTURE §3 | Internal modules |
| Task flow | SYSTEM_ARCHITECTURE §4 | End-to-end sequence |
| Orchestration | SYSTEM_ARCHITECTURE §5 | PLAN→DECIDE loop |
| CES in system | SYSTEM_ARCHITECTURE §6 | Evidence path |
| Deployment | SYSTEM_ARCHITECTURE §7.1 | Processes on one machine |
| Ingestion pipeline | INPUT_INGESTION §2 | Validation to evidence |
| CES model | EVIDENCE_AND_DATA_MODEL §2 | Node relationships |
| ER model | EVIDENCE_AND_DATA_MODEL §4 | Entity relationships |
| Router boundary | MODEL_ROUTER §2 | Adapters |
| Scheduling | MODEL_ROUTER §8 | Queue and capacity |
| Agent execution | AGENT_ARCHITECTURE §2 | Sequence |
| Agent lifecycle | AGENT_ARCHITECTURE §11 | State diagram |
| Skill activation | SKILLS_ARCHITECTURE §2 | Three modes |
| Deliverable layers | DELIVERABLE §1 | Content vs render |
| Generation | DELIVERABLE §7 | Sequence |
| Security zones | SECURITY §2 | Trust boundaries |
| Disclosure pipeline | SECURITY §5 | Filtering steps |
| Review lifecycle | HUMAN_REVIEW §2 | State machine |
| Export flow | HUMAN_REVIEW §6 | Gates and packaging |
| Journeys | USER_JOURNEYS §1 | Overall flow |
| Testing levels | TESTING §2 | Test pyramid |
| Phase dependencies | PHASE_ROADMAP §1, §14 | Order |

All diagrams are conceptual and match the written behaviour in their own documents.

The documentation set contains **45 Mermaid blocks**. `tools/validate_docs.py` checks
links and diagram block structure. `mermaid-cli` was not available on this machine, so
full render validation is not done yet; it is listed as a Phase 02 CI step.

---

## 6. Cross-document consistency checks

| Check | Method | Result |
|---|---|---|
| Router is the only inference path | Stated in SYSTEM_ARCH §3, SECURITY §2, MODEL_ROUTER §2, ADR-004 | Consistent |
| Human approval before export | HUMAN_REVIEW §1, SECURITY §6, PRODUCT R-009 | Consistent |
| Evidence separate from output | EVIDENCE §1, ADR-018, DELIVERABLE §1 | Consistent |
| No content in logs | SECURITY §11, MODEL_ROUTER §11, TESTING §5 | Consistent |
| Fail-closed | SECURITY §6, HUMAN_REVIEW §7, TESTING §5 | Consistent |
| Single-user identity | PRODUCT §3, SECURITY §8.1, ADR-020 | Consistent |
| SQLite + blobs + sqlite-vec | STORAGE §3, SYSTEM_ARCH §9, ADR-006/007/010 | Consistent |
| 170 deliverables | DELIVERABLE §5, PRODUCT C19 | Consistent |
| Only local inference | Rule 1 in README, all phases | Consistent |

---

## 7. Open requirements that need a decision

| ID | Question | Blocks |
|---|---|---|
| Q-001 | Single vs multi-user first | C12 scope, Phase 12 |
| Q-002 | Default retention period | STORAGE §7 |
| Q-003 | Project licence | Distribution, ADR-019 |
| Q-004 | Target operating systems | Packaging, Phase 12 |
| Q-005 | Legal defensibility of exports | C29 |
| Q-027 | Primary model runtime | Phase 06 |
| Q-045 | Native vs LibreOffice rendering | Phase 09/11 quality |
| Q-049 | Encryption on by default | Phase 02 |
| Q-061 | Target hardware class | Phase 04/06/12 |

These are tracked with owners in RISK_REGISTER.md §5.

---

## 8. Phase 01 delivery status

| Requirement group | Status | Evidence |
|---|---|---|
| 20 required documents | COMPLETE | All files exist under `docs/` |
| Diagrams | COMPLETE | 45 Mermaid blocks; structure checked by `tools/validate_docs.py` |
| Internal links | COMPLETE | Link check script over `dynamism/**/*.md` |
| Consistency | COMPLETE | §6 above |
| Traceability | COMPLETE | §2–§4 above |
| Risks | COMPLETE | RISK_REGISTER, 25 entries |
| Open questions | COMPLETE | 61 questions, tagged `Q-` |
| Implementation | NOT STARTED (by design) | No code exists |
| Hardware measurements | NOT STARTED (blocked) | Needs the user's machine |

Phase 01 has no `PARTIAL` documentation items. The remaining work is **not Phase 01 work**:
it is implementation (Phase 02+) or decisions that need the user (listed in §7).

---

## 9. Research workstream status (separate from the 20 Phase 01 documents)

| Deliverable group | Status | Evidence |
|---|---|---|
| Landscape and shortlist (12 docs) | COMPLETE | `OPEN_SOURCE_LANDSCAPE`, `GITHUB_REPOSITORY_SHORTLIST`, comparisons, `INTEGRATION_OPPORTUNITIES`, `REJECTED_AND_HIGH_RISK_PROJECTS`, `PROOF_OF_CONCEPT_BACKLOG` |
| Discovery and research intelligence (4 docs) | COMPLETE | `RESEARCH_SOURCE_DIRECTORY`, `RESEARCH_METHODOLOGY`, `TECHNOLOGY_DISCOVERY_GRAPH`, `CONTINUOUS_RESEARCH_SYSTEM_SPECIFICATION` |
| Additional research (8 docs) | COMPLETE | `ACADEMIC_RESEARCH_AND_TECHNIQUES`, `DEVELOPER_COMMUNITY_INTELLIGENCE`, `MODEL_AND_CHECKPOINT_CATALOGUE`, `SKILL_DISCOVERY_AND_ROUTING_SPECIFICATION`, `SOFTWARE_SUPPLY_CHAIN_SECURITY_RESEARCH`, `TECHNOLOGY_EVALUATION_SCORECARD`, `RESEARCH_AUTOMATION_AND_API_FEASIBILITY`, `RESEARCH_DECISION_REGISTER` |
| Architecture updates (11 docs) | COMPLETE | new sections cited by ADR-021..ADR-027 |
| Research pipeline implementation | NOT STARTED (by design) | Future capability, ADR-027 Proposed |
| PoCs | NOT STARTED (by design) | Specifications only |
| Licence legal review | BLOCKED | Needs a legal opinion (Q-063) |
| Hardware measurements | BLOCKED | Needs the user's machine (Q-061) |

Scope statement: this research is a targeted sample of about 60 projects and 20 papers,
not a census. See [RESEARCH_METHODOLOGY.md](RESEARCH_METHODOLOGY.md) §2 and the gaps in
§8 of the landscape document.

---

## 10. Chatbot and performance workstream status

### 10.1 Requirement rows

| ID | Requirement | Spec | Test | Phase | P01 status |
|---|---|---|---|---|---|
| R-016 | Assistant is an entry point, not a second engine | PRODUCT §7, CHATBOT_CONVERSATIONAL §1 | CT-01 | 09 | DOCUMENTED |
| R-017 | Unknown feature state is stated, not guessed | PRODUCT §7, AI_CHATBOT §5 | AC-CH-02 | 09 | DOCUMENTED |
| R-018 | Product claims come from retrieval or the registry | PRODUCT §7, CHATBOT_KNOWLEDGE §1 | AC-CH-01 | 09 | DOCUMENTED |
| R-019 | Navigation and actions from a closed registry | PRODUCT §7, CHATBOT_NAV_ACTION §1 | NA-01..NA-10 | 09 | DOCUMENTED |
| R-020 | No assistant approval or export | PRODUCT §7, CHATBOT_NAV_ACTION §4.1 | AC-CH-11, AP-12 | 09 | DOCUMENTED |
| R-021 | Chat task equals composer task | PRODUCT §7, CHATBOT_CONVERSATIONAL §1 | CT-01 | 09 | DOCUMENTED |
| R-022 | Only essential questions | PRODUCT §7, CHATBOT_CONVERSATIONAL §4 | CT-02 | 09 | DOCUMENTED |
| R-023 | No memory tier crosses a project | PRODUCT §7, CHATBOT_CONTEXT §2 | CM-01 | 09 | DOCUMENTED |
| R-024 | Panel plus full-page surface | PRODUCT §7, CHATBOT_UX §1 | CX-06 | 09 | DOCUMENTED |
| R-025 | Every number has machine, model, version, date | PRODUCT §8, PERF_BENCHMARKING §3 | AC-PF-03 | 02/12 | DOCUMENTED |
| R-026 | Speed must not remove a dependency or check | PRODUCT §8, PERF_STRATEGY §4.2 | AC-PF-04 | 08 | DOCUMENTED |
| R-027 | Complete cache keys, no cross-project reuse | PRODUCT §8, PERF_STRATEGY §4.4 | AC-PF-06, AC-PF-07 | 05 | DOCUMENTED |
| R-028 | Competitive claim needs a released report | PRODUCT §8, COMPETITIVE §6 | AC-PF-13 | 12 | DOCUMENTED |
| R-029 | No content in observability | PRODUCT §8, PERF_OBSERVABILITY §1 | PO-01 | 02 | DOCUMENTED |
| R-030 | No threshold copied from a vendor | PRODUCT §8, PERF_ACCEPTANCE §1 | gate review | 12 | DOCUMENTED |

### 10.2 Capability rows

| ID | Capability | Spec | Test | Phase | P01 status |
|---|---|---|---|---|---|
| C33 | Assistant product knowledge | CHATBOT_KNOWLEDGE (all) | AS-06, AC-CH-01 | 09 | DOCUMENTED |
| C34 | Navigation and action registry | CHATBOT_NAV_ACTION (all) | NA-01..NA-10 | 09 | DOCUMENTED |
| C35 | Conversational transformation | CHATBOT_CONVERSATIONAL (all) | CT-01..CT-10 | 09–10 | DOCUMENTED |
| C36 | Context and memory | CHATBOT_CONTEXT (all) | CM-01..CM-08 | 09 | DOCUMENTED |
| C37 | Onboarding tutor | AI_CHATBOT §4.5 | CX-08, tutorial test | 09 | DOCUMENTED |
| C38 | Performance observability | PERF_OBSERVABILITY (all) | PO-01..PO-08 | 02/12 | DOCUMENTED |

### 10.3 Deliverable status

| Deliverable group | Status | Evidence |
|---|---|---|
| 13 chatbot and performance documents | COMPLETE | New files under `docs/` |
| Integration into 13 core documents | COMPLETE | New sections cited by ADR-028..ADR-033 |
| Design of the assistant architecture | COMPLETE (specified) | CHATBOT_SYSTEM_ARCHITECTURE |
| Conversational transformation flow | COMPLETE (specified) | CHATBOT_CONVERSATIONAL |
| Performance strategy and method | COMPLETE (specified) | PERF_STRATEGY, PERF_BENCHMARKING |
| Competitor identification | COMPLETE (research) | COMPETITIVE §2 |
| Benchmark workloads W01–W10 | COMPLETE (defined) | PERF_BENCHMARKING §2 |
| Measured performance targets | BLOCKED | Needs hardware profile and a baseline (Q-061, Q-164) |
| Chatbot implementation | NOT STARTED (by design) | Phase 09–11 |
| Chatbot quality measurement | NOT STARTED (by design) | Needs the 120-question set and a model |
| Competitor benchmarks | NOT STARTED (by design) | Phase 12 |

Scope statement: the chatbot designs are **specified**. No assistant code, index or
dashboard exists. No performance number in the new documents is measured; each is marked
as a target.

### 10.4 Phase 04 implementation status (2026-12-14)

| Requirement group | Status | Evidence |
|---|---|---|
| Document, spreadsheet, image, audio, video adapters | IMPLEMENTED | `docs/PHASE_04_IMPLEMENTATION_REPORT.md` |
| Scanned PDF page OCR | IMPLEMENTED | `tests/integration/test_understanding_flow.py` |
| Local speech transcription with timestamps | IMPLEMENTED | Same file; real speech fixture |
| PPTX chart data | IMPLEMENTED | Same file |
| Observation schema, provenance, confidence | IMPLEMENTED | `docs/API_AND_EVENT_CONTRACTS.md` §12 |
| Job orchestration, cancellation, retry safety | IMPLEMENTED | Phase 04 test report §5 |
| Vision-language interpretation (description, scene, objects) | IMPLEMENTED | `test_image_description_uses_local_vision_model`; Moondream 2 local |
| Diagram interpretation | IMPLEMENTED | `diagram_interpretation` observation; labels and box relationship |
| Raster chart values | IMPLEMENTED AS ESTIMATE | `test_raster_chart_is_interpreted_as_an_estimate`; class `estimated`, status `candidate` |
| Speaker diarization and speaker turns | IMPLEMENTED | `test_two_speaker_audio_is_diarized`; sherpa-onnx local models |
| Transcript summary, topics and action candidates | IMPLEMENTED | `transcript_insights` observation; class `heuristic` |
| Document figures and captions | IMPLEMENTED | `test_docx_figures_and_captions_are_found`; PDF, DOCX and PPTX paths |
| Table relationships and trends | IMPLEMENTED | `test_spreadsheet_relationships_and_trends_are_candidates` |
| Model runtime placement | DECIDED | ADR-042: understanding adapters load models in-process; gateway keeps chat inference |
| Performance measurement | MEASURED | `docs/PHASE_04_PERFORMANCE_BENCHMARKS.md`, run 2026-12-14T14:04:10Z |

### 10.5 Phase 05 implementation status (2026-12-14)

| Requirement | Status | Evidence |
|---|---|---|
| CES evidence records with source locations | IMPLEMENTED | `services/ces/service.py`; `test_ces_build_claims_evidence_and_provenance` |
| Claims with kind, origin and separate review status | IMPLEMENTED | `claim` table; `test_ai_inference_cannot_be_marked_supported_without_evidence` |
| Claim-evidence links with role and rationale | IMPLEMENTED | `claim_evidence`; `test_link_unlink_and_claim_revision_keep_history` |
| Deterministic verification, no AI self-promotion | IMPLEMENTED | `_deterministic_status`; unit and integration tests |
| Contradiction detection with both sides kept | IMPLEMENTED | `test_conflicting_values_make_a_potential_contradiction` |
| Entities, relationships, timeline, quantities, dates | IMPLEMENTED | `ces_entity`, `ces_relationship`, `ces_event`, `ces_quantity`, `ces_temporal`; graph test |
| Provenance and source context | IMPLEMENTED | `source-context`; traceability test |
| Versioning, revision history and audit | IMPLEMENTED | `ces_revision`, `audit.record`; history tests |
| Evidence span immutability (CES-07) | IMPLEMENTED | Trigger `trg_evidence_span_immutable`; security test |
| Human correction flow (CES-08) | IMPLEMENTED | `correct_evidence`; correction test |
| Multimodal integration (five modalities) | IMPLEMENTED | `tests/e2e/test_ces_acceptance.py` |
| API and event contracts | IMPLEMENTED | `docs/API_AND_EVENT_CONTRACTS.md` §13 |
| Frontend evidence inspection | IMPLEMENTED, NOT VIEWED IN BROWSER | `components/evidence/evidence-panel.tsx`; typecheck, build and client tests only |
| Project isolation and authorisation | IMPLEMENTED | `tests/security/test_ces_security.py` |
| Classification inheritance | IMPLEMENTED | `classification_from_metadata`, `max_classification` |
| Performance measurement | MEASURED | `docs/PHASE_05_IMPLEMENTATION_REPORT.md` §6 |
| End-to-end acceptance | PASS | `tests/e2e/test_ces_acceptance.py` |
| FTS5 / vector index | DEFERRED | No Phase 05 consumer; needs Phase 06 embeddings |
| Disclosure projection (CES-05) | DEFERRED to Phase 10 | Out of phase scope |
| Exact snapshot replay (CES-09) | PARTIAL | Snapshot counts and idempotent builds only |
| Browser-level UI test | NOT IMPLEMENTED | ADR-041 decision still stands |

### 10.6 Phase 06 implementation status (2026-12-14)

| Requirement | Status | Evidence |
|---|---|---|
| Hardware and environment discovery | DONE | `docs/HARDWARE_AND_MODEL_INVENTORY.md` |
| Model inventory and storage audit | DONE | Same document, §3–§5 |
| Justified runtime choice | DONE | Ollama 0.40.22; ADR-044 |
| Model registry with states | IMPLEMENTED | `services/model_gateway/registry.py`; `models/registry.yaml` |
| Runtime adapters | IMPLEMENTED | Ollama (real), Transformers (real), mock (tests only) |
| Centralised inference API | IMPLEMENTED | `services/model_gateway/app.py`; `docs/LOCAL_MODEL_ROUTER.md` §6 |
| Capability and hardware-aware routing | IMPLEMENTED | `router.plan`; `tests/unit/test_router_registry.py` |
| Bounded concurrency and queue | IMPLEMENTED | `scheduler.py`; priority and queue tests |
| Model lifecycle (load, unload, keep-alive) | PARTIAL | Ollama owns load/keep-alive; unload endpoint; no custom eviction |
| Streaming and cancellation | IMPLEMENTED | Gateway SSE; assistant `message.delta`; live streaming test |
| Failure handling and local fallback | IMPLEMENTED | Retry once, fallback once, typed errors |
| Chatbot on the central router | IMPLEMENTED | `assistant/provider.py`; `tests/integration/test_api_router.py` |
| Phase 04 vision through the router | REGISTERED, NOT WIRED | ADR-042 keeps the worker adapter; see report limitation 2 |
| Embedding integration | IMPLEMENTED (no index) | `/v1/embed`; live test; no vector store added |
| No cloud inference path | VERIFIED | Security tests: SDK import scan, endpoint allow-list, loopback bind |
| Model administration UI | IMPLEMENTED, NOT VIEWED IN BROWSER | `components/models/model-admin.tsx`; typecheck and build only |
| Live local inference | PASS | `tests/e2e/test_router_local_inference.py` |
| Performance measurement | MEASURED | `benchmarks/run_router.py`; report §8 |
| OCR, ASR, reranking through the router | NOT REGISTERED | No model; explicit `NO_CAPABLE_MODEL` |

### 10.7 Phase 07 implementation status (2026-12-15)

| Requirement | Status | Evidence |
|---|---|---|
| Agent manifest schema and registry, versioning, lifecycle | IMPLEMENTED | `services/agents/schemas.py`, `registry.py`; `tests/unit/test_agents_unit.py` |
| Skill manifest schema, lifecycle, quarantine, enable/disable | IMPLEMENTED | `skills/*/skill.yaml`; unit + `test_skill_enable_disable_control_and_required_skill_block` |
| Controlled read-only tool registry and permissions | IMPLEMENTED | `services/agents/tools.py`; `test_tools_are_closed_read_only_and_arguments_checked`; security tests |
| Project-scoped context and classification filtering | IMPLEMENTED | `runtime.py`; `test_evidence_retrieval_returns_only_permitted_classifications` |
| CES integration without CES writes | IMPLEMENTED | `test_evidence_agent_proposes_claims_without_writing_ces` |
| Individual agent execution and lifecycle | IMPLEMENTED | `runtime.py`; `tests/integration/test_agents_api.py` |
| Four baseline agents (intelligence, content, governance) | IMPLEMENTED | `agents/*.yaml`; 24 acceptance tests |
| Seven reusable skills | IMPLEMENTED | `skills/`; reuse and activation tests |
| Three activation modes and suggestions | IMPLEMENTED | `resolve_skills`; `test_skill_suggestions_do_not_activate_without_consent`, explicit/manual/auto tests |
| Model Router only, local inference, missing model blocked | IMPLEMENTED | `InferenceRouter`; `tests/security/test_agents_security.py`; live test `tests/e2e/test_agents_local_inference.py` |
| Prompt-injection resistance and no content in audit/events | IMPLEMENTED | `test_prompt_injection_in_source_is_data_and_is_flagged`, `test_audit_and_events_hold_no_prompt_or_source_content` |
| Error handling, timeout, cancellation, idempotency, restart | IMPLEMENTED | `test_router_timeout_tool_failure_and_restart_are_explicit`, `test_cancel_running_execution_and_no_duplicate_completion`, `test_idempotency_key_returns_the_same_execution` |
| Chatbot agent facts and explicit authorised execution | IMPLEMENTED | `assistant.py` chat route; `test_chatbot_explains_agents_and_runs_only_by_explicit_choice` |
| Frontend Agent Library, Skills Library, chat panel | IMPLEMENTED, BROWSER SMOKE PASS | `apps/web/app/agents`, `skills`, `components/agents`, `components/skills`; typecheck, Vitest, production build; local Chromium loaded 4 agents and 7 skills from the live API; no full click-through |
| Performance measurement | MEASURED | `benchmarks/run_agents.py`, `benchmarks/results/agents-20261215T085131Z.json` |
| Live local end-to-end acceptance | PASS | `tests/e2e/test_agents_local_inference.py`, 2026-12-15 |
| Entry in catalogue UI | IMPLEMENTED | `/agents` and `/skills` marked available; assistant facts updated |
| Multi-agent orchestration | DEFERRED to Phase 08 | Out of Phase 07 scope |
| Deliverable generation and rendering | DEFERRED to Phase 09 | Out of Phase 07 scope |
| External skill sandbox and activation | DEFERRED / QUARANTINED | No sandbox; external skills refused |
| Browser-level UI test | NOT IMPLEMENTED | No browser E2E suite (ADR-041) |

### 10.8 Phase 08 implementation status (2026-12-15)

| Requirement | Status | Evidence |
|---|---|---|
| Workflow definition, state machine and explicit transitions | IMPLEMENTED | `services/orchestration/contracts.py`; `tests/unit/test_orchestration_units.py` |
| Deterministic planner and validated model plan proposal | IMPLEMENTED | `services/orchestration/planner.py`; `tests/integration/test_workflows.py`; security plan-injection tests |
| DAG execution with dependency order and bounded parallel branches | IMPLEMENTED | `services/orchestration/executor.py`, `graph.py`; workflow tests; benchmark overlap evidence |
| Retry policy, task timeout and attempt tracking | IMPLEMENTED | executor; `test_task_timeout_is_enforced_retried_and_not_overwritten`; benchmark retry run |
| Approval gate, reject and revise | IMPLEMENTED | `api/v1/workflows.py`; `tests/integration/test_workflows.py`; `test_workflows_security.py` |
| Pause, resume and cancel | IMPLEMENTED | executor; `tests/integration/test_workflows.py`; benchmark cancel latency |
| Partial success, blocked tasks and consolidated result | IMPLEMENTED | `aggregation.py`, `executor.py`; unit `workflow_outcome` tests; workflow tests |
| Checkpoints and identifier-only progress events | IMPLEMENTED | executor; `test_events_and_checkpoints_hold_no_content`; checkpoint endpoint |
| Crash/restart recovery without repeating completed tasks | IMPLEMENTED | `executor.recover_running_workflows`, `main.create_app`; `test_worker_process_crash_and_restart_recovers_without_repeating_completed_tasks` |
| Cross-project isolation, policy actions and forged IDs | IMPLEMENTED | `tests/security/test_workflows_security.py` (6 tests) |
| Chat workflow submission with explicit user choice | IMPLEMENTED | `api/v1/assistant.py` `POST /assistant/conversations/{id}/workflows`; UI panel |
| Workflows UI (console, history, plan/tasks, actions, result, checkpoints) | IMPLEMENTED, NOT BROWSER-REVIEWED | `apps/web/app/workflows/page.tsx`, `components/workflows/workflow-console.tsx`; typecheck, Vitest, production build |
| SQLite concurrency safety for parallel workers | IMPLEMENTED | `db/session.py` write lock + `services/security/audit.py` lock order; 40-run concurrency check; benchmark |
| Performance measurement | MEASURED | `benchmarks/run_orchestration.py`, `benchmarks/results/orchestration-latest.md` |
| Live local model end-to-end workflow | NOT RUN AS A PHASE 08 E2E TEST | Full suite passes (305 tests), including existing Phase 07 live-gateway e2e tests; orchestration tests use the labelled stub router |
| Deliverable generation and rendering | DEFERRED to Phase 09 | Out of Phase 08 scope (no deliverable file is produced) |
| Browser-level UI test | NOT IMPLEMENTED | No browser E2E suite (ADR-041) |

### 10.9 Phase 09 implementation status (2026-12-15)

| Requirement | Status | Evidence |
|---|---|---|
| 170-definition deliverable catalogue with 165+ requirement | IMPLEMENTED | `scripts/build_deliverable_catalogue.py`; `catalog/outputs/*.yaml` (170); `schemas/deliverables/*.json` (170); `tests/unit/test_deliverables_registry.py` |
| Capability states are computed from real renderers | IMPLEMENTED | `services/deliverables/registry.py`; 49 PRODUCTION_READY, 100 DEFINED, 21 BLOCKED; API and registry tests |
| 25+ active definitions with golden renders | IMPLEMENTED | `tests/integration/test_deliverable_renderers.py`: all 49 active definitions validate structured content and render every declared format, with real reopen and validation checks |
| Content generation and render separation | IMPLEMENTED | `services/deliverables/content.py` (structured content only), `renderers.py` (pure content-to-bytes), `service.py` (pipeline); agent prompt returns structured content only |
| One agent and one skill for all deliverables | IMPLEMENTED | `agents/content.deliverable_generation.yaml`, `skills/deliverable-composition/`; baseline agent/skill tests updated |
| Transformation pipeline reuses Phase 03-08 | IMPLEMENTED | `service.py`: source resolution, Phase 08 `create_workflow` with `deliverable_tasks`, Phase 07 runtime, Phase 06 router; tests verify planner mode and task agent |
| Approval gate for large multi-deliverable requests (>3 model tasks) | IMPLEMENTED | `planner.py` approval policy for transformation mode; `test_four_deliverable_acceptance_with_approval`; no model call before approval |
| Deterministic content validation | IMPLEMENTED | `content.py`: required sections, block shapes, evidence linkage, number preservation, language, duplicates; `test_altered_number_fails_content_validation_and_isolates_sibling`; 49-definition validation test |
| Real file renderers (15 formats, 13 operational renderers) | IMPLEMENTED | `renderers.py`: md, txt, html, json, yaml, csv, xlsx, xml, pdf, docx, pptx, svg, png, jpg, jpeg; 8 deferred renderers report DEFERRED_PHASE_11 |
| Artifact validation and outcome isolation | IMPLEMENTED | renderer `validate()` reopen checks; `test_renderer_failure_keeps_content_version_and_partial_artifacts`; `test_content_validation_failure_on_missing_section_is_isolated` |
| Storage, content versions and retrieval | IMPLEMENTED | `artifact` table, `deliverable`/`deliverable_version`, `LocalFileStore`; version routes `/deliverables/versions/{id}` and `/deliverables/{id}/versions`; hash check on read |
| Read-only CES safety and project scope | IMPLEMENTED | `test_prompt_injection_in_source_is_treated_as_data`; `test_cross_project_transformation_access_is_denied`; no CES writes |
| Chatbot transformation route | IMPLEMENTED | `POST /assistant/conversations/{id}/transformations`; `test_chatbot_transformation_route_creates_and_reports`; `test_chatbot_unavailable_format_is_reported_honestly` |
| Deliverables, Output Library and Templates UI | IMPLEMENTED, NOT BROWSER-REVIEWED | `apps/web/app/deliverables`, `library`, `templates`; `components/deliverables/*`; typecheck, Vitest, production build |
| Audio, video, SRT/VTT, archive, STIX, SQL, notebook and script outputs | BLOCKED (Phase 11) | Eight deferred renderers; 21 blocked definitions return `VALIDATION_FAILED` with a blocked reason |
| Languages other than English | BLOCKED (Phase 11) | `SUPPORTED_LANGUAGES = {"en": ...}`; `language=hi` returns 422 |
| Live local model end-to-end transformation | NOT RUN AS A PHASE 09 E2E TEST | Pipeline tests use the labelled stub router; live model E2E remains to be run |
| Performance measurement | MEASURED | `benchmarks/run_deliverables.py`, `benchmarks/results/deliverables-latest.md` |
| Human review, approval of content and export | DEFERRED to Phase 10/11 | Out of Phase 09 scope; generation is not approval |
| Browser-level UI test | NOT IMPLEMENTED | No browser E2E suite (ADR-041) |

---

## Phase 10 — security, privacy and verification

| Requirement | Status | Evidence |
|---|---|---|
| Backend RBAC/ABAC enforcement and project scope | IMPLEMENTED (role action sets and hashed-token principals; account management deferred to Phase 12) | `ROLE_ACTIONS`, `principal_from_token` in `services/security/policy.py`; `deps.policy`; `tests/security/test_security_remediation.py`; scope tests |
| Access-denied audit | IMPLEMENTED | `PolicyEnforcer._audit_denial` and `_audit_refusal` write `access.denied`; `test_refused_action_writes_an_identifier_only_audit_row` |
| Tenant isolation | IMPLEMENTED | `project.tenant_id` (migration `c2d3e4f5a6b7`); tenant scope in `api/deps.py`; `test_tenant_principals_are_isolated` |
| Classification clearance inside a project | IMPLEMENTED | `ROLE_CLEARANCE`, `PolicyEnforcer.enforce_clearance`; evidence, claim, artifact, version and security routes; `test_evidence_and_artifacts_above_clearance_are_refused` |
| Ordered classification with provenance | IMPLEMENTED | `services/security/classification.py`; `classification_assignment` table; unit tests |
| AI cannot lower a classification | IMPLEMENTED | `classification.decide`; `test_ai_cannot_lower_a_classification`; `/security/classify` test |
| PII and secret detection with masked findings | IMPLEMENTED | `services/security/detection.py`; `security_finding` table; unit and integration tests |
| Audience disclosure ceilings and actions | IMPLEMENTED | `services/security/disclosure.py`; `disclosure_decision` table; unit tests |
| Redaction and masking utilities | IMPLEMENTED (used for previews and sanitised views; pipeline blocks unsafe output rather than auto-redacting) | `detection.redact_text`, `disclosure.sanitise_for_audience`; unit tests |
| Prompt-injection trust boundary and signals | IMPLEMENTED | `services/security/untrusted.py`; adversarial tests |
| Full-file output inspection | IMPLEMENTED for md, txt, html, json, yaml, csv, xml, svg, pdf, docx, pptx, xlsx, png, jpg, jpeg | `services/security/inspection.py`; hidden slide/sheet and link tests |
| Unsupported inspection is not a pass | IMPLEMENTED | UNSUPPORTED and INCOMPLETE statuses; test |
| CES-backed factual verification | IMPLEMENTED | `services/security/verification.py`; gate integration |
| Fail-closed release gate | IMPLEMENTED | `services/security/gate.py`; blocked download 409; tests |
| Privacy-safe security audit | IMPLEMENTED | `security.gate.evaluated` audit rows; hash chain test |
| Migration | IMPLEMENTED | `b9c6d7e8f0a1` and `c2d3e4f5a6b7`; upgrade/downgrade/upgrade test passes |
| Project and tenant isolation | IMPLEMENTED | Tenant boundary on `project`; scoped lists and reads; `test_tenant_principals_are_isolated` |
| Security API | IMPLEMENTED | `api/v1/security.py`; integration tests |
| Security indicators in the UI | IMPLEMENTED (status and blocked reason on artifacts; not browser-reviewed) | `deliverable-console.tsx`, `artifact-library.tsx`, `deliverable-types.ts` |
| Release decision bound to file, audience and policy | IMPLEMENTED | `release_block_reason`; stale download 409; `test_scenario_7_a_changed_file_cannot_inherit_the_previous_decision` |
| Automatic revalidation after edit or source change | PARTIAL — a stale decision cannot be reused; no edit path exists yet | Download checks hash, audience and policy version; Phase 11 edit path must revalidate |
| Multi-user accounts | PARTIAL — roles, token principals, tenants and clearance are enforced; account management is Phase 12 | `ROLE_ACTIONS`, `ROLE_CLEARANCE`; static registry; `test_every_role_is_default_deny`, `test_tenant_principals_are_isolated` |
| Standalone security dashboard and audit UI | NOT IMPLEMENTED | API is available; no page |
| Audio, video, subtitle and archive inspection | NOT IMPLEMENTED | Formats report UNSUPPORTED and block release |

---

## Phase 11 — human review, approval, export and integrated frontend

| Requirement | Status | Evidence |
|---|---|---|
| Review queue and workspace API | IMPLEMENTED | `api/v1/review.py`; `services/review/service.py`; `GET /reviews/queue`, `/reviews/{id}`, `/reviews/compare`, `/reviews/activity` |
| Review workspace UI | IMPLEMENTED, NOT BROWSER-REVIEWED | `components/review/review-workspace.tsx`, `app/review/[versionId]/page.tsx`; tabs for content, evidence/verification, security, comments, versions/compare, export |
| Review queue UI and navigation | IMPLEMENTED, NOT BROWSER-REVIEWED | `components/review/review-queue.tsx`, `app/review/page.tsx`, Review & Approve nav item, real pending-review notification count |
| Evidence review with clearance masking | IMPLEMENTED (backend masks withheld/above-clearance items) | `review_workspace` evidence payload; `test_review_export.py` role/scope test |
| Security review panel and honest incomplete states | IMPLEMENTED | Workspace `security` payload from Phase 10 gates; UI lists blockers/findings/checks; no PASS fabricated |
| Section/general comments and resolution | IMPLEMENTED (section-level only; no claim/character anchors) | `POST /reviews/{id}/comments`, `/reviews/comments/{id}/resolve`; workspace Comments tab |
| Edit creates new version | IMPLEMENTED | `POST /reviews/{id}/edit` validates, rejects identical content 409, creates N+1 with parent, re-renders and re-checks |
| Regeneration request | IMPLEMENTED (linked source; section mode preserves other sections) | `POST /reviews/{id}/regenerate` links `review_source_version_id`/scope; completion appends version N+1 to the same deliverable; `test_review_remediation.py` section/full tests |
| Version comparison and history | IMPLEMENTED | `GET /reviews/compare`; workspace Versions tab with diff and approval history |
| Version restoration | NOT IMPLEMENTED | No restore endpoint; earlier versions remain openable/comparable |
| Backend-enforced approval lifecycle | IMPLEMENTED | `approve_version`/`reject_version`; latest-only, permissions, eligibility; `test_review_export.py` |
| Approval bound to `(version_id, content_hash)` | IMPLEMENTED | `ApprovalRecord` binding columns; export verifies hash, decision, revocation, clearance and fresh gates |
| Previous approval not valid for modified content | IMPLEMENTED | New version has no approval; classification drift revokes approval with committed audit; `test_evidence_classification_change_revokes_approval` |
| Security blocks approval and export | IMPLEMENTED | Pending/incomplete/fail/blocked/stale gate decisions block; `test_blocked_security_version_cannot_be_approved_or_exported` |
| Direct export bypass refused | IMPLEMENTED | Export endpoints reject unapproved versions and revalidate at download; role/scope tests |
| Real export file generation and ZIP manifest | IMPLEMENTED for operational renderers | Single-file and ZIP downloads, `MANIFEST.json`, `README.txt`, fixed timestamp, sha256 header; `test_review_export.py` |
| Audio/video/subtitle/archive/STIX/SQL/notebook/script exports | BLOCKED (deferred renderers from Phase 09) | Not offered; definitions remain blocked |
| Output Library search/filter/sort/group/review links | IMPLEMENTED, NOT BROWSER-REVIEWED | `artifact-library.tsx`; review links via `content_version_id` |
| Review links from Deliverable Console | IMPLEMENTED | `deliverable-console.tsx` **Review & approve** link when `content_version_id` exists |
| Dashboard output count | IMPLEMENTED | `dashboard.tsx` reads real `listArtifacts` count |
| Help & Tutorials | IMPLEMENTED (static workflow/FAQ page) | `app/help/page.tsx` replaces placeholders with implemented-workflow content |
| Chatbot integration | IMPLEMENTED | `/assistant`; catalog registers `/review`, feature `review` available, accurate review/export facts and navigation reply; assistant remains unable to approve/reject/export; `test_assistant.py` |
| Frontend tests | IMPLEMENTED | `tests/review.test.tsx` plus existing suites: 20 passed; typecheck and production build pass |
| Backend review/export tests | IMPLEMENTED | `tests/integration/test_review_export.py`: 7 passed; `test_review_remediation.py`: 9 passed; `tests/e2e/test_review_export_e2e.py`: 3 journeys passed |
| Browser verification | COMPLETED (manual headless Edge screenshots) | Dashboard, `/review` queue and `/review/[versionId]` workspace rendered with real temp data; all module routes returned HTTP 200; screenshots reviewed. No Playwright dependency added |
