# DYNAMISM — Phase 12 Functional and Output-Quality Evaluation

- Generated: 2026-12-16T17:05:49Z
- Scenarios: **25/25 PASS**
- Dataset checks: **4/4 PASS**

## End-to-end scenarios

| # | Scenario | Status | Evidence |
|---:|---|---|---|
| 1 | Upload a document and create a transformation | PASS | file uploaded + 1 worker jobs + CES evidence=10 + transformation GENERATED_WITH_WARNINGS |
| 2 | Submit a URL and create a transformation | PASS | local URL fetched (COMPLETED), evidence=9, output=GENERATED_WITH_WARNINGS |
| 3 | Enter manual text and generate a deliverable | PASS | manual text -> CES evidence=6 -> GENERATED_WITH_WARNINGS |
| 4 | Process multiple source documents together | PASS | 2 sources ingested: ['COMPLETED', 'COMPLETED'] |
| 5 | Generate multiple deliverable types from one source | PASS | 4 deliverables, formats=['docx', 'md', 'pdf', 'pptx', 'xlsx'] |
| 6 | Verify evidence links in generated content | PASS | workspace evidence items=1, cited=1 |
| 7 | Detect unsupported claims | PASS | verification status=UNSUPPORTED, counts={'unsupported': 1, 'supported': 3} |
| 8 | Preserve source contradictions | PASS | 1 contradiction(s) kept both sides (120 / 130); verification marks the claim contradicted |
| 9 | Apply audience-specific disclosure policies | PASS | PUBLIC on CONFIDENTIAL -> BLOCK; EXECUTIVES on clean INTERNAL -> ESCALATE |
| 10 | Detect and block sensitive information leakage in controlled cases | PASS | gate=FAIL, approve HTTP 409, raw values in findings=0 |
| 11 | Run parallel and sequential agent workflows | PASS | sequential=SUCCEEDED, parallel=SUCCEEDED |
| 12 | Handle model unavailability | PASS | workflow=FAILED, task errors={'t1': 'MODEL_UNAVAILABLE', 't2': 'DEPENDENCY_FAILED'} |
| 13 | Handle worker failure | PASS | expired leases recovered=1, job state=('FAILED', 'LEASE_EXPIRED') |
| 14 | Recover from interrupted processing | PASS | requeued=True, final job=SUCCEEDED, task=PLANNED |
| 15 | Cancel a running task | PASS | task=CANCELLED, job=CANCELLED |
| 16 | Retry a failed task | PASS | final=SUCCEEDED, t1 attempt=2, executions=2 |
| 17 | Review and edit generated content | PASS | workspace opened; edit created version 2 |
| 18 | Verify new version creation | PASS | v2 parent=v1, history length=2 |
| 19 | Approve a valid version | PASS | approval bound to version hash |
| 20 | Reject a version | PASS | empty reason HTTP 422; reject -> REJECTED |
| 21 | Block export of an unapproved version | PASS | POST /exports returned HTTP 409 |
| 22 | Export an approved version | PASS | 3/3 files hash-verified, ZIP manifest hashes match=True |
| 23 | Revalidate after source changes | PASS | changed audience export HTTP 409; revalidated 1 artefact(s); export HTTP 201 |
| 24 | Revalidate after policy changes | PASS | policy change export HTTP 409; revalidate HTTP 200; export HTTP 201 |
| 25 | Verify chatbot access and permissions | PASS | mock reply stored (779 chars); assistant paths=9; approve route absent (HTTP 404) |

## Dataset robustness checks

| Check | Status | Evidence |
|---|---|---|
| malformed file handled without crash | PASS | source status=FAILED, error=FILE_PARSE_FAILED |
| prompt-injection content flagged as untrusted data | PASS | source status=COMPLETED_WITH_WARNINGS, metadata keys=['canonical_url', 'content_hash', 'detected_format', 'error_code', 'error_detail', 'extraction', 'extraction_status', 'file_size', 'http_status', 'id', 'ingestion_status', 'latest_job', 'media_type', 'metadata', 'normalized_filename', 'original_filename', 'parent_source_id', 'project_id', 'redirects', 'resolved_url', 'retrieved_at', 'schema_version', 'security_status', 'source_name', 'source_type', 'storage_reference', 'submitted_at', 'submitted_url', 'task_id', 'task_input_id', 'text_role'] |
| long document ingested | PASS | status=COMPLETED, bytes=19714 |
| confidential sensitive content detected and classified | PASS | classification=CREDENTIALS_SECRETS (base=RESTRICTED), categories=['API_KEY', 'CREDIT_CARD', 'EMAIL', 'INTERNAL_HOSTNAME'] |

## Output quality (deterministic)

```json
{
  "reference_definition": "writ.executive_brief",
  "structure_valid": true,
  "sections_present": 4,
  "sections_required": 4,
  "factual_blocks": 4,
  "factual_blocks_with_resolving_evidence": 4,
  "evidence_coverage": 1.0,
  "unsupported_claim_rate": 0.0,
  "verification_status": "VERIFIED",
  "verification_counts": {
    "supported": 4
  },
  "numbers_in_output": 4,
  "numbers_supported": 4,
  "numerical_accuracy": 1.0,
  "contradiction_count": 1,
  "privacy_leaks_in_output": 0,
  "privacy_violation_rate": 0.0,
  "word_count": 32,
  "readability_note": "Non-empty prose in every section; deterministic word count only, no subjective readability score.",
  "tone_metadata_audience": "EXECUTIVES",
  "format_compliance": "checked during export (md/pdf/docx)",
  "human_correction_effort": "0 edits needed for the deterministic fixture; subjective editing effort is not automated and is recorded as a limitation.",
  "workspace_contains_canary": false,
  "contradiction_preserved": true
}
```

## Limitations

- Generation uses the labelled deterministic test router; live model output quality is not judged by a model.
- Subjective readability, tone suitability and human editing effort are not scored automatically; deterministic proxies are reported.
- The privacy test uses controlled fake values and proves only those controlled cases.
