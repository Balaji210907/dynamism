"""Build the Phase 09 deliverable catalogue files from the approved specification.

The source of truth for the catalogue list is docs/DELIVERABLE_CATALOGUE_SPECIFICATION.md
(section 5, tables 5.1-5.12). This script reads that table and writes one YAML
definition per deliverable into catalog/outputs/<id>.yaml and one content schema file
into schemas/deliverables/<id>.json, plus catalog/templates.yaml.

Run from the repository root:

    .venv/Scripts/python.exe scripts/build_deliverable_catalogue.py

The generated YAML files are authoritative at runtime; this script only makes
regeneration deterministic and repeatable.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "docs" / "DELIVERABLE_CATALOGUE_SPECIFICATION.md"
OUT_DIR = ROOT / "catalog" / "outputs"
SCHEMA_DIR = ROOT / "schemas" / "deliverables"
TEMPLATE_FILE = ROOT / "catalog" / "templates.yaml"

FAMILIES = {
    "5.1": ("written_documents", "Written documents and reports"),
    "5.2": ("cybersecurity", "Cybersecurity and threat intelligence"),
    "5.3": ("presentations", "Presentations and slides"),
    "5.4": ("visual_communication", "Visual communication"),
    "5.5": ("social_communication", "Social and public communication"),
    "5.6": ("audio", "Audio"),
    "5.7": ("video_motion", "Video and motion"),
    "5.8": ("structured_data", "Structured data"),
    "5.9": ("operational_workflow", "Operational and workflow documentation"),
    "5.10": ("education_training", "Education and training"),
    "5.11": ("localisation_accessibility", "Localisation and accessibility"),
    "5.12": ("interactive_application", "Interactive and application-ready"),
}

RENDERERS = {
    "md": "renderer.markdown",
    "txt": "renderer.txt",
    "html": "renderer.html",
    "json": "renderer.json",
    "yaml": "renderer.yaml",
    "csv": "renderer.csv",
    "xlsx": "renderer.xlsx",
    "xml": "renderer.xml",
    "pdf": "renderer.pdf",
    "docx": "renderer.docx",
    "pptx": "renderer.pptx",
    "svg": "renderer.svg",
    "png": "renderer.png_jpeg",
    "jpg": "renderer.png_jpeg",
    "jpeg": "renderer.png_jpeg",
    # Declared renderers that exist in the registry but are not operational in Phase 09.
    "wav": "renderer.wav_mp3",
    "mp3": "renderer.wav_mp3",
    "mp4": "renderer.mp4",
    "srt": "renderer.srt_vtt",
    "vtt": "renderer.srt_vtt",
    "zip": "renderer.archive_zip",
    "stix": "renderer.stix",
    "sql": "renderer.sql",
    "ipynb": "renderer.notebook",
    "py": "renderer.code_script",
    "sh": "renderer.code_script",
}
# Phase 09 renderers only. Formats outside this set keep their definition visible but
# BLOCKED until their renderer exists (media formats are Phase 11 per the spec).
SUPPORTED_FORMATS = {"md", "txt", "html", "json", "yaml", "csv", "xlsx", "xml", "pdf", "docx", "pptx", "svg", "png", "jpg", "jpeg"}

FORMAT_ALIASES = {
    "markdown": "md",
    "powerpoint": "pptx",
    "excel": "xlsx",
    "zip content map": "zip",
    "zip": "zip",
    "stix": "stix",
    "sql": "sql",
    "py": "py",
    "sh": "sh",
    "ipynb": "ipynb",
}

# The committed Phase 09 release scope: definitions with a real workflow, every
# declared format covered by an operational Phase 09 renderer, and end-to-end tests.
ACTIVE_IDS = [
    # Written documents
    "writ.executive_brief",
    "writ.management_memo",
    "writ.technical_report",
    "writ.status_report",
    "writ.incident_narrative",
    "writ.faq_document",
    # Cybersecurity
    "sec.vulnerability_assessment",
    "sec.threat_intel_report",
    "sec.incident_report",
    "sec.postmortem",
    # Presentations
    "pres.board_deck",
    "pres.management_review",
    "pres.incident_briefing",
    # Visual communication
    "vis.process_diagram",
    "vis.architecture_diagram",
    "vis.timeline_infographic",
    "vis.comparison_chart",
    # Social and public communication
    "soc.public_awareness_post",
    "soc.linkedin_post",
    "soc.blog_post",
    "soc.public_statement",
    "soc.crisis_holding_statement",
    # Audio (scripts only; speech rendering is Phase 11)
    "aud.narration_script",
    "aud.podcast_script",
    "aud.show_notes",
    # Video (scripts and data only; video rendering is Phase 11)
    "vid.script",
    "vid.shot_list",
    # Structured data
    "dat.normalised_dataset",
    "dat.entity_table",
    "dat.claim_ledger",
    "dat.risk_matrix",
    "dat.comparison_table",
    "dat.glossary",
    # Operational and workflow
    "ops.runbook",
    "ops.playbook",
    "ops.checklist",
    "ops.raci_matrix",
    "ops.escalation_matrix",
    # Education and training
    "edu.lesson_plan",
    "edu.course_outline",
    "edu.quiz",
    "edu.flashcards",
    # Localisation and accessibility
    "loc.terminology_glossary",
    "loc.plain_language_version",
    "loc.cultural_adaptation_note",
    "loc.screen_reader_script",
    # Interactive and application-ready
    "int.api_contract",
    "int.dashboard_spec",
    "int.prompt_pack",
]

AUDIENCES = ["GENERAL_PUBLIC", "STUDENTS", "TECHNICAL", "MANAGEMENT", "EXECUTIVES", "RESEARCHERS", "DOMAIN_EXPERTS"]


def _family_from_section(section: str) -> str:
    key = section.split(" ")[0]
    return FAMILIES.get(key, ("written_documents", ""))[0]


def parse_spec() -> list[dict]:
    text = SPEC.read_text(encoding="utf-8")
    entries: list[dict] = []
    current_family = ""
    for line in text.splitlines():
        heading = re.match(r"^### (5\.\d+) ", line)
        if heading:
            current_family = _family_from_section(heading.group(1))
            continue
        row = re.match(r"^\|\s*`([^`]+)`\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|$", line)
        if not row or not current_family:
            continue
        raw_id, name, raw_formats = row.group(1).strip(), row.group(2).strip(), row.group(3).strip()
        if not re.match(r"^[a-z]+\.[a-z0-9_]+$", raw_id):
            continue
        formats: list[str] = []
        for token in re.split(r",\s*", raw_formats):
            cleaned = token.replace("*", "").strip().lower()
            if not cleaned:
                continue
            cleaned = FORMAT_ALIASES.get(cleaned, cleaned)
            if cleaned not in formats:
                formats.append(cleaned)
        entries.append({"id": raw_id, "name": name, "family": current_family, "formats": formats})
    return entries


def section_preset(entry: dict) -> tuple[str, list[dict], str]:
    """Return (template id, sections, category key) for one deliverable."""
    did = entry["id"]
    name = entry["name"].lower()
    formats = entry["formats"]
    text = f"{did} {name}"

    if "pptx" in formats:
        return (
            "template.slides",
            [
                {"id": "context", "title": "Context", "required": True},
                {"id": "findings", "title": "Findings", "required": True},
                {"id": "analysis", "title": "Analysis", "required": True},
                {"id": "recommendations", "title": "Recommendations", "required": True},
                {"id": "next_steps", "title": "Next Steps", "required": True},
            ],
            "slides",
        )
    if did.startswith("vis.") or did == "ops.workflow_diagram":
        return (
            "template.visual",
            [{"id": "visual", "title": entry["name"], "required": True, "visual": True}],
            "visual",
        )
    if did.startswith("dat.") or any(
        token in text for token in ("matrix", "register entry", "ioc package", "table", "schedule", "calendar")
    ):
        return (
            "template.tabular",
            [
                {"id": "data", "title": "Data", "required": True, "tabular": True},
                {"id": "notes", "title": "Notes", "required": False},
            ],
            "tabular",
        )
    if did.startswith("aud.") or did.startswith("vid.") or "script" in name:
        return (
            "template.script",
            [
                {"id": "script", "title": "Script", "required": True},
                {"id": "notes", "title": "Production Notes", "required": False},
            ],
            "script",
        )
    if did.startswith("soc."):
        return (
            "template.social",
            [
                {"id": "message", "title": "Message", "required": True},
                {"id": "key_points", "title": "Key Points", "required": True},
                {"id": "call_to_action", "title": "Call to Action", "required": False},
            ],
            "social",
        )
    if did.startswith("edu."):
        return (
            "template.education",
            [
                {"id": "overview", "title": "Overview", "required": True},
                {"id": "objectives", "title": "Learning Objectives", "required": True},
                {"id": "content", "title": "Content", "required": True},
                {"id": "activities", "title": "Activities", "required": False},
                {"id": "assessment", "title": "Assessment", "required": False},
            ],
            "education",
        )
    if did.startswith("loc."):
        return (
            "template.document",
            [
                {"id": "summary", "title": "Summary", "required": True},
                {"id": "content", "title": "Content", "required": True},
                {"id": "notes", "title": "Notes", "required": False},
            ],
            "localisation",
        )
    if did.startswith("int."):
        return (
            "template.spec",
            [
                {"id": "overview", "title": "Overview", "required": True},
                {"id": "specification", "title": "Specification", "required": True},
                {"id": "notes", "title": "Notes", "required": False},
            ],
            "spec",
        )
    if did.startswith("ops."):
        if any(token in name for token in ("checklist",)):
            return (
                "template.checklist",
                [
                    {"id": "checklist", "title": "Checklist", "required": True},
                    {"id": "notes", "title": "Notes", "required": False},
                ],
                "checklist",
            )
        return (
            "template.procedure",
            [
                {"id": "purpose", "title": "Purpose", "required": True},
                {"id": "steps", "title": "Steps", "required": True},
                {"id": "verification", "title": "Verification", "required": True},
                {"id": "notes", "title": "Notes", "required": False},
            ],
            "procedure",
        )
    if did.startswith("sec.") or "incident" in name or "postmortem" in name:
        return (
            "template.report",
            [
                {"id": "summary", "title": "Summary", "required": True},
                {"id": "findings", "title": "Findings", "required": True},
                {"id": "analysis", "title": "Analysis", "required": False},
                {"id": "recommendations", "title": "Recommendations", "required": True},
                {"id": "limitations", "title": "Limitations", "required": True},
                {"id": "references", "title": "References", "required": False},
            ],
            "report",
        )
    if any(token in name for token in ("memo", "decision note", "change request", "business case", "proposal")):
        return (
            "template.memo",
            [
                {"id": "purpose", "title": "Purpose", "required": True},
                {"id": "background", "title": "Background", "required": True},
                {"id": "findings", "title": "Findings", "required": True},
                {"id": "recommendations", "title": "Recommendations", "required": True},
                {"id": "references", "title": "References", "required": False},
            ],
            "memo",
        )
    if any(token in name for token in ("brief", "summary", "abstract", "fact sheet", "one-pager", "notice", "press release")):
        return (
            "template.brief",
            [
                {"id": "summary", "title": "Summary", "required": True},
                {"id": "key_points", "title": "Key Points", "required": True},
                {"id": "recommendations", "title": "Recommendations", "required": False},
                {"id": "references", "title": "References", "required": False},
            ],
            "brief",
        )
    return (
        "template.report",
        [
            {"id": "summary", "title": "Summary", "required": True},
            {"id": "findings", "title": "Findings", "required": True},
            {"id": "recommendations", "title": "Recommendations", "required": False},
            {"id": "limitations", "title": "Limitations", "required": True},
            {"id": "references", "title": "References", "required": False},
        ],
        "report",
    )


def purpose_for(entry: dict) -> str:
    return (
        f"Produce the deliverable type '{entry['name']}' from permitted task evidence for the selected audience. "
        "Use traceable source references and do not invent facts, numbers, dates or names."
    )


def content_schema(entry: dict, sections: list[dict]) -> dict:
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": f"https://dynamism.local/schemas/deliverables/{entry['id']}.json",
        "title": f"{entry['name']} content schema",
        "description": "Deliverable-specific content contract. Sections and blocks follow the generic DeliverableContent shape.",
        "x-definition-id": entry["id"],
        "x-required-sections": [section["id"] for section in sections if section.get("required")],
        "x-section-ids": [section["id"] for section in sections],
        "type": "object",
        "required": ["definition_id", "title", "sections", "citations", "gaps"],
        "additionalProperties": False,
        "properties": {
            "definition_id": {"type": "string", "const": entry["id"]},
            "title": {"type": "string", "minLength": 1, "maxLength": 300},
            "subtitle": {"type": "string", "maxLength": 400},
            "sections": {
                "type": "array",
                "minItems": len([s for s in sections if s.get("required")]),
                "items": {
                    "type": "object",
                    "required": ["id", "title", "blocks"],
                    "additionalProperties": False,
                    "properties": {
                        "id": {"type": "string"},
                        "title": {"type": "string"},
                        "blocks": {"type": "array", "items": {"type": "object"}},
                    },
                },
            },
            "citations": {"type": "array", "items": {"type": "object"}},
            "gaps": {"type": "array", "items": {"type": "object"}},
            "metadata": {"type": "object"},
        },
    }


def to_yaml(entry: dict, sections: list[dict], template: str, category: str, active: bool) -> str:
    formats = entry["formats"]
    default_format = formats[0] if formats else "md"
    lines = [
        f"id: {entry['id']}",
        f"name: {json.dumps(entry['name'])}",
        f"family: {entry['family']}",
        f"category: {category}",
        "version: 1.0.0",
        f"status: {'active' if active else 'draft'}",
        f"purpose: {json.dumps(purpose_for(entry))}",
        f"audiences: [{', '.join(AUDIENCES)}]",
        "default_classification: INTERNAL",
        "required_inputs:",
        "  evidence_roles: [SOURCE]",
        "  min_sources: 1",
        "required_evidence:",
        "  facts_must_cite: true",
        "  min_supported_claim_ratio: 0.0",
        "workflow:",
        "  generator_agent: content.deliverable_generation",
        "  skills: [evidence.retrieval, deliverable.composition, citation.attach]",
        "  review_agents: [governance.evidence_review]",
        f"  template: {template}",
        f"content_schema: schemas/deliverables/{entry['id']}.json",
        "sections:",
    ]
    for section in sections:
        extras = []
        for key, value in section.items():
            if key in {"id", "title"}:
                continue
            if isinstance(value, bool):
                extras.append(f"{key}: {'true' if value else 'false'}")
            else:
                extras.append(f"{key}: {json.dumps(value)}")
        lines.append(
            "  - {"
            f"id: {section['id']}, title: {json.dumps(section['title'])}"
            + (", " + ", ".join(extras) if extras else "")
            + "}"
        )
    lines.extend(
        [
            "outputs:",
            f"  formats: [{', '.join(formats)}]",
            f"  default: {default_format}",
            "  renderers:",
        ]
    )
    for fmt in formats:
        renderer = RENDERERS.get(fmt, f"unregistered.{fmt}")
        lines.append(f"    {fmt}: {renderer}")
    lines.extend(
        [
            "verification:",
            "  checks: [schema, required_sections, evidence_linkage, numbers_preserved, language]",
            "  fail_closed: [schema, required_sections]",
            "security:",
            "  max_classification: CONFIDENTIAL",
            "  forbid_categories: []",
            "review:",
            "  requires_human: true",
            "  approver_clearance: INTERNAL",
            "  stages: [single]",
            "tests:",
            "  - test_active_definitions_render_all_declared_formats",
            f"  - test_definition_{entry['id'].replace('.', '_')}_content_schema",
        ]
    )
    return "\n".join(lines) + "\n"


TEMPLATES_YAML = """version: 1
description: >
  Versioned deliverable layout templates. A template controls presentation structure and
  renderer options only. It never presets facts, evidence or citations.
