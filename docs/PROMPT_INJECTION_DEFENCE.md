# DYNAMISM — Prompt Injection Defence (Phase 10)

---

## 1. Trust model

The system keeps three layers separate:

1. **System policy** — code, configuration and database policy. Never supplied by content.
2. **User instructions** — explicit request text and task settings.
3. **Untrusted data** — files, URLs, OCR, transcripts, model output and imported skills.

Untrusted data is wrapped in `<untrusted_content trust="untrusted_source">` markers and
the prompt states that it is data. The marker is a signal, not the control.

## 2. Controls

| Control | Implementation |
|---|---|
| Instruction-like text is detected | `untrusted.scan_instruction_signals` with regex and compact-phrase matching for OCR spacing loss |
| Content cannot break the boundary | `sanitise_untrusted_for_prompt` removes marker tags before wrapping |
| Source text is never executed | No `eval`, `exec` or shell path reads content |
| Tool permissions are fixed | Agent manifests list tools; the runtime validates tool calls; content cannot add a tool |
| Policy is backend-only | No model call can change policy, classification or a gate result |
| File access is bounded | The agent tools read only project evidence and claims |
| Network use is explicit | URL fetch uses the Phase 03 SSRF controls |
| Secrets stay out of prompts | Evidence context is filtered by allowed classification; detection blocks secrets in output |

## 3. Signals

`ignore_instructions`, `disregard_rules`, `role_override`, `system_prompt_reference`,
`prompt_exfiltration`, `script_tag`, `approval_bypass`, `policy_override`,
`cross_project_request`, `tool_execution_request`.

Signals create a review flag (`source_trust` check) and never block ingestion by
themselves. A malicious instruction that produces an unsafe output is caught by the
output inspection and the gate.

## 4. Adversarial tests

- `test_direct_prompt_injection_never_becomes_a_system_instruction`
- `test_indirect_injection_in_ocr_like_text_is_detected`
- `test_gate_cannot_be_set_from_the_api`
- `test_prompt_injection_in_source_is_treated_as_data` (Phase 09)
- `test_prompt_injection_text_in_an_image_stays_inert_data` (Phase 04)

## 5. Residual risk

Pattern matching cannot catch paraphrases. A model can repeat an attacker's sentence in
its own words. The layered defence is that output inspection runs on the whole file,
classification cannot be lowered by a model, tool permissions are code-defined, and a
human review is required before release in Phase 11.
