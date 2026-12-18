"""CES response shapes. No ORM object leaves the API layer."""

from __future__ import annotations

import json
from datetime import datetime

from ...db.models import (
    CesContradiction,
    CesEntity,
    CesEntityAttribute,
    CesEvent,
    CesQuantity,
    CesRelationship,
    CesRevision,
    CesTemporal,
    Claim,
    ClaimEvidence,
    EvidenceRecord,
)


def iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    return value.isoformat().replace("+00:00", "Z")


def _load(raw: str | None, fallback: object) -> object:
    try:
        return json.loads(raw or "")
    except ValueError:
        return fallback


def evidence_to_dict(evidence: EvidenceRecord) -> dict[str, object]:
    return {
        "id": evidence.id,
        "project_id": evidence.project_id,
        "task_id": evidence.task_id,
        "source_id": evidence.source_id,
        "observation_id": evidence.observation_id,
        "segment_id": evidence.segment_id,
        "source_version": evidence.source_version,
        "source_content_hash": evidence.source_content_hash,
        "modality": evidence.modality,
        "evidence_kind": evidence.evidence_kind,
        "text": evidence.text,
        "text_hash": evidence.text_hash,
        "location": {
            "location_type": evidence.location_type,
            "page_number": evidence.page_number,
            "slide_number": evidence.slide_number,
            "sheet_name": evidence.sheet_name,
            "row_number": evidence.row_number,
            "cell_reference": evidence.cell_reference,
            "section_path": evidence.section_path,
            "timestamp_start_ms": evidence.timestamp_start_ms,
            "timestamp_end_ms": evidence.timestamp_end_ms,
            "bbox": _load(evidence.bbox_json, []),
        },
        "provenance": {
            "extractor_id": evidence.extractor_id,
            "adapter_version": evidence.adapter_version,
            "model_id": evidence.model_id,
            "model_version": evidence.model_version,
            "classification_source": evidence.classification_source,
            "correction_of": evidence.correction_of,
            "correction_reason": evidence.correction_reason,
            "corrected_by": evidence.corrected_by,
        },
        "extraction_confidence": evidence.extraction_confidence,
        "confidence_basis": evidence.confidence_basis,
        "evidence_class": evidence.evidence_class,
        "uncertainty": evidence.uncertainty,
        "classification": evidence.classification,
        "lifecycle_status": evidence.lifecycle_status,
        "version": evidence.version,
        "created_at": iso(evidence.created_at),
        "updated_at": iso(evidence.updated_at),
    }


def link_to_dict(link: ClaimEvidence) -> dict[str, object]:
    return {
        "id": link.id,
        "claim_id": link.claim_id,
        "evidence_id": link.evidence_id,
        "role": link.role,
        "relationship_type": link.relationship_type,
        "rationale": link.rationale,
        "established_by": link.established_by,
        "confidence": link.confidence,
        "status": link.status,
        "version": link.version,
        "created_by": link.created_by,
        "created_at": iso(link.created_at),
        "updated_at": iso(link.updated_at),
    }


def claim_to_dict(claim: Claim) -> dict[str, object]:
    return {
        "id": claim.id,
        "project_id": claim.project_id,
        "task_id": claim.task_id,
        "text": claim.text,
        "claim_kind": claim.claim_kind,
        "origin": claim.origin,
        "verification_status": claim.verification_status,
        "human_review_status": claim.human_review_status,
        "verification_basis": claim.verification_basis,
        "extraction_confidence": claim.extraction_confidence,
        "relationship_confidence": claim.relationship_confidence,
        "uncertainty": claim.uncertainty,
        "subject_entity_id": claim.subject_entity_id,
        "time_period": claim.time_period,
        "classification": claim.classification,
        "classification_source": claim.classification_source,
        "source_id": claim.source_id,
        "observation_id": claim.observation_id,
        "supersedes_claim_id": claim.supersedes_claim_id,
        "version": claim.version,
        "verified_at": iso(claim.verified_at),
        "created_at": iso(claim.created_at),
        "updated_at": iso(claim.updated_at),
    }


