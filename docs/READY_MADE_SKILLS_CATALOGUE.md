# Ready-Made Skills Catalogue

Status: **research**, checked 2026-12-13. No skill was installed, downloaded or executed.
Related: [SKILLS_ARCHITECTURE.md](SKILLS_ARCHITECTURE.md),
[SKILL_DISCOVERY_AND_ROUTING_SPECIFICATION.md](SKILL_DISCOVERY_AND_ROUTING_SPECIFICATION.md).

## 1. What "skill" means here

A skill is a package of instructions, optional scripts and optional reference files that
teaches an agent a task. The `SKILL.md` format became a vendor-neutral standard: a folder
with YAML frontmatter (`name`, `description`, optional `license`, `compatibility`,
`metadata`, experimental `allowed-tools`) `[V]`
(https://agentskills.io/specification, checked 2026-12-13). Anthropic donated the
standard to the Agentic AI Foundation, under the Linux Foundation, on 2026-10-22 `[V]`.

Consequence for DYNAMISM: the package format is solved, but **the format has no security
model**. A `SKILL.md` can request shell access in prose and ship scripts. Every skill is
untrusted code until it passes the quarantine process in
[SOFTWARE_SUPPLY_CHAIN_SECURITY_RESEARCH.md](SOFTWARE_SUPPLY_CHAIN_SECURITY_RESEARCH.md).

## 2. The safety rule that governs this catalogue

[R-026] A public skill is never assumed safe. Exposure to a skill requires:
source inspection, dependency review, permission review, a sandbox run, and human
approval, before it can be selected by any agent.

## 3. Capability evaluation

Categories come from the workstream brief. Each row states whether an existing skill is
worth taking, adapting, or ignoring.

| Capability | Public supply | Quality signal | Recommendation | Reason |
|---|---|---|---|---|
| Research and source gathering | large, mostly prompt-only | mixed `[A]` | BUILD (thin) + ADAPT patterns | Depends on our ingestion and CES; a generic skill cannot cite our evidence |
| Summarisation | very large | adequate | BUILD | A prompt + schema; nothing to install |
| Translation | large | varies by language | ADAPT | Needs local model choice and glossary control |
| Content rewriting | large | adequate | BUILD | House style is ours |
| Presentation generation | moderate | a few good ones | ADAPT | The hard part is layout, not prose; see rendering tools |
| Report generation | moderate | mixed | BUILD | Must bind to CES claim IDs |
| Spreadsheet creation | moderate | weak | BUILD on openpyxl | Skills that write XLSX by prose are unreliable `[A]` |
| Data analysis | moderate | mixed | EXPERIMENT | Needs code execution sandbox; high risk |
| Cybersecurity analysis | moderate | risky | REJECT public skills | Offensive tooling; unacceptable risk surface |
| Document extraction | few | n/a | BUILD on Docling | Extraction is our ingestion, not a skill |
| Audio processing | few | n/a | BUILD on FFmpeg + ASR | Deterministic pipeline |
| Video processing | few | n/a | BUILD on FFmpeg | Same |
| Image understanding | few | n/a | BUILD on vision model | Capability, not package |
| Quality assurance | few | n/a | BUILD | Must read our CES and rules |
| Fact-checking | few | n/a | BUILD + ADAPT research | Use claim-checker models, not skills |
| Accessibility | few | mixed | ADAPT | Checklist skills are useful as reference |
| Localisation | moderate | mixed | ADAPT | Same as translation plus formats |

Count: 17 capabilities, 9 BUILD, 6 ADAPT/EXPERIMENT, 1 BUILD-thin+ADAPT, 1 REJECT.

## 4. Skill sources examined (metadata only)

| Source | What it is | Licence | Assessment |
|---|---|---|---|
| https://github.com/agentskills/agentskills `[V]` | Standard and docs | Apache-2.0 code, CC-BY-4.0 docs `[V]` | ADOPT the format |
| https://github.com/anthropics/skills `[V]` | Reference skills | third-party notices in repo `[U]` | LEARN FROM, inspect only |
| https://github.com/DougTrajano/pydantic-ai-skills `[V]` | Skill loader for PydanticAI | MIT `[V]` | LEARN FROM; shows progressive disclosure pattern |
| Skill directories and marketplaces `[C]` | Aggregators with thousands of entries | varies `[U]` | Not trusted as a source of truth; see §6 |

## 5. What a skill package must contain in DYNAMISM

This extends the manifest in [SKILLS_ARCHITECTURE.md](SKILLS_ARCHITECTURE.md) with the
fields the research showed are needed for safe intake:

```yaml
skill_id: skl_01J...
name: report-section-drafter
version: 1.2.0
description: Drafts one report section from CES claims.
capabilities: [text.generate, evidence.read]
inputs: {schema: section_request_v1}
outputs: {schema: section_draft_v1}
dependencies: []
required_models: [text.quality]
required_tools: []
permissions:
  network: none
  filesystem: read_temp
  shell: none
  env: none
  credentials: none
resource_limits: {cpu_seconds: 120, memory_mb: 1024, tokens: 8000}
execution: in_process
verification: [schema_valid, claims_resolvable]
tests: [tests/test_section.py]
license: Apache-2.0
provenance: {source_url: "...", commit: "...", sha256: "..."}
approval: {status: approved, by: "...", date: "2026-12-13"}
```

The four permission fields (`network`, `filesystem`, `shell`, `env`) are the ones that
matter: a skill with `network: any` cannot be approved for Phase 02.

## 6. Why the supply is not as good as it looks

`[A]` Findings from the intake review:

1. **Most "skills" are prompts.** They add no executable capability; their value is the
   wording, which we can write better with our own constraints.
2. **Quality is unmeasured.** Directories rank by installs, not by task success. No
   independent evaluation was found `[U]`.
3. **Security scanning is immature.** Scanners exist (SkillSpector, SkillShield, Snyk
   Agent Scan) but report coverage gaps; SkillShield's own docs admit 13 of 31 malicious
   samples in its red-team set are not covered `[C]`.
4. **Licence is often absent.** A skill folder with no licence file grants no rights.
5. **Prompt injection inside skills is a real channel.** A skill's instructions are
   untrusted text that reaches the model with tool access.

Therefore the catalogue recommends building the 17 capabilities internally and using
public skills as wording references, not dependencies.

## 7. Skills we would write first

| Order | Skill ID proposal | Why first |
|---|---|---|
| 1 | `evidence.extract` | Everything downstream needs verbatim units |
| 2 | `claim.build` | Turns units into typed claims |
| 3 | `draft.section` | Core writing loop with claim binding |
| 4 | `verify.claims` | The unsupported-claim pass |
| 5 | `render.docx` | First export format |
| 6 | `render.pptx` | Second export format |
| 7 | `review.package` | Bundles draft, claims and sources for approval |

## 8. Rejection list

| Item | Reason |
|---|---|
| Any skill that shells out on install | Executes untrusted code before review |
| Any skill requiring an API key | Breaks local-only rule |
| Any skill with `allowed-tools` but no declared permissions | Unauditable |
| Offensive security skills | Out of scope, unacceptable risk |
| Skills that fetch URLs directly | Bypasses SSRF controls in ingestion |

## 9. Open questions

| ID | Question |
|---|---|
| Q-082 | Do we accept `SKILL.md` packages from users at all in Phase 02–03? |
| Q-083 | Which scanner is the gate: SkillSpector, or our own rules plus Semgrep? |
| Q-084 | Do skills run in-process or in a worker with an OS sandbox? |

## 10. Phase 07 decision (2026-12-15)

No public skill package, template or agent package was cloned, downloaded, executed or
activated. Phase 07 uses seven built-in, in-process skills (evidence retrieval, claims
retrieval, source analysis, content summarisation, evidence claim review, governance
quality review, citation attach) with manifests, permissions, declared tests and
provenance (ADR-045). Future external skills stay `QUARANTINED` until there is source and
licence review plus an OS sandbox; Q-082 to Q-084 remain open for that future work. Public
skills remain wording references only. Implementation: `PHASE_07_IMPLEMENTATION_REPORT.md`.
