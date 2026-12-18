# DYNAMISM — Evidence Verification Specification (Phase 10)

---

## 1. Source of truth

The Canonical Evidence State owns evidence, claims, links and contradictions. Phase 10
adds no second evidence store. `services/security/verification.py` reads CES rows for the
task and evaluates the factual blocks of the generated content.

## 2. Statuses

| Status | Meaning |
|---|---|
| supported | The block text appears in the cited evidence |
| partially_supported | At least 60% of the block terms appear in the cited evidence |
| unsupported | No evidence is cited, a reference does not resolve, or a number is absent from the source |
| contradicted | The evidence is marked CONTRADICTING or has an unresolved CES contradiction |
| requires_human_review | The evidence resolves but does not contain the block text |
| unverifiable | A non-factual block with a number has no citation |
| NOT_CHECKABLE (result) | The task has no CES evidence |

## 3. Rules

- A model's confidence is never used as proof.
- Numbers in a factual block must appear in the cited evidence text.
- A broken evidence reference is a failure, not a warning.
- A contradicted claim blocks release (`FAIL`).
- Unsupported or review-required claims produce `NEEDS_REVIEW`; they do not become facts.
- No evidence at all produces `INCOMPLETE`, never `VERIFIED`.

## 4. Stored record

The gate row stores a verification summary: status, counts, per-block checks with section
id, block index, status, reason, evidence ids and method. It stores no source text.

## 5. Integration

`evaluate_artifact` calls `verify_content` for every generated artifact. The result is a
gate input and is exposed on `GET /security/artifacts/{id}`.

## 6. Limitations

- Text matching uses normalised token overlap, not semantic entailment.
- A correct paraphrase can be marked `requires_human_review`.
- Contradiction detection depends on existing CES rules (same subject and unit, different
  values or dates).
- Phase 11 review is required to confirm review-required claims before export.
