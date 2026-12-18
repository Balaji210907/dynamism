"""CES vocabulary, status rules and provenance mapping.

The rules here are deliberately explicit. Every status the API accepts comes from a
closed set, every transition is listed, and an AI-generated claim can never reach
``supported`` through a deterministic path. Those are correctness rules, not style.
"""

from __future__ import annotations

import json
import re

CLAIM_STATUSES = {
    "unverified",
    "awaiting_review",
    "supported",
    "partially_supported",
    "contradicted",
    "insufficient_evidence",
    "rejected",
    "superseded",
    "withdrawn",
}

# A reviewer may not jump straight from "rejected" back to "supported" without review.
CLAIM_TRANSITIONS: dict[str, set[str]] = {
    "unverified": {"awaiting_review", "supported", "partially_supported", "contradicted", "insufficient_evidence", "rejected", "withdrawn"},
    "awaiting_review": {"supported", "partially_supported", "contradicted", "insufficient_evidence", "rejected", "withdrawn"},
    "supported": {"awaiting_review", "contradicted", "superseded", "withdrawn"},
    "partially_supported": {"supported", "awaiting_review", "contradicted", "superseded", "withdrawn"},
    "contradicted": {"awaiting_review", "supported", "partially_supported", "rejected", "superseded", "withdrawn"},
    "insufficient_evidence": {"awaiting_review", "supported", "partially_supported", "contradicted", "rejected", "withdrawn"},
    "rejected": {"awaiting_review", "superseded", "withdrawn"},
    "superseded": set(),
    "withdrawn": set(),
}

HUMAN_REVIEW_STATUSES = {
    "not_reviewed",
    "in_review",
    "confirmed",
    "rejected",
    "reverification_required",
}

CLAIM_KINDS = {"FACT", "ATTRIBUTION", "OPINION", "PREDICTION", "RECOMMENDATION", "INSTRUCTION", "NOT_CHECKABLE"}
FACTUAL_KINDS = {"FACT", "ATTRIBUTION"}

CLAIM_ORIGINS = {"source_derived", "user_provided", "ai_extracted", "ai_inferred"}
AI_ORIGINS = {"ai_extracted", "ai_inferred"}

EVIDENCE_ROLES = {"PRIMARY", "CORROBORATING", "CONTEXT", "CONTRADICTING"}
SUPPORTING_ROLES = {"PRIMARY", "CORROBORATING"}
RELATIONSHIP_TYPES = {"direct", "inferred"}
EVIDENCE_KINDS = {"QUOTE", "TABLE_CELL", "TRANSCRIPT", "OCR_TEXT", "METADATA", "CORRECTION"}
LIFECYCLE_STATUSES = {"active", "superseded", "withdrawn", "archived"}

CLASSIFICATIONS = ["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"]

CONTRADICTION_STATUSES = {"potential", "confirmed", "resolved", "unresolved", "insufficient_evidence"}
CONTRADICTION_RESOLUTIONS = {
    "unresolved",
    "preferred_left",
    "preferred_right",
    "both_valid_scope_differs",
    "insufficient_evidence",
}

ENTITY_TYPES = {
    "PERSON",
    "ORGANISATION",
    "PRODUCT",
    "SYSTEM",
    "DEVICE",
    "APPLICATION",
    "DOMAIN",
    "IP_ADDRESS",
    "FILE",
    "LOCATION",
    "EVENT",
    "ACCOUNT",
    "OTHER",
}

# Observation types that state something a deliverable could repeat. Summaries and
# profiles are excluded: they are interpretation, not assertions, and must not become
# claims by accident.
CLAIM_OBSERVATION_TYPES = {
    "numeric_fact",
    "entity",
    "data_anomaly",
    "column_trend",
    "column_relationship",
    "chart_data",
    "document_caption",
    "discrepancy_candidate",
    "image_classification",
}

EVIDENCE_KIND_BY_OBSERVATION = {
    "table_structure": "TABLE_CELL",
    "dataset_profile": "TABLE_CELL",
    "structured_profile": "TABLE_CELL",
    "chart_data": "TABLE_CELL",
    "column_relationship": "TABLE_CELL",
    "column_trend": "TABLE_CELL",
    "ocr_text": "OCR_TEXT",
    "ocr_text_summary": "OCR_TEXT",
    "page_ocr_text": "OCR_TEXT",
    "video_frame_text": "OCR_TEXT",
    "transcript": "TRANSCRIPT",
    "transcript_segment": "TRANSCRIPT",
    "speaker_turn": "TRANSCRIPT",
    "speaker_segment": "TRANSCRIPT",
    "document_structure": "METADATA",
    "document_classification": "METADATA",
    "image_metadata": "METADATA",
    "audio_metadata": "METADATA",
    "video_metadata": "METADATA",
    "video_frames": "METADATA",
}

ENTITY_TYPE_BY_KIND = {
    "email": "ACCOUNT",
    "url": "DOMAIN",
    "ip": "IP_ADDRESS",
    "date": "OTHER",
    "money": "OTHER",
}


class CesRuleError(Exception):
    """A CES rule refused the change. The API turns this into a 409 problem."""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(detail)
        self.code = code
        self.detail = detail


def check_classification(value: str) -> str:
    upper = (value or "").upper()
    if upper not in CLASSIFICATIONS:
        raise CesRuleError("INVALID_CLASSIFICATION", f"Unknown classification {value!r}.")
    return upper


def max_classification(*values: str) -> str:
    rank = {name: index for index, name in enumerate(CLASSIFICATIONS)}
    best = "PUBLIC"
    for value in values:
        if value and rank.get(value.upper(), 0) > rank[best]:
            best = value.upper()
    return best


def classification_from_metadata(metadata_json: str | None) -> tuple[str, str]:
    """Return (classification, source) for an ingestion source."""
    try:
        metadata = json.loads(metadata_json or "{}")
    except ValueError:
        metadata = {}
    declared = metadata.get("classification") if isinstance(metadata, dict) else None
    if isinstance(declared, str) and declared.upper() in CLASSIFICATIONS:
        return declared.upper(), "source"
    return "INTERNAL", "default"


def can_transition(current: str, target: str) -> bool:
    return target in CLAIM_TRANSITIONS.get(current, set())


def normalise_text(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").strip().lower())


def claim_status_for_origin(origin: str) -> str:
    """The initial status before any deterministic check runs."""
    return "unverified" if origin == "source_derived" else "awaiting_review"


def origin_for_evidence_class(evidence_class: str) -> str:
    if evidence_class in {"extracted", "deterministic"}:
        return "source_derived"
    if evidence_class in {"model", "estimated"}:
        return "ai_extracted"
    return "ai_inferred"
