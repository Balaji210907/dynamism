# DYNAMISM — Deliverable Catalogue Specification

| Field | Value |
|---|---|
| Document | DELIVERABLE_CATALOGUE_SPECIFICATION.md |
| Version | 1.0.0 (Phase 01) |
| Status | Specified |
| Implements | C19, C20, C21 |
| Phase | 09 (registry + renderers), 11 (full catalogue) |

---

## 1. Principle

165+ deliverables are **definitions in a registry**, not 165 workflows and not 165 models.

Three separable layers:

```mermaid
flowchart LR
    DEF["Deliverable definition<br/>catalog/outputs/*.yaml"] --> CONTENTGEN["1. Content generation<br/>agents + skills → structured JSON"]
    CONTENTGEN --> SCHEMA["DeliverableContent<br/>section tree, claims, tables, media refs"]
    SCHEMA --> RENDER["2. Rendering<br/>renderer registry → files"]
    RENDER --> ARTEFACT["Artefact<br/>bytes + sha256 + format"]
    DEF -.->|"format list"| RENDER
    DEF -.->|"required sections"| CONTENTGEN
    SCHEMA -->|"claim anchors"| VERIFY["Verification"]
```

- **Content** is structured, schema-validated JSON. It is what review edits, verifies and
  versions.
- **Rendering** is a pure function from content to bytes. It is replaceable and testable
  in isolation.
- **Definitions** declare what content is required, which skills help, which formats are
  allowed, and which gates apply.

An audio deliverable therefore has three distinct things: a script (content), synthesised
speech (an artefact), and an assembled episode with intro/outro (another artefact). A
video has a script, a storyboard, and a render. The registry models this explicitly.

---

## 2. Deliverable definition schema

```yaml
id: sec.vulnerability_assessment
name: Vulnerability Assessment
family: cybersecurity
version: 1.0.0
status: active                 # draft | active | deprecated
purpose: >
  Assess vulnerabilities from technical evidence with severity, affected
  components and remediation, without inventing CVEs or versions.
audiences: [TECHNICAL, INTERNAL, MANAGEMENT]
default_classification: CONFIDENTIAL
required_inputs:
  evidence_roles: [SOURCE]
  min_sources: 1
  required_entities: [VERSION]
required_evidence:
  facts_must_cite: true
  min_supported_claim_ratio: 0.9
workflow:
  generator_agent: content.cybersecurity_analysis
  skills: [cybersecurity.analysis, risk.assessment]
  review_agents: [gov.evidence_verification, gov.consistency]
  template: templates/vulnerability_assessment.jinja
content_schema: schemas/deliverables/vulnerability_assessment.json
sections:
  - { id: summary, title: Summary, required: true, max_words: 200 }
  - { id: findings, title: Findings, required: true, repeatable: true }
  - { id: severity, title: Severity and priority, required: true }
  - { id: remediation, title: Remediation, required: true }
  - { id: limitations, title: Limitations, required: true }
outputs:
  formats: [md, pdf, docx, json]
  default: pdf
  renderers:
    md: renderer.markdown
    pdf: renderer.pdf
    docx: renderer.docx
    json: renderer.json
verification:
  checks: [evidence_linkage, contradiction, secrets, pii, hidden_content, integrity]
  fail_closed: [evidence_linkage, secrets, hidden_content, integrity]
security:
  max_classification: CONFIDENTIAL
  forbid_categories: []
  external_links: strip_for_public
review:
  requires_human: true
  approver_clearance: INTERNAL
  stages: [single]
tests:
  fixtures: fixtures/sec.vulnerability_assessment/
  golden: golden/sec.vulnerability_assessment/
```

### 2.1 Validation rules

| Rule | Failure |
|---|---|
| `content_schema` compiles | Definition rejected |
| Every section in the schema is represented | Rejected |
| `outputs.formats` ⊆ registered renderers | Rejected |
| `workflow.generator_agent` exists and is `ACTIVE` | Rejected |
| Skills exist and are compatible with the audience | Rejected |
| `security.max_classification` ≥ `default_classification` | Rejected |
| `review.requires_human` must be `true` | Rejected (not configurable) |
| Golden fixtures exist for each declared format | Definition stays `draft` |

