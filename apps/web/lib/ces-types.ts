export type CesClaimStatus =
  | "unverified"
  | "awaiting_review"
  | "supported"
  | "partially_supported"
  | "contradicted"
  | "insufficient_evidence"
  | "rejected"
  | "superseded"
  | "withdrawn";

export type CesOrigin = "source_derived" | "user_provided" | "ai_extracted" | "ai_inferred";

export interface CesEvidenceLocation {
  location_type: string;
  page_number: number | null;
  slide_number: number | null;
  sheet_name: string | null;
  row_number: number | null;
  cell_reference: string | null;
  section_path: string | null;
  timestamp_start_ms: number | null;
  timestamp_end_ms: number | null;
  bbox: number[];
}

export interface CesEvidence {
  id: string;
  project_id: string;
  task_id: string;
  source_id: string;
  observation_id: string | null;
  segment_id: string | null;
  source_version: number;
  source_content_hash: string | null;
  modality: string;
  evidence_kind: string;
  text: string;
  text_hash: string;
  location: CesEvidenceLocation;
  provenance: {
    extractor_id: string;
    adapter_version: string;
    model_id: string | null;
    model_version: string | null;
    classification_source: string;
    correction_of: string | null;
    correction_reason: string | null;
    corrected_by: string | null;
  };
  extraction_confidence: number | null;
  confidence_basis: string;
  evidence_class: string;
  uncertainty: string | null;
  classification: string;
  lifecycle_status: string;
  version: number;
  created_at: string | null;
  updated_at: string | null;
}

export interface CesClaim {
  id: string;
  project_id: string;
  task_id: string;
  text: string;
  claim_kind: string;
  origin: CesOrigin;
  verification_status: CesClaimStatus;
  human_review_status: string;
  verification_basis: string;
  extraction_confidence: number | null;
  relationship_confidence: number | null;
  uncertainty: string | null;
  subject_entity_id: string | null;
  time_period: string | null;
  classification: string;
  classification_source: string;
  source_id: string | null;
  observation_id: string | null;
  supersedes_claim_id: string | null;
  version: number;
  verified_at: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface CesLink {
  id: string;
  claim_id: string;
  evidence_id: string;
  role: string;
  relationship_type: string;
  rationale: string;
  established_by: string;
  confidence: number | null;
  status: string;
  version: number;
  created_by: string;
  created_at: string | null;
  evidence?: CesEvidence | null;
}

export interface CesQuantity {
  id: string;
  claim_id: string;
  evidence_id: string | null;
  subject_key: string;
  raw_text: string;
  original_value: string;
  original_unit: string | null;
  normalised_value: number | null;
  normalised_unit: string | null;
  precision: string;
  value_status: string;
  classification: string;
}

export interface CesTemporal {
  id: string;
  claim_id: string;
  evidence_id: string | null;
  subject_key: string;
  raw_text: string;
  normalised: string | null;
  precision: string;
  timezone: string | null;
  certainty: string;
}

export interface CesRevision {
  id: string;
  record_type: string;
  record_id: string;
  version: number;
  change_type: string;
  actor: string;
  reason: string;
  before: Record<string, unknown>;
  after: Record<string, unknown>;
  created_at: string | null;
}

export interface CesClaimDetail {
  claim: CesClaim;
  links: CesLink[];
  quantities: CesQuantity[];
  temporals: CesTemporal[];
  contradiction_ids: string[];
  history: CesRevision[];
  supersedes: CesClaim | null;
  superseded_by: string | null;
}

export interface CesContradiction {
  id: string;
  task_id: string;
  kind: string;
  subject: string;
  left_claim_id: string;
  right_claim_id: string;
  left_evidence_id: string | null;
  right_evidence_id: string | null;
  left_value: string;
  right_value: string;
  status: string;
  resolution: string;
  resolution_rationale: string;
  resolved_by: string | null;
  resolved_at: string | null;
  created_at: string | null;
  updated_at: string | null;
  left_claim?: CesClaim | null;
  right_claim?: CesClaim | null;
}

export interface CesSummary {
  task_id: string;
  project_id: string;
  evidence: { total: number; active: number; by_modality: Record<string, number> };
  claims: { total: number; by_status: Record<string, number>; by_origin: Record<string, number> };
  contradictions: { total: number; by_status: Record<string, number> };
  entities: { total: number };
  relationships: { total: number };
  timeline_events: number;
  latest_snapshot: { id: string; version: number; built_by: string; created_at: string } | null;
  classification_ceiling: string;
  note: string;
}

export interface CesEntity {
  id: string;
  task_id: string;
  name: string;
  canonical_name: string;
  entity_type: string;
  description: string;
  aliases: string[];
  evidence_id: string | null;
  confidence: number | null;
  resolution_status: string;
  resolution_reason: string;
  classification: string;
  version: number;
  created_at: string | null;
}

export interface CesBuildResult {
  task_id: string;
  snapshot_id: string;
  version: number;
  observations: number;
  evidence_created: number;
  skipped_non_claim_observations: number;
  claims_created: number;
  contradictions_detected: number;
  timeline_events: number;
  counts: CesSummary;
  note: string;
}
