# DYNAMISM — Data Disclosure and Redaction Policy (Phase 10)

---

## 1. Audiences and ceilings

| Audience | Highest class rank |
|---|---:|
| PUBLIC | 0 |
| GENERAL_INTERNAL | 1 |
| MANAGEMENT | 2 |
| TECHNICAL_TEAM | 2 |
| SECURITY_TEAM | 3 |
| RESTRICTED_AUTHORISED | 5 |

Deliverable configuration audiences map down: `GENERAL_PUBLIC` and `STUDENTS` to PUBLIC;
`TECHNICAL`, `RESEARCHERS`, `DOMAIN_EXPERTS` to TECHNICAL_TEAM; `MANAGEMENT` and
`EXECUTIVES` to MANAGEMENT. An unknown label maps to PUBLIC.

Selecting an audience never grants access. The route permission is checked separately.

## 2. Actions

| Action | Meaning |
|---|---|
| ALLOW | No restriction |
| MASK | Replace with a masked placeholder |
| GENERALISE | Replace infrastructure detail with a general statement |
| PSEUDONYMIZE | Replace identity with a stable alias |
| REDACT | Remove the value with `[REDACTED:CATEGORY]` |
| EXCLUDE | Omit the content for this audience |
| ESCALATE | Human review required |
| BLOCK | Release is refused |

Action precedence is fixed in `ACTION_SEVERITY`. Credentials always BLOCK. Restricted
content is EXCLUDE below rank 4. Personal data is REDACT below rank 3. Sensitive
infrastructure is GENERALISE below rank 3.

## 3. Detectors

Email, phone, government ID, credit card (Luhn checked), API key prefixes, PEM private
key header, JWT, Bearer token, password assignment, private IPv4, internal hostname
suffix and IBAN. Each finding records category, location, method, confidence,
classification, action and a masked value. Raw values are never persisted or logged.

## 4. Sanitisation

`detection.redact_text` and `mask_text` replace detected spans and return a report of
placeholders. `disclosure.sanitise_for_audience` refuses to produce text for BLOCK,
EXCLUDE or ESCALATE. The system never silently alters the underlying evidence; the
sanitised view is a separate transformation with a recorded decision.

## 5. Limitations

- Masking is not reversible and cannot make a leaked credential safe; that is why a
  credential blocks release.
- A false positive can hide useful content. Findings are visible to authorised users and
  can be reviewed.
- Images are inspected for metadata but not OCR text by the security inspector; their
  result is INCOMPLETE, not PASS.