**`requires_human: true` is fixed.** A definition cannot opt out of human review.

---

## 3. Deliverable content schema (generic shape)

```jsonc
{
  "definition_id": "sec.vulnerability_assessment",
  "version": 1,
  "audience": "TECHNICAL",
  "classification": "CONFIDENTIAL",
  "title": "Vulnerability assessment: ...",
  "metadata": { "generated_at": "...", "evidence_snapshot": "ces_...", "language": "en" },
  "sections": [
    {
      "id": "findings",
      "title": "Findings",
      "blocks": [
        { "type": "paragraph", "text": "...", "claim_ids": ["clm_..."] },
        { "type": "table", "columns": [...], "rows": [...], "claim_ids": [] },
        { "type": "list", "items": [{"text": "...", "claim_ids": ["clm_..."]}] },
        { "type": "media", "kind": "image", "artifact_id": "art_...", "alt": "..." }
      ]
    }
  ],
  "citations": [ { "label": "Incident report p.12", "anchor": "dyn://src_/srcv_/b0017#c412-c658" } ],
  "gaps": [ { "section": "findings", "reason": "no evidence for exploitability" } ]
}
```

Renderers consume this and nothing else. They never call a model.

---

## 4. Renderer registry

| Renderer ID | Output | Library | Status |
|---|---|---|---|
| `renderer.markdown` | `.md` | stdlib | Phase 09 |
| `renderer.html` | `.html` | Jinja + bleach | Phase 09 |
| `renderer.txt` | `.txt` | stdlib | Phase 09 |
| `renderer.json` | `.json` | stdlib | Phase 09 |
| `renderer.yaml` | `.yaml` | PyYAML | Phase 09 |
| `renderer.csv` | `.csv` | stdlib | Phase 09 |
| `renderer.xlsx` | `.xlsx` | openpyxl | Phase 09 |
| `renderer.xml` | `.xml` | lxml | Phase 09 |
| `renderer.pdf` | `.pdf` | ReportLab | Phase 09 |
| `renderer.docx` | `.docx` | python-docx | Phase 09 |
| `renderer.pptx` | `.pptx` | python-pptx | Phase 09 |
| `renderer.svg` | `.svg` | svgwrite | Phase 09 |
| `renderer.png_jpeg` | `.png`, `.jpg` | Pillow | Phase 09 |
| `renderer.wav_mp3` | `.wav`, `.mp3` | Piper + FFmpeg | Phase 11 |
| `renderer.mp4` | `.mp4` | FFmpeg | Phase 11 |
| `renderer.srt_vtt` | `.srt`, `.vtt` | stdlib | Phase 11 |

A renderer must pass: golden structural test, integrity test (reopened with its library),
and a hidden-content test (no notes/metadata unless the definition includes them).

---

## 5. The catalogue (170 definitions)

`ID` is the stable catalogue key. `Out` lists the primary formats. Counts in
§5.13 confirm ≥ 165. Formats marked * deferred to a renderer phase.

### 5.1 Written documents and reports (24)

