# DYNAMISM Documentation — Index

Phase 01 delivers 20 core specification documents, 24 research documents and 13 chatbot
and performance documents. Together they are the engineering contract for Phases 02–12.
Read the core set in the order below.

Phase 02 is implemented: the local application, database, storage, security, job and
event infrastructure, model gateway contracts and assistant shell exist and are tested.
See the Phase 02 documents at the end of this index.

## Reading order

| # | Document | Answers |
|---|---|---|
| 1 | [PRODUCT_REQUIREMENTS.md](PRODUCT_REQUIREMENTS.md) | What must the product do, for whom, and how do we prove it? |
| 2 | [USER_JOURNEYS.md](USER_JOURNEYS.md) | How does a person move through the product? |
| 3 | [UX_DESIGN_SYSTEM.md](UX_DESIGN_SYSTEM.md) | What does it look like, and why? |
| 4 | [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md) | How are the parts arranged? |
| 5 | [INPUT_INGESTION_SPECIFICATION.md](INPUT_INGESTION_SPECIFICATION.md) | How do URLs, prompts and files enter the system safely? |
| 6 | [EVIDENCE_AND_DATA_MODEL.md](EVIDENCE_AND_DATA_MODEL.md) | What is the Canonical Evidence State, and what are the entities? |
| 7 | [MODEL_ROUTER_SPECIFICATION.md](MODEL_ROUTER_SPECIFICATION.md) | How does local inference get selected and scheduled? |
| 8 | [AGENT_ARCHITECTURE.md](AGENT_ARCHITECTURE.md) | What is an agent, and which agents exist? |
| 9 | [SKILLS_ARCHITECTURE.md](SKILLS_ARCHITECTURE.md) | What is a skill, and how is it invoked? |
| 10 | [DELIVERABLE_CATALOGUE_SPECIFICATION.md](DELIVERABLE_CATALOGUE_SPECIFICATION.md) | How do 165+ output types work without 165 workflows? |
| 11 | [SECURITY_AND_PRIVACY_ARCHITECTURE.md](SECURITY_AND_PRIVACY_ARCHITECTURE.md) | How is disclosure controlled? |
| 12 | [HUMAN_REVIEW_AND_EXPORT_SPECIFICATION.md](HUMAN_REVIEW_AND_EXPORT_SPECIFICATION.md) | How does review, approval, versioning and export work? |
| 13 | [STORAGE_AND_DATA_LIFECYCLE.md](STORAGE_AND_DATA_LIFECYCLE.md) | Where does data live, and when is it deleted? |
| 14 | [API_AND_EVENT_CONTRACTS.md](API_AND_EVENT_CONTRACTS.md) | What are the interfaces between components? |
| 15 | [TESTING_AND_ACCEPTANCE_STRATEGY.md](TESTING_AND_ACCEPTANCE_STRATEGY.md) | How do we know it works and stays secure? |
| 16 | [PHASE_ROADMAP.md](PHASE_ROADMAP.md) | In what order do we build it, and what gates us? |
| 17 | [ARCHITECTURE_DECISION_RECORDS.md](ARCHITECTURE_DECISION_RECORDS.md) | What did we decide, and what did we reject? |
| 18 | [RISK_REGISTER.md](RISK_REGISTER.md) | What can go wrong? |
| 19 | [HARDWARE_DISCOVERY_CHECKLIST.md](HARDWARE_DISCOVERY_CHECKLIST.md) | What must we measure before choosing models? |
| 20 | [REQUIREMENT_TRACEABILITY_MATRIX.md](REQUIREMENT_TRACEABILITY_MATRIX.md) | Which requirement maps to which document and phase? |

## Research workstream documents (added after the 20 core documents)

These 24 documents record the Phase 01 research workstream. They inform the architecture
documents above, but they do not replace them.