templates:
  - id: template.document
    version: 1.0.0
    description: Standard document layout with numbered headings and references.
    preferred_format: pdf
    include_citations: true
    include_notes: false
  - id: template.brief
    version: 1.0.0
    description: Short brief layout with summary first.
    preferred_format: pdf
    include_citations: true
    include_notes: false
  - id: template.memo
    version: 1.0.0
    description: Memo layout with purpose, background and recommendation.
    preferred_format: pdf
    include_citations: true
    include_notes: false
  - id: template.report
    version: 1.0.0
    description: Report layout with sumfindings, analysis and limitations.
    preferred_format: pdf
    include_citations: true
    include_notes: false
  - id: template.slides
    version: 1.0.0
    description: Presentation layout with one slide per content section.
    preferred_format: pptx
    include_citations: true
    include_notes: false
  - id: template.tabular
    version: 1.0.0
    description: Spreadsheet layout with one sheet per table block.
    preferred_format: xlsx
    include_citations: true
    include_notes: false
  - id: template.visual
    version: 1.0.0
    description: Diagram and infographic layout drawn from structured visual blocks.
    preferred_format: svg
    include_citations: true
    include_notes: false
  - id: template.social
    version: 1.0.0
    description: Public communication layout with message and key points.
    preferred_format: md
    include_citations: true
    include_notes: false
  - id: template.script
    version: 1.0.0
    description: Narration or video script layout with production notes.
    preferred_format: md
    include_citations: true
    include_notes: false
  - id: template.checklist
    version: 1.0.0
    description: Checklist layout with tick boxes.
    preferred_format: pdf
    include_citations: true
    include_notes: false
  - id: template.procedure
    version: 1.0.0
    description: Procedure layout with purpose, steps and verification.
    preferred_format: pdf
    include_citations: true
    include_notes: false
  - id: template.education
    version: 1.0.0
    description: Lesson and training layout.
    preferred_format: pdf
    include_citations: true
    include_notes: false
  - id: template.spec
    version: 1.0.0
    description: Technical specification layout.
    preferred_format: json
    include_citations: true
    include_notes: false