| ID | Deliverable | Out |
|---|---|---|
| `writ.executive_brief` | Executive brief | MD, PDF, DOCX |
| `writ.management_memo` | Management memo | PDF, DOCX |
| `writ.decision_note` | Decision note | MD, PDF |
| `writ.technical_report` | Technical report | PDF, DOCX |
| `writ.research_summary` | Research summary | MD, PDF |
| `writ.literature_review` | Literature review | PDF, DOCX |
| `writ.policy_document` | Policy document | PDF, DOCX |
| `writ.strategy_paper` | Strategy paper | PDF, DOCX |
| `writ.business_case` | Business case | PDF, DOCX, XLSX |
| `writ.project_charter` | Project charter | PDF, DOCX |
| `writ.status_report` | Status report | MD, PDF |
| `writ.incident_narrative` | Incident narrative | PDF, DOCX |
| `writ.lessons_learned` | Lessons learned | MD, PDF |
| `writ.whitepaper` | Whitepaper | PDF |
| `writ.press_release` | Press release | MD, TXT |
| `writ.faq_document` | FAQ document | MD, HTML |
| `writ.fact_sheet` | Fact sheet | PDF |
| `writ.annotated_bibliography` | Annotated bibliography | MD, PDF |
| `writ.comparison_matrix` | Comparison matrix | XLSX, PDF |
| `writ.meeting_minutes` | Meeting minutes | MD, DOCX |
| `writ.proposal` | Proposal | PDF, DOCX |
| `writ.abstract` | Abstract | TXT, MD |
| `writ.executive_summary_series` | Multi-source executive summary set | PDF |
| `writ.evidence_index` | Evidence index | CSV, PDF |

### 5.2 Cybersecurity and threat intelligence (20)

| ID | Deliverable | Out |
|---|---|---|
| `sec.vulnerability_assessment` | Vulnerability assessment | PDF, DOCX, JSON |
| `sec.threat_brief` | Threat brief | PDF |
| `sec.threat_intel_report` | Threat intelligence report | PDF, JSON |
| `sec.ioc_package` | IOC package | CSV, JSON, STIX* |
| `sec.tactique_mapping` | MITRE ATT&CK mapping | CSV, XLSX |
| `sec.incident_report` | Incident report | PDF, DOCX |
| `sec.postmortem` | Postmortem | MD, PDF |
| `sec.risk_register_entry` | Risk register entries | XLSX, CSV |
| `sec.control_gap_analysis` | Control gap analysis | XLSX, PDF |
| `sec.security_advisory` | Security advisory | MD, PDF |
| `sec.disclosure_notice` | Responsible disclosure notice | MD, TXT |
| `sec.architecture_security_review` | Security architecture review | PDF |
| `sec.red_team_report` | Red team report | PDF |
| `sec.tabletop_scenario` | Tabletop exercise scenario | PDF, DOCX |
| `sec.cyber_hygiene_checklist` | Cyber hygiene checklist | MD, PDF |
| `sec.attack_narrative` | Attack narrative | PDF |
| `sec.exposure_summary` | Exposure summary | PDF, XLSX |
| `sec.provenance_ledger` | Evidence provenance ledger | CSV, JSON |
| `sec.patch_priority_list` | Patch priority list | XLSX, CSV |
| `sec.compliance_evidence_pack` | Compliance evidence pack | ZIP content map, PDF |

### 5.3 Presentations and slides (12)

| ID | Deliverable | Out |
|---|---|---|
| `pres.board_deck` | Board deck | PPTX, PDF |
| `pres.management_review` | Management review deck | PPTX, PDF |
| `pres.technical_briefing` | Technical briefing | PPTX, PDF |
| `pres.incident_briefing` | Incident briefing | PPTX, PDF |
| `pres.training_deck` | Training deck | PPTX, PDF |
| `pres.pitch_deck` | Pitch deck | PPTX, PDF |
| `pres.conference_talk` | Conference talk | PPTX, PDF |
| `pres.one_pager_slides` | One-pager slides | PPTX |
| `pres.speaker_notes_pack` | Speaker notes pack | MD, DOCX |
| `pres.slide_outline` | Slide outline | MD, JSON |
| `pres.workshop_deck` | Workshop deck | PPTX |
| `pres.executive_dashboard_slides` | Executive dashboard slides | PPTX, PDF |

### 5.4 Visual communication (13)