| # | Document | Answers |
|---|---|---|
| 21 | [RESEARCH_METHODOLOGY.md](RESEARCH_METHODOLOGY.md) | How was the research done, and what are its limits? |
| 22 | [TECHNOLOGY_EVALUATION_SCORECARD.md](TECHNOLOGY_EVALUATION_SCORECARD.md) | How is every candidate scored, with fixed weights? |
| 23 | [OPEN_SOURCE_LANDSCAPE.md](OPEN_SOURCE_LANDSCAPE.md) | What exists in each category? |
| 24 | [GITHUB_REPOSITORY_SHORTLIST.md](GITHUB_REPOSITORY_SHORTLIST.md) | Which repositories are worth a serious look? |
| 25 | [READY_MADE_SKILLS_CATALOGUE.md](READY_MADE_SKILLS_CATALOGUE.md) | Which reusable skills exist, and which should we build? |
| 26 | [AGENT_FRAMEWORK_COMPARISON.md](AGENT_FRAMEWORK_COMPARISON.md) | Which agent framework, if any? |
| 27 | [LOCAL_AI_INFRASTRUCTURE_COMPARISON.md](LOCAL_AI_INFRASTRUCTURE_COMPARISON.md) | Which runtime serves local models on Windows? |
| 28 | [DOCUMENT_INTELLIGENCE_TOOL_COMPARISON.md](DOCUMENT_INTELLIGENCE_TOOL_COMPARISON.md) | Which extractor preserves structure and provenance? |
| 29 | [SECURITY_TOOLING_RESEARCH.md](SECURITY_TOOLING_RESEARCH.md) | Which security tools solve which problem? |
| 30 | [SOFTWARE_SUPPLY_CHAIN_SECURITY_RESEARCH.md](SOFTWARE_SUPPLY_CHAIN_SECURITY_RESEARCH.md) | How do we keep dependencies and skills safe? |
| 31 | [OPEN_SOURCE_LICENCE_AUDIT.md](OPEN_SOURCE_LICENCE_AUDIT.md) | What are the licence traps? |
| 32 | [REDDIT_COMMUNITY_FINDINGS.md](REDDIT_COMMUNITY_FINDINGS.md) | What do practitioners report? |
| 33 | [DEVELOPER_COMMUNITY_INTELLIGENCE.md](DEVELOPER_COMMUNITY_INTELLIGENCE.md) | What do HN, GitHub and DEV say? |
| 34 | [ACADEMIC_RESEARCH_AND_TECHNIQUES.md](ACADEMIC_RESEARCH_AND_TECHNIQUES.md) | Which papers change our design? |
| 35 | [MODEL_AND_CHECKPOINT_CATALOGUE.md](MODEL_AND_CHECKPOINT_CATALOGUE.md) | Which exact checkpoints, at which licence and size? |
| 36 | [SKILL_DISCOVERY_AND_ROUTING_SPECIFICATION.md](SKILL_DISCOVERY_AND_ROUTING_SPECIFICATION.md) | How is a skill selected, and why? |
| 37 | [INTEGRATION_OPPORTUNITIES.md](INTEGRATION_OPPORTUNITIES.md) | What do we integrate, in what order? |
| 38 | [REJECTED_AND_HIGH_RISK_PROJECTS.md](REJECTED_AND_HIGH_RISK_PROJECTS.md) | What did we reject, and why? |
| 39 | [PROOF_OF_CONCEPT_BACKLOG.md](PROOF_OF_CONCEPT_BACKLOG.md) | Which experiments come next? |
| 40 | [RESEARCH_SOURCE_DIRECTORY.md](RESEARCH_SOURCE_DIRECTORY.md) | Which sources are permitted, at what rate? |
| 41 | [RESEARCH_AUTOMATION_AND_API_FEASIBILITY.md](RESEARCH_AUTOMATION_AND_API_FEASIBILITY.md) | Can collection be automated legally? |
| 42 | [TECHNOLOGY_DISCOVERY_GRAPH.md](TECHNOLOGY_DISCOVERY_GRAPH.md) | How are technologies, papers and decisions linked? |
| 43 | [CONTINUOUS_RESEARCH_SYSTEM_SPECIFICATION.md](CONTINUOUS_RESEARCH_SYSTEM_SPECIFICATION.md) | What would a research intelligence system look like? |
| 44 | [RESEARCH_DECISION_REGISTER.md](RESEARCH_DECISION_REGISTER.md) | What was decided, with what confidence? |

## Chatbot and performance documents (added after the research workstream)

These 13 documents specify the conversational assistant and the performance work. Like
the others, they are **specified**, not built.