"""


def main() -> None:
    entries = parse_spec()
    assert len(entries) == 170, f"expected 170 catalogue entries, found {len(entries)}"
    ids = [entry["id"] for entry in entries]
    assert len(set(ids)) == len(ids), "duplicate deliverable id in spec"
    for active_id in ACTIVE_IDS:
        assert active_id in ids, f"active id {active_id} is not in the approved catalogue"
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    SCHEMA_DIR.mkdir(parents=True, exist_ok=True)
    active_count = 0
    for entry in entries:
        template, sections, category = section_preset(entry)
        active = entry["id"] in ACTIVE_IDS
        if active:
            unsupported = [fmt for fmt in entry["formats"] if fmt not in SUPPORTED_FORMATS]
            assert not unsupported, f"active definition {entry['id']} declares unsupported formats {unsupported}"
            active_count += 1
        (OUT_DIR / f"{entry['id']}.yaml").write_text(
            to_yaml(entry, sections, template, category, active), encoding="utf-8"
        )
        (SCHEMA_DIR / f"{entry['id']}.json").write_text(
            json.dumps(content_schema(entry, sections), indent=2) + "\n", encoding="utf-8"
        )
    TEMPLATE_FILE.write_text(TEMPLATES_YAML, encoding="utf-8")
    print(f"wrote {len(entries)} definitions ({active_count} active), {len(entries)} schemas, 13 templates")


if __name__ == "__main__":
    main()