| ID | Deliverable | Out |
|---|---|---|
| `vis.process_diagram` | Process diagram | SVG, PNG |
| `vis.architecture_diagram` | Architecture diagram | SVG, PNG |
| `vis.attack_chain_diagram` | Attack chain diagram | SVG, PNG |
| `vis.timeline_infographic` | Timeline infographic | SVG, PNG, PDF |
| `vis.comparison_chart` | Comparison chart | SVG, PNG |
| `vis.data_storyboard` | Data storyboard | PDF |
| `vis.poster` | Poster | PDF, PNG |
| `vis.one_page_infographic` | One-page infographic | PNG, PDF |
| `vis.icon_set_brief` | Icon set brief | MD |
| `vis.social_card` | Social card | PNG, SVG |
| `vis.print_flyer` | Flyer | PDF |
| `vis.diagram_spec` | Diagram specification | JSON, MD |
| `vis.visual_abstract` | Visual abstract | PNG, PDF |

### 5.5 Social and public communication (15)

| ID | Deliverable | Out |
|---|---|---|
| `soc.public_awareness_post` | Public awareness post | MD, TXT |
| `soc.linkedin_post` | Professional network post | TXT |
| `soc.x_thread` | Short-form thread | TXT |
| `soc.blog_post` | Blog post | MD, HTML |
| `soc.newsletter_issue` | Newsletter issue | MD, HTML |
| `soc.public_statement` | Public statement | MD, PDF |
| `soc.crisis_holding_statement` | Crisis holding statement | MD |
| `soc.community_update` | Community update | MD |
| `soc.internal_announcement` | Internal announcement | MD |
| `soc.talking_points` | Talking points | MD, DOCX |
| `soc.q_and_a_prep` | Q&A preparation | MD |
| `soc.social_calendar` | Social calendar | CSV, XLSX |
| `soc.campaign_brief` | Campaign brief | MD, PDF |
| `soc.microcopy_set` | Product microcopy set | JSON, MD |
| `soc.plain_language_notice` | Plain-language notice | MD, PDF |

### 5.6 Audio (10)

| ID | Deliverable | Out |
|---|---|---|
| `aud.narration_script` | Narration script | MD, TXT |
| `aud.podcast_script` | Podcast script | MD, DOCX |
| `aud.episode_outline` | Episode outline | MD |
| `aud.tts_narration` | Synthesised narration | WAV, MP3 |
| `aud.short_clip` | Short audio clip | WAV, MP3 |
| `aud.interview_prep` | Interview prep audio | MP3 |
| `aud.audiobook_chapter` | Audiobook chapter | MP3 |
| `aud.transcript_cleaned` | Cleaned transcript | TXT, SRT |
| `aud.show_notes` | Show notes | MD |
| `aud.sound_cue_sheet` | Sound cue sheet | CSV |

### 5.7 Video and motion (11)

| ID | Deliverable | Out |
|---|---|---|
| `vid.script` | Video script | MD |
| `vid.storyboard` | Storyboard | PDF, PNG |
| `vid.shot_list` | Shot list | CSV, PDF |
| `vid.subtitle_file` | Subtitles | SRT, VTT |
| `vid.explainer_video` | Explainer video | MP4 |
| `vid.talking_head_cut` | Talking-head cut with captions | MP4, SRT |
| `vid.social_vertical_clip` | Vertical short clip | MP4 |
| `vid.animated_diagram` | Animated diagram | MP4, SVG |
| `vid.title_sequence` | Title sequence | MP4 |
| `vid.audio_description` | Audio description track | VTT, MP3 |
| `vid.thumbnail` | Thumbnail | PNG, JPEG |

### 5.8 Structured data (14)

| ID | Deliverable | Out |
|---|---|---|
| `dat.normalised_dataset` | Normalised dataset | CSV, XLSX, JSON |
| `dat.entity_table` | Entity table | CSV, XLSX |
| `dat.claim_ledger` | Claim ledger | CSV, JSON |
| `dat.evidence_matrix` | Evidence matrix | XLSX |
| `dat.risk_matrix` | Risk matrix | XLSX, PNG |
| `dat.comparison_table` | Comparison table | XLSX, CSV |
| `dat.json_schema_instance` | JSON schema instance | JSON |
| `dat.xml_export` | XML export | XML |
| `dat.yaml_config` | YAML configuration | YAML |
| `dat.kpi_snapshot` | KPI snapshot | XLSX, JSON |
| `dat.timeline_table` | Timeline table | CSV, XLSX |
| `dat.glossary` | Glossary | CSV, JSON |
| `dat.taxonomy` | Taxonomy | YAML, JSON |
| `dat.data_dictionary` | Data dictionary | XLSX, MD |