| # | Document | Answers |
|---|---|---|
| 45 | [AI_CHATBOT_PRODUCT_SPECIFICATION.md](AI_CHATBOT_PRODUCT_SPECIFICATION.md) | What must the assistant do, and what must it never do? |
| 46 | [CHATBOT_SYSTEM_ARCHITECTURE.md](CHATBOT_SYSTEM_ARCHITECTURE.md) | How are the assistant components arranged? |
| 47 | [CHATBOT_KNOWLEDGE_AND_RAG_SPECIFICATION.md](CHATBOT_KNOWLEDGE_AND_RAG_SPECIFICATION.md) | How does the assistant know the product, and stay current? |
| 48 | [CHATBOT_NAVIGATION_AND_ACTION_REGISTRY.md](CHATBOT_NAVIGATION_AND_ACTION_REGISTRY.md) | How does it navigate and act without inventing routes? |
| 49 | [CHATBOT_CONVERSATIONAL_TRANSFORMATION_SPECIFICATION.md](CHATBOT_CONVERSATIONAL_TRANSFORMATION_SPECIFICATION.md) | How does a conversation become a real task? |
| 50 | [CHATBOT_CONTEXT_AND_MEMORY_POLICY.md](CHATBOT_CONTEXT_AND_MEMORY_POLICY.md) | What does the assistant remember, and for how long? |
| 51 | [CHATBOT_UX_AND_INTERACTION_SPECIFICATION.md](CHATBOT_UX_AND_INTERACTION_SPECIFICATION.md) | What does the assistant look and feel like? |
| 52 | [PERFORMANCE_ENGINEERING_STRATEGY.md](PERFORMANCE_ENGINEERING_STRATEGY.md) | How do we make it fast without making it wrong? |
| 53 | [OUTPUT_PROCESSING_PIPELINE_ANALYSIS.md](OUTPUT_PROCESSING_PIPELINE_ANALYSIS.md) | Where does the time actually go, stage by stage? |
| 54 | [PERFORMANCE_BENCHMARKING_METHODOLOGY.md](PERFORMANCE_BENCHMARKING_METHODOLOGY.md) | How do we measure fairly and reproducibly? |
| 55 | [COMPETITIVE_PERFORMANCE_ANALYSIS.md](COMPETITIVE_PERFORMANCE_ANALYSIS.md) | Who are the real comparators, and what is proven? |
| 56 | [PERFORMANCE_OBSERVABILITY_SPECIFICATION.md](PERFORMANCE_OBSERVABILITY_SPECIFICATION.md) | What do we measure locally, and how is it shown? |
| 57 | [PERFORMANCE_ACCEPTANCE_CRITERIA.md](PERFORMANCE_ACCEPTANCE_CRITERIA.md) | When is the assistant and the engine accepted? |

## Phase 02 implementation documents

These 13 documents describe what was built, how to run it, and what it does **not** do.
They are the current state of the code, not a plan.