def quantity_to_dict(quantity: CesQuantity) -> dict[str, object]:
    return {
        "id": quantity.id,
        "claim_id": quantity.claim_id,
        "evidence_id": quantity.evidence_id,
        "subject_key": quantity.subject_key,
        "raw_text": quantity.raw_text,
        "original_value": quantity.original_value,
        "original_unit": quantity.original_unit,
        "normalised_value": quantity.normalised_value,
        "normalised_unit": quantity.normalised_unit,
        "precision": quantity.precision,
        "value_status": quantity.value_status,
        "classification": quantity.classification,
    }


def temporal_to_dict(temporal: CesTemporal) -> dict[str, object]:
    return {
        "id": temporal.id,
        "claim_id": temporal.claim_id,
        "evidence_id": temporal.evidence_id,
        "subject_key": temporal.subject_key,
        "raw_text": temporal.raw_text,
        "normalised": temporal.normalised,
        "precision": temporal.precision,
        "timezone": temporal.timezone,
        "certainty": temporal.certainty,
    }


def entity_to_dict(entity: CesEntity, *, attribute_count: int | None = None) -> dict[str, object]:
    payload: dict[str, object] = {
        "id": entity.id,
        "task_id": entity.task_id,
        "name": entity.name,
        "canonical_name": entity.canonical_name,
        "entity_type": entity.entity_type,
        "description": entity.description,
        "aliases": _load(entity.aliases_json, []),
        "evidence_id": entity.evidence_id,
        "confidence": entity.confidence,
        "resolution_status": entity.resolution_status,
        "resolution_reason": entity.resolution_reason,
        "classification": entity.classification,
        "version": entity.version,
        "created_at": iso(entity.created_at),
    }
    if attribute_count is not None:
        payload["attribute_count"] = attribute_count
    return payload


def relationship_to_dict(relationship: CesRelationship) -> dict[str, object]:
    return {
        "id": relationship.id,
        "subject_type": relationship.subject_type,
        "subject_id": relationship.subject_id,
        "predicate": relationship.predicate,
        "object_type": relationship.object_type,
        "object_id": relationship.object_id,
        "evidence_id": relationship.evidence_id,
        "relationship_type": relationship.relationship_type,
        "confidence": relationship.confidence,
        "rationale": relationship.rationale,
        "status": relationship.status,
        "created_at": iso(relationship.created_at),
    }


def ces_event_to_dict(event: CesEvent) -> dict[str, object]:
    return {
        "id": event.id,
        "task_id": event.task_id,
        "description": event.description,
        "event_type": event.event_type,
        "start_at": iso(event.start_at),
        "end_at": iso(event.end_at),
        "timezone": event.timezone,
        "precision": event.precision,
        "certainty": event.certainty,
        "entity_ids": _load(event.entity_ids_json, []),
        "evidence_id": event.evidence_id,
    }


def contradiction_to_dict(row: CesContradiction) -> dict[str, object]:
    return {
        "id": row.id,
        "task_id": row.task_id,
        "kind": row.kind,
        "subject": row.subject,
        "left_claim_id": row.left_claim_id,
        "right_claim_id": row.right_claim_id,
        "left_evidence_id": row.left_evidence_id,
        "right_evidence_id": row.right_evidence_id,
        "left_value": row.left_value,
        "right_value": row.right_value,
        "status": row.status,
        "resolution": row.resolution,
        "resolution_rationale": row.resolution_rationale,
        "resolved_by": row.resolved_by,
        "resolved_at": iso(row.resolved_at),
        "created_at": iso(row.created_at),
        "updated_at": iso(row.updated_at),
    }


def revision_to_dict(row: CesRevision) -> dict[str, object]:
    return {
        "id": row.id,
        "record_type": row.record_type,
        "record_id": row.record_id,
        "version": row.version,
        "change_type": row.change_type,
        "actor": row.actor,
        "reason": row.reason,
        "before": _load(row.before_json, {}),
        "after": _load(row.after_json, {}),
        "created_at": iso(row.created_at),
    }


def attribute_to_dict(row: CesEntityAttribute) -> dict[str, object]:
    return {
        "id": row.id,
        "entity_id": row.entity_id,
        "key": row.key,
        "value_text": row.value_text,
        "value_normalised": row.value_normalised,
        "unit": row.unit,
        "evidence_id": row.evidence_id,
        "valid_from": iso(row.valid_from),
        "valid_to": iso(row.valid_to),
        "classification": row.classification,
    }
