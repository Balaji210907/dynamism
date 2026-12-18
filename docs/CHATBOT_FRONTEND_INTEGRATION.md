# DYNAMISM — Chatbot Frontend Integration

| Field | Value |
|---|---|
| Document | CHATBOT_FRONTEND_INTEGRATION.md |
| Phase | 11 |
| Status | Existing Phase 02–09 assistant integrated; review/export actions intentionally absent |
| Related | [AI_CHATBOT_PRODUCT_SPECIFICATION.md](AI_CHATBOT_PRODUCT_SPECIFICATION.md), [CHATBOT_NAVIGATION_AND_ACTION_REGISTRY.md](CHATBOT_NAVIGATION_AND_ACTION_REGISTRY.md) |

## 1. Implemented surface

- Page: `/assistant` (`apps/web/components/assistant-workspace.tsx`).
- Uses the existing backend assistant module (`services/assistant/`) and local Model
  Router; every reply displays its provider and mock status.
- Supports conversation creation/selection, streaming or stored replies, navigation help,
  and explicit transformation/agent actions exposed by the backend assistant API.
- Transformation requests from chat call the existing
  `POST /assistant/conversations/{id}/transformations` route; they do not use a separate
  pipeline and are subject to the same policy, project scope and clearance checks.

## 2. Safety properties

- The assistant has no approval, edit, regeneration or export action. It cannot approve a
  version, bypass an eligibility check, or download blocked output. Those capabilities
  require the review endpoints and `RELEASE_APPROVE`/`DELIVERABLE_WRITE`/
  `REVIEW_REGENERATE` permissions, which are not granted to assistant/agent principals.
- The action/navigation registry is closed and versioned; the UI does not execute
  arbitrary model-provided paths or code.
- When the local model/gateway is unavailable the API returns `MODEL_UNAVAILABLE` and the
  UI shows that state; the cached labelled mock provider is used only when the existing
  configuration allows it and is marked as mock.
- Chat conversations are not used as approval evidence and do not change version state.

## 3. Review-context capabilities

- A reviewer can ask the assistant general product-usage questions through the existing
  product knowledge/assistant module.
- The review workspace itself is the authoritative surface for claim, verification,
  security and blocker explanations; those values are loaded directly from review APIs,
  not from chat.
- Phase 11 did not add a dedicated review-explanation retrieval tool or an
  approve/export chatbot action. Chatbot-assisted explanation of every warning and
  chatbot-driven review actions therefore remain follow-up work; the assistant must not
  claim those abilities.

## 4. Tests

Existing assistant integration/unit/security tests from earlier phases remain in the
suite. Phase 11 added no new chatbot bypass path; `tests/security/test_workflows_security.py`
and assistant tests guard permission behaviour. No browser chat test was run in Phase 11.