| # | Document | Answers |
|---|---|---|
| 58 | [ENVIRONMENT_DISCOVERY_REPORT.md](ENVIRONMENT_DISCOVERY_REPORT.md) | What is this machine, and what can it do? |
| 59 | [PHASE_02_IMPLEMENTATION_TRACEABILITY.md](PHASE_02_IMPLEMENTATION_TRACEABILITY.md) | Which Phase 01 requirement does each implementation item satisfy? |
| 60 | [REPOSITORY_ARCHITECTURE.md](REPOSITORY_ARCHITECTURE.md) | How is the code arranged, and which module may import what? |
| 61 | [ARCHITECTURE_OVERVIEW.md](ARCHITECTURE_OVERVIEW.md) | How do the four processes and the data flow work? |
| 62 | [DEVELOPMENT_SETUP.md](DEVELOPMENT_SETUP.md) | How do I set up and run this on Windows 11? |
| 63 | [ENVIRONMENT_VARIABLES.md](ENVIRONMENT_VARIABLES.md) | Which settings exist, and which are secret? |
| 64 | [LOCAL_DEPLOYMENT.md](LOCAL_DEPLOYMENT.md) | How do I run, back up, restore and upgrade a local install? |
| 65 | [TROUBLESHOOTING.md](TROUBLESHOOTING.md) | Why is it not working? |
| 66 | [DATABASE_IMPLEMENTATION.md](DATABASE_IMPLEMENTATION.md) | What are the tables, keys, indexes and migration rules? |
| 67 | [SECURITY_IMPLEMENTATION.md](SECURITY_IMPLEMENTATION.md) | Which threats are controlled, and which are not? |
| 68 | [MODEL_ROUTER_FOUNDATION.md](MODEL_ROUTER_FOUNDATION.md) | What exists of the router, and why is no model registered? |
| 69 | [PERFORMANCE_BASELINE.md](PERFORMANCE_BASELINE.md) | What did one measured run show? |
| 70 | [PHASE_02_IMPLEMENTATION_REPORT.md](PHASE_02_IMPLEMENTATION_REPORT.md) | What passed, what is missing, and can Phase 03 start? |
| 71 | [CANONICAL_EVIDENCE_STATE.md](CANONICAL_EVIDENCE_STATE.md) | How does Phase 05 implement the CES: model, rules, API and limits? |
| 72 | [PHASE_05_IMPLEMENTATION_REPORT.md](PHASE_05_IMPLEMENTATION_REPORT.md) | What passed in Phase 05, what is deferred, and how do I verify it? |
| 73 | [LOCAL_MODEL_ROUTER.md](LOCAL_MODEL_ROUTER.md) | How does Phase 06 route, run and observe local inference? |
| 74 | [HARDWARE_AND_MODEL_INVENTORY.md](HARDWARE_AND_MODEL_INVENTORY.md) | What hardware and models does this machine have, and why these? |
| 75 | [PHASE_06_IMPLEMENTATION_REPORT.md](PHASE_06_IMPLEMENTATION_REPORT.md) | What passed in Phase 06, what is blocked, and how do I verify it? |
| 76 | [PHASE_07_IMPLEMENTATION_REPORT.md](PHASE_07_IMPLEMENTATION_REPORT.md) | What agents and skills exist, how are they secured, and how do I run and verify them? |
| 77 | [PHASE_08_IMPLEMENTATION_REPORT.md](PHASE_08_IMPLEMENTATION_REPORT.md) | How do multi-agent workflows plan, execute, approve and recover? |
| 78 | [PHASE_09_IMPLEMENTATION_REPORT.md](PHASE_09_IMPLEMENTATION_REPORT.md) | How does the transformation engine turn sources into catalogue deliverables? |

## Conventions used in all documents

**Requirement tags.** Every normative statement carries a tag:
`[R-xxx]` for confirmed product requirements, `[D-xxx]` for recommended design decisions,
`[Q-xxx]` for open questions, `[F-xxx]` for future capabilities, `[DEF-x]` for deferred work.

**Identifiers.** All database identifiers are ULIDs with a 3-letter type prefix:
`src_`, `ev_`, `clm_`, `ent_`, `tsk_`, `prj_`, `dlv_`, `ver_`, `rvw_`, `apr_`, `exp_`,
`dwn_`, `aud_`, `mdl_`, `rte_`, `wfe_`, `skl_`, `agt_`.

**Status words.** These words have one meaning each and are not used loosely:
*implemented* (code exists and a test proves the behaviour), *specified* (this document
defines it, no code), *planned* (in a phase), *deferred* (not in Phases 01–12).

**Ports.** Web `127.0.0.1:3000`. API `127.0.0.1:8000`. Model Gateway `127.0.0.1:8100`
(internal only). All bind to loopback, never `0.0.0.0`.

## Diagram index

