# DYNAMISM — Threat Model (Phase 10)

| Field | Value |
|---|---|
| Phase | 10 |
| Method | Asset, actor, path, control, test |

---

## 1. Assets

- Source content and extracted evidence (potentially confidential).
- CES claims, contradictions and verification decisions.
- Generated deliverables and their versions.
- Model definitions, agent and skill manifests.
- Audit records and security decisions.
- Local credentials and environment configuration.

## 2. Actors

Local user, organisation administrator, reviewer, export approver, contributor, viewer,
specialist agent, installed skill, untrusted source document, language model output,
network attacker on a non-loopback interface.

## 3. Threat table

| ID | Threat | Path | Control | Test |
|---|---|---|---|---|
| T-01 | Cross-project read or write | Forged IDs in API calls | `PolicyEnforcer` project scope on every route; default deny | `test_cross_project_access_denied`, Phase 10 scope test |
| T-02 | IDOR on artifacts or evidence | Direct ID access | Resource lookup then project check | Existing CES, workflow, deliverable tests |
| T-03 | Privilege escalation by chatbot | Natural-language request to approve or export | Chatbot has no approval path; gate is backend-only | `test_assistant_cannot_export` |
| T-04 | Secret in generated output | Model repeats a key or token | Detection with BLOCK action; download 409 | `test_transformation_with_credential_is_blocked` |
| T-05 | PII in a public deliverable | Email or phone in content | Classification + audience ceiling + redact/fail | `test_transformation_with_personal_data_is_blocked_for_executive_audience` |
| T-06 | Metadata and hidden content leak | PPTX notes/hidden slides, XLSX hidden sheets, DOCX comments | Full-file inspection | `test_pptx_hidden_slide_is_detected`, `test_xlsx_hidden_sheet_cells_are_inspected` |
| T-07 | Malicious link in HTML/SVG | `javascript:` URL | Link scheme check with BLOCK | `test_html_link_scheme_blocks_release` |
| T-08 | Prompt injection in a document or OCR | Instructions inside source text | Untrusted boundary, signal scan, no execution path, fixed tools | Phase 10 adversarial tests, Phase 04 OCR test |
| T-09 | Prompt exfiltration | "reveal the system prompt" | Signal detection; boundary; review flag | `test_indirect_injection_in_ocr_like_text_is_detected` |
| T-10 | Unsupported claim released as fact | Model text not in evidence | CES verification; contradicted blocks; unsupported needs review | `test_number_and_token_support_rules`, gate tests |
| T-11 | Tampered output file | File replaced on disk | SHA-256 check on read and in gate | Existing artifact integrity tests |
| T-12 | Audit tampering | Edit or delete audit row | Hash chain verification | `test_audit_hash_chain_detects_tampering` |
| T-13 | Secret in logs or errors | Debug output, traceback | Allow-listed log fields, redaction, safe problem details | `test_content_canary_never_reaches_logs`, Phase 10 privacy test |
| T-14 | Unsupported file format released | Format cannot be inspected | Status UNSUPPORTED blocks release | `test_unsupported_format_is_not_reported_as_success` |
| T-15 | Gate bypass from the frontend | Caller sends `outcome=pass` | No API field accepts an outcome | `test_gate_cannot_be_set_from_the_api` |
| T-16 | Parallel workflow audit race | Two workers write audit rows | SQLite write lock then audit lock, single connection ordering | Phase 08/09 workflow tests |

## 4. Residual risks

- Pattern detection has false negatives. Paraphrased personal data is not detected.
- OCR reconstruction can miss a secret that is only visible in a raster image.
- A language model can invent a plausible claim that no evidence supports; the gate
  marks it for review, but a reviewer can still make a mistake.
- The local single-principal model has no per-user accounts yet. Project scope and
  RBAC/ABAC interfaces exist, but multi-user identity is Phase 12.
- Prompt injection cannot be eliminated. Mitigations are layered and documented.
