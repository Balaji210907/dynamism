# DYNAMISM — Information Classification Policy (Phase 10)

---

## 1. Classes

| Class | Rank | Meaning |
|---|---:|---|
| PUBLIC | 0 | Safe for any audience |
| INTERNAL | 1 | Internal use only |
| CONFIDENTIAL | 2 | Business confidential |
| PERSONAL_DATA | 3 | Personal data; redact for broad audiences |
| SENSITIVE_INFRASTRUCTURE | 3 | Internal hosts, IPs and topology |
| RESTRICTED | 4 | Restricted project or security material |
| HIGHLY_RESTRICTED | 5 | Highest local sensitivity |
| CREDENTIALS_SECRETS | 6 | Keys, tokens, passwords; always blocks release |

CES keeps its base scale `PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED`. Extended
classes map back to a base class (`services/security/classification.py:to_base`) so an
evidence row or claim never receives an unknown CES value.

## 2. Decision rules

- A source can declare a class in `metadata_json`; CES records `source` provenance.
- Deterministic detection raises the class; it never lowers it.
- An AI suggestion may raise a class only when `allow_ai_escalation` is true. The result
  is marked `ai_suggested` and requires review.
- A lower proposal from AI or a detector is refused. Only a human decision with the
  correct action can lower a class.
- Every decision is written to `classification_assignment` with the previous class,
  source, actor, reason and policy version.

## 3. Propagation

```text
source metadata -> evidence record (CES) -> claim (CES max) -> artifact (max of
content, cited evidence and inspection findings)
```

`_recompute_claim` in `services/ces/service.py` already takes the maximum of the claim
and its linked evidence. Phase 10 keeps that rule and adds artifact-level propagation in
`security.service.evaluate_artifact`.

## 4. AI suggestions

The backend accepts an escalation but records it as AI-proposed with
`requires_review=true`. It refuses a lowering. The API `/security/classify` exercises
this path and is covered by `test_attempt_to_lower_classification_through_scan_api_is_refused`.

## 5. Limitations

- Section-level classification inside one document is not stored as a separate row. The
  document and artifact carry one class, raised by detection.
- Classification does not replace permission checks. A classified file still requires
  project scope and an action.