| Diagram | Document |
|---|---|
| Complete system architecture | SYSTEM_ARCHITECTURE.md |
| Component and data flow | SYSTEM_ARCHITECTURE.md |
| Input ingestion pipeline | INPUT_INGESTION_SPECIFICATION.md |
| Canonical Evidence State | EVIDENCE_AND_DATA_MODEL.md |
| Model Router | MODEL_ROUTER_SPECIFICATION.md |
| Agent and skill execution | AGENT_ARCHITECTURE.md, SKILLS_ARCHITECTURE.md |
| Multi-agent orchestration | SYSTEM_ARCHITECTURE.md, AGENT_ARCHITECTURE.md |
| Security and audience disclosure | SECURITY_ARCHITECTURE.md, DATA_DISCLOSURE_AND_REDACTION_POLICY.md |
| Human review and approval | HUMAN_REVIEW_AND_EXPORT_SPECIFICATION.md |
| Export and download lifecycle | HUMAN_REVIEW_AND_EXPORT_SPECIFICATION.md |
| Deployment architecture | SYSTEM_ARCHITECTURE.md, PHASE_ROADMAP.md |
| Entity relationships | EVIDENCE_AND_DATA_MODEL.md |
| Deliverable generation pipeline | DELIVERABLE_CATALOGUE_SPECIFICATION.md |
| Assistant components | CHATBOT_SYSTEM_ARCHITECTURE.md |
| Assistant security surface | SECURITY_AND_PRIVACY_ARCHITECTURE.md §15 |
| Retrieval pipeline | CHATBOT_KNOWLEDGE_AND_RAG_SPECIFICATION.md |
| Context assembly | CHATBOT_CONTEXT_AND_MEMORY_POLICY.md |
| Processing stages | OUTPUT_PROCESSING_PIPELINE_ANALYSIS.md |
| Knowledge sync | CHATBOT_KNOWLEDGE_AND_RAG_SPECIFICATION.md |

## Phase 10 security documents

| Document | Answers |
|---|---|
| [SECURITY_ARCHITECTURE.md](SECURITY_ARCHITECTURE.md) | What are the security components, boundaries and failure behaviour? |
| [THREAT_MODEL.md](THREAT_MODEL.md) | What are the assets, actors, threats, controls and residual risks? |
| [ACCESS_CONTROL_SPECIFICATION.md](ACCESS_CONTROL_SPECIFICATION.md) | Which actions exist, and how is project scope enforced? |
| [INFORMATION_CLASSIFICATION_POLICY.md](INFORMATION_CLASSIFICATION_POLICY.md) | Which classes exist, and how do they propagate? |
| [DATA_DISCLOSURE_AND_REDACTION_POLICY.md](DATA_DISCLOSURE_AND_REDACTION_POLICY.md) | Which audiences may receive which classes, and what actions follow? |
| [PROMPT_INJECTION_DEFENCE.md](PROMPT_INJECTION_DEFENCE.md) | How is untrusted content kept away from instructions? |
| [OUTPUT_SECURITY_INSPECTION_SPECIFICATION.md](OUTPUT_SECURITY_INSPECTION_SPECIFICATION.md) | What is inspected in each file format? |
| [EVIDENCE_VERIFICATION_SPECIFICATION.md](EVIDENCE_VERIFICATION_SPECIFICATION.md) | How are claims checked against CES? |
| [SECURITY_GATE_AND_RELEASE_POLICY.md](SECURITY_GATE_AND_RELEASE_POLICY.md) | What blocks release, and how is it revalidated? |
| [SECURITY_AUDIT_AND_RETENTION_POLICY.md](SECURITY_AUDIT_AND_RETENTION_POLICY.md) | What is audited, and what is never logged? |
| [SECURITY_TESTING_REPORT.md](SECURITY_TESTING_REPORT.md) | Which security tests were run, and what do they prove? |
| [PHASE_10_COMPLETION_REPORT.md](PHASE_10_COMPLETION_REPORT.md) | What is complete, what is partial, and what remains open? |

## Phase 11 review, export and frontend documents