### 5.9 Operational and workflow documentation (15)

| ID | Deliverable | Out |
|---|---|---|
| `ops.runbook` | Runbook | MD, PDF |
| `ops.sop` | Standard operating procedure | PDF, DOCX |
| `ops.playbook` | Response playbook | PDF, DOCX |
| `ops.checklist` | Checklist | MD, PDF |
| `ops.escalation_matrix` | Escalation matrix | XLSX, PDF |
| `ops.raci_matrix` | RACI matrix | XLSX |
| `ops.workflow_diagram` | Workflow diagram | SVG, PNG |
| `ops.change_request` | Change request | MD, DOCX |
| `ops.rollback_plan` | Rollback plan | MD, PDF |
| `ops.monitoring_plan` | Monitoring plan | MD, PDF |
| `ops.onboarding_guide` | Onboarding guide | MD, PDF |
| `ops.operational_readiness_review` | Operational readiness review | PDF |
| `ops.service_catalogue_entry` | Service catalogue entry | MD, JSON |
| `ops.retention_schedule` | Retention schedule | XLSX, PDF |
| `ops.vendor_assessment` | Vendor assessment | PDF, XLSX |

### 5.10 Education and training (13)

| ID | Deliverable | Out |
|---|---|---|
| `edu.lesson_plan` | Lesson plan | MD, PDF, DOCX |
| `edu.course_outline` | Course outline | MD, PDF |
| `edu.learning_objectives` | Learning objectives | MD, JSON |
| `edu.slide_deck_training` | Training slide deck | PPTX, PDF |
| `edu.quiz` | Quiz | JSON, PDF |
| `edu.answer_key` | Answer key | MD, PDF |
| `edu.exercise_lab` | Lab exercise | MD, PDF |
| `edu.study_guide` | Study guide | MD, PDF |
| `edu.flashcards` | Flashcards | JSON, CSV |
| `edu.assessment_rubric` | Assessment rubric | XLSX, MD |
| `edu.workshop_facilitator_guide` | Facilitator guide | PDF, DOCX |
| `edu.learner_handout` | Learner handout | PDF, DOCX |
| `edu.knowledge_check_game` | Knowledge check game spec | JSON, MD |

### 5.11 Localisation and accessibility (12)

| ID | Deliverable | Out |
|---|---|---|
| `loc.translated_document` | Translated document | PDF, DOCX, MD |
| `loc.localised_slides` | Localised slides | PPTX, PDF |
| `loc.terminology_glossary` | Terminology glossary | CSV, XLSX |
| `loc.cultural_adaptation_note` | Cultural adaptation note | MD |
| `loc.rtl_layout` | Right-to-left layout | HTML, PDF |
| `loc.subtitle_localised` | Localised subtitles | SRT, VTT |
| `loc.accessible_pdf` | Accessible (tagged) PDF | PDF |
| `loc.screen_reader_script` | Screen reader script | TXT |
| `loc.alt_text_pack` | Alt text pack | CSV, JSON |
| `loc.plain_language_version` | Plain-language version | MD, PDF |
| `loc.easy_read_version` | Easy-read version | PDF |
| `loc.caption_pack` | Caption pack | SRT, VTT |

### 5.12 Interactive and application-ready (11)

| ID | Deliverable | Out |
|---|---|---|
| `int.static_site` | Static site bundle | HTML, ZIP |
| `int.dashboard_spec` | Dashboard specification | JSON, MD |
| `int.api_contract` | API contract | YAML, JSON |
| `int.data_model_spec` | Data model specification | SQL, MD |
| `int.state_machine_spec` | State machine spec | JSON, MD |
| `int.form_spec` | Form specification | JSON, MD |
| `int.chatbot_flow` | Conversation flow | JSON, MD |
| `int.notebook` | Analysis notebook | IPYNB |
| `int.automation_script` | Automation script | PY, SH |
| `int.prompt_pack` | Prompt pack (for other local tools) | MD, JSON |
| `int.interactive_report` | Interactive HTML report | HTML, ZIP |