| Document | Answers |
|---|---|
| [HUMAN_REVIEW_WORKFLOW.md](HUMAN_REVIEW_WORKFLOW.md) | How does a reviewer move through queue, workspace, edit, regenerate, approve, reject and export? |
| [APPROVAL_AND_VERSIONING_SPECIFICATION.md](APPROVAL_AND_VERSIONING_SPECIFICATION.md) | What are the implemented versioning, approval-binding, revocation and permission rules? |
| [EXPORT_AND_DOWNLOAD_SPECIFICATION.md](EXPORT_AND_DOWNLOAD_SPECIFICATION.md) | How are approved files exported, packaged and downloaded safely? |
| [FRONTEND_ARCHITECTURE.md](FRONTEND_ARCHITECTURE.md) | How is the Next.js frontend organised and connected to the backend? |
| [FRONTEND_DESIGN_SYSTEM.md](FRONTEND_DESIGN_SYSTEM.md) | Which implemented tokens, classes and accessibility/responsive rules apply? |
| [CHATBOT_FRONTEND_INTEGRATION.md](CHATBOT_FRONTEND_INTEGRATION.md) | How is the assistant integrated and what is it forbidden to do? |
| [USER_GUIDE.md](USER_GUIDE.md) | How does a user complete the full journey? |
| [PHASE_11_IMPLEMENTATION_REPORT.md](PHASE_11_IMPLEMENTATION_REPORT.md) | What was fixed and how does Phase 11 work end to end? |
| [PHASE_11_REQUIREMENT_TRACEABILITY.md](PHASE_11_REQUIREMENT_TRACEABILITY.md) | Requirement-by-requirement implementation and evidence matrix |
| [PHASE_11_TEST_REPORT.md](PHASE_11_TEST_REPORT.md) | Which commands ran, what passed and what was not verified? |
| [PHASE_11_ACCEPTANCE_REPORT.md](PHASE_11_ACCEPTANCE_REPORT.md) | Final acceptance gates A–P with evidence |
| [PHASE_11_KNOWN_LIMITATIONS.md](PHASE_11_KNOWN_LIMITATIONS.md) | Remaining documented limitations and scope boundaries |
| [PHASE_11_TESTING_REPORT.md](PHASE_11_TESTING_REPORT.md) | Earlier Phase 11 test snapshot (superseded by PHASE_11_TEST_REPORT.md) |
| [PHASE_11_COMPLETION_REPORT.md](PHASE_11_COMPLETION_REPORT.md) | Earlier Phase 11 completion snapshot (superseded by the final reports) |

## Phase 12 evaluation, optimisation and production documents

| Document | Answers |
|---|---|
| [PHASE_12_BASELINE_AUDIT.md](PHASE_12_BASELINE_AUDIT.md) | What existed at Phase 12 start, with actual defects and upstream limits? |
| [PHASE_12_EVALUATION_FRAMEWORK.md](PHASE_12_EVALUATION_FRAMEWORK.md) | What datasets, journeys and measurement methods are used? |
| [PHASE_12_BENCHMARK_RESULTS.md](PHASE_12_BENCHMARK_RESULTS.md) | What did the baseline and optimised benchmarks measure on this machine? |
| [PHASE_12_OUTPUT_QUALITY_REPORT.md](PHASE_12_OUTPUT_QUALITY_REPORT.md) | What quality evidence do the 25 journeys and deterministic checks provide? |
| [PHASE_12_PERFORMANCE_OPTIMISATION_REPORT.md](PHASE_12_PERFORMANCE_OPTIMISATION_REPORT.md) | Which bottlenecks were fixed and what improvement was measured? |
| [PHASE_12_RELIABILITY_REPORT.md](PHASE_12_RELIABILITY_REPORT.md) | How do failure, restart, retry and recovery scenarios behave? |
| [PHASE_12_SECURITY_EVALUATION.md](PHASE_12_SECURITY_EVALUATION.md) | Which security/privacy controls were tested and what remains open? |
| [PHASE_12_DEPLOYMENT_GUIDE.md](PHASE_12_DEPLOYMENT_GUIDE.md) | How is the local production stack started, checked, upgraded and rolled back? |
| [PHASE_12_BACKUP_AND_RECOVERY.md](PHASE_12_BACKUP_AND_RECOVERY.md) | How are backups created, verified and restored? |
| [PHASE_12_DEPENDENCY_AND_LICENCE_AUDIT.md](PHASE_12_DEPENDENCY_AND_LICENCE_AUDIT.md) | What dependencies, versions, advisories and licences exist? |
| [PHASE_12_FINAL_ACCEPTANCE_REPORT.md](PHASE_12_FINAL_ACCEPTANCE_REPORT.md) | Do all mandatory acceptance gates A–R pass with evidence? |
| [PHASE_12_KNOWN_LIMITATIONS.md](PHASE_12_KNOWN_LIMITATIONS.md) | What limits remain after Phase 12? |

## How to keep these documents honest

1. A document may not describe a behaviour as existing. Only code plus a passing test
   can claim that.
2. When a decision changes, add a new ADR. Do not rewrite history in
   ARCHITECTURE_DECISION_RECORDS.md.
3. If two documents disagree, the more specific document wins, and the conflict is
   logged in RISK_REGISTER.md until fixed.
4. Every new capability gets a row in REQUIREMENT_TRACEABILITY_MATRIX.md.