### 5.13 Family counts

| Family | Count |
|---|---|
| Written documents and reports | 24 |
| Cybersecurity and threat intelligence | 20 |
| Presentations and slides | 12 |
| Visual communication | 13 |
| Social and public communication | 15 |
| Audio | 10 |
| Video and motion | 11 |
| Structured data | 14 |
| Operational and workflow documentation | 15 |
| Education and training | 13 |
| Localisation and accessibility | 12 |
| Interactive and application-ready | 11 |
| **Total** | **170** |

`*` STIX export requires an extra renderer; it is `draft` until that renderer exists.

---

## 6. How a definition becomes usable

| Stage | Gate |
|---|---|
| `draft` | Schema valid; may be visible in the catalogue with "preview only" |
| `active` | Golden fixtures pass for all declared formats; at least one integration run through the pipeline |
| `deprecated` | Replaced by a newer definition; still renders existing deliverables |

No definition may be marked `active` before its renderers exist. This prevents the
catalogue from advertising formats the system cannot produce.

---

## 7. Generation pipeline detail

```mermaid
sequenceDiagram
    participant O as Orchestrator
    participant DEF as Definition
    participant CTX as Context builder
    participant AG as Content agent
    participant SK as Skills
    participant SC as Schema validator
    participant V as Verification
    participant R as Renderer
    O->>DEF: load(id, version)
    DEF-->>O: sections, formats, gates
    O->>CTX: audience-scoped evidence bundle
    CTX-->>O: evidence + withheld manifest
    O->>AG: generate sections (schema-constrained)
    AG->>SK: apply selected skills
    SK-->>AG: guidance and outputs
    AG-->>O: DeliverableContent JSON
    O->>SC: validate content schema
    SC-->>O: ok | errors
    O->>V: claim linkage + gates
    V-->>O: results
    O->>R: render requested formats
    R-->>O: artefacts (bytes + hash)
```

---

## 8. Extending the catalogue

1. Write `catalog/outputs/<id>.yaml` with the schema above.
2. Write `schemas/deliverables/<id>.json`.
3. Choose an existing generator agent and skills, or add a new agent (AGENT_ARCHITECTURE).
4. Add fixtures and golden files under `tests/`.
5. Run the definition linter. `active` requires green tests.

No code change is needed to add a deliverable that uses existing agents and renderers.

---

## 9. Acceptance tests

| ID | Test | Pass condition |
|---|---|---|
| DC-01 | Catalogue count | Loader returns ≥ 165 `active`-capable definitions (draft definitions counted in the total, with `draft` status visible) |
| DC-02 | Every definition valid | Loader rejects an invalid one with a field path |
| DC-03 | Renderer availability | A definition declaring an unregistered format fails validation |
| DC-04 | Content/render separation | A render failure leaves the content version intact and reports `RENDER_FAILED` |
| DC-05 | Golden render | Each active format produces structurally matching output |
| DC-06 | Hidden notes | Rendering a deck with notes excluded produces no notes |
| DC-07 | Claim anchors survive rendering | Every citation in content maps to a citation in the artefact |
| DC-08 | Draft definitions are not selectable | A `draft` definition cannot be added to a production task |
| DC-09 | Human review fixed | A definition attempting `requires_human: false` is rejected |

---

## 10. Open questions

| ID | Question |
|---|---|
| Q-045 | Do we render DOCX/PPTX natively, or via LibreOffice for fidelity? |
| Q-046 | Is "170" the target, and how many must be `active` for Phase 09 exit? |
| Q-047 | Should definitions support user-authored custom sections? |
| Q-048 | Do we need a catalogue UI to browse 170 items effectively (facets, search)? |
