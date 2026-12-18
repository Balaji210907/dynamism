# DYNAMISM — Chatbot Navigation and Action Registry

| Field | Value |
|---|---|
| Document | CHATBOT_NAVIGATION_AND_ACTION_REGISTRY.md |
| Version | 1.0.0 (Phase 01) |
| Status | Specified — no registry exists |
| Owner | Architecture + Frontend |

---

## 1. Principle

The assistant never invents a route and never writes code that acts on the UI. It
**selects a registered action** and asks the backend to perform it.

R-019: navigation and UI actions come from a closed registry that is owned by the product,
not from model output.

Why: a model that can produce any path can reach any path; a model that emits a plausible
click can click anything. The registry makes the reachable set finite, reviewable and
testable.

---

## 2. Registries

| Registry | File | Counted at | Loaded by |
|---|---|---|---|
| Routes | `catalog/ui/routes.yaml` | Build | Web and API |
| Actions | `catalog/ui/actions.yaml` | Build | API only |
| Anchors | `catalog/ui/anchors.yaml` | Build | Web |
| Feature states | `catalog/features.yaml` | Build | All |

A registry file that fails schema validation **fails the build**. A route that exists in
the router but not in the registry is a build error, not a warning.

---

## 3. Route entry

```yaml
- id: route.models
  path: /models
  title: Model Management
  section: settings
  phase: 06
  requires: [model.read]
  params: []
  tabs:
    - id: tab.installed
      title: Installed models
    - id: tab.routing
      title: Routing
  keywords: [models, llm, runtime, gpu, vram, quantisation]
  description: >
    Shows installed models, hardware compatibility, routing rules and measured speed.
  restored_state: none
```

| Field | Rule |
|---|---|
| `id` | Stable, dotted, never reused |
| `path` | Must equal a route in the Next.js app; a test compares both sets |
| `phase` | The phase that makes it reachable; earlier phases refuse navigation |
| `requires` | Permission strings checked by the policy enforcer |
| `keywords` | Input to BM25 route matching, not a semantic dump |
| `description` | The only text the model may use to describe the page |
| `restored_state` | Whether the destination can restore task or project context |

---

## 4. Action entry

```yaml
- id: act.open_settings
  kind: NAVIGATE
  target: route.settings
  params:
    tab: {type: string, enum: [general, appearance, security, retention]}
  requires: [settings.read]
  confirm: never
  reversible: true
  audit: false

- id: act.delete_conversation
  kind: MUTATE
  target: conversation.delete
  params:
    conversation_id: {type: string, pattern: "^cnv_[0-9A-Z]{26}$"}
  requires: [conversation.delete]
  confirm: always
  reversible: false
  audit: true

- id: act.start_task
  kind: MUTATE
  target: task.start
  params:
    draft_id: {type: string, pattern: "^drf_[0-9A-Z]{26}$"}
  requires: [task.create]
  confirm: always
  reversible: false
  audit: true
```

### 4.1 Effect classes

| Class | Meaning | Confirmation | Audit |
|---|---|---|---|
| `READ` | Reads state, no change | Never | No |
| `NAVIGATE` | Changes the view only | Never, unless unsaved work would be lost | No |
| `PREPARE` | Creates a draft or a plan, no execution | Never | Yes, low detail |
| `MUTATE` | Changes persisted state | Always | Yes |
| `RELEASE` | Approval or export | Blocked for the assistant entirely | — |

R-020: the assistant has **no** `RELEASE` action. Approval and export stay with the human
in the review workspace. A conversational approval is not an approval.

### 4.2 Confirmation binding

A confirmation covers one action and one argument hash:

```text
confirm_token = HMAC(key, action_id | canonical_args | conversation_id | expires_at)
```

- The token is issued by the UI after the user presses the button, not by the model.
- The server re-computes the hash from the executed arguments. A mismatch is
  `CONFIRMATION_MISMATCH` and the action does not run.
- Tokens expire in 5 minutes and are single use.

This is what stops a model from proposing one action and executing another.

---

## 5. Resolution

```mermaid
flowchart TB
    U["User text"] --> EX["Explicit route or action name?"]
    EX -->|"yes"| POL["Policy check"]
    EX -->|"no"| KW["BM25 over route and action text"]
    KW --> CAND["Top 5 candidates"]
    CAND -->|"one clear winner"| POL
    CAND -->|"ambiguous"| ASK["Ask one clarifying question<br/>with 2-3 named choices"]
    ASK --> POL
    POL -->|"allow"| RUN["Propose card<br/>or execute read"]
    POL -->|"deny"| REF["Explain the denial<br/>from the policy reason code"]
```

| Rule | Value |
|---|---|
| Candidate set | At most 5 routes and 5 actions per turn |
| Minimum score | A candidate needs a keyword hit or an alias match; a pure embedding match alone is not enough to navigate |
| Ambiguity | Two candidates within 10 % score produce a question, never a guess |
| Unreachable route | Say the phase, do not navigate |
| Denied action | Name the missing permission, not the policy internals |
| Loop guard | A navigation request that repeats within 3 turns offers the sidebar path instead |

Published evidence says tool selection, not JSON syntax, is the weak point: retrieval of
a small candidate set raises selection accuracy sharply, and models often emit valid calls
with wrong arguments. The registry design answers both: small candidate set, server-side
argument validation. Sources:
[ACADEMIC_RESEARCH_AND_TECHNIQUES.md](ACADEMIC_RESEARCH_AND_TECHNIQUES.md).

---

## 6. Context preservation

| Situation | Behaviour |
|---|---|
| Navigating away from an unsaved task draft | Confirm, then keep the draft and restore it on return |
| Navigating to a page with a project filter | Keep the current project if the page supports it |
| Navigating to a page that does not support the project | Say so, offer the closest page that does |
| Returning to the conversation | The plan card still points at the live task |
| Deep link from an answer | The link carries `project_id` and the object ID, never content |

The assistant carries **identifiers**, not content, between surfaces.

---

## 7. What is forbidden

| Forbidden | Reason |
|---|---|
| Arbitrary path construction | Bypasses permissions and the route census |
| `eval`, generated JavaScript, generated SQL | Unbounded effect; no review surface |
| A single generic `navigate(path)` tool | Equivalent to arbitrary path access |
| A generic `http_request` tool | Becomes an exfiltration and SSRF path |
| Model-authored confirmation | Confirmation must originate from the user's click |
| Actions that change classification or policy | Security changes need the security workspace |
| Actions that install a model or a skill | Intake is a separate, reviewed flow |

Code-execution modes exist in other agent designs, but they require a sandbox with
resource limits and monitoring. DYNAMISM does not need them for navigation, so it does
not carry that surface. See [INTEGRATION_OPPORTUNITIES.md](INTEGRATION_OPPORTUNITIES.md).

---

## 8. Audit

| Event | When | Fields |
|---|---|---|
| `assistant.action.proposed` | A card is shown | action id, argument hash, conversation id |
| `assistant.action.confirmed` | The user confirms | action id, argument hash, latency |
| `assistant.action.executed` | Success | action id, target id, result code |
| `assistant.action.denied` | Policy refusal | reason code, required permission |
| `assistant.navigation` | A view changes | route id, from route id |

No event contains page text, form values or file names. Metadata only, as required by
[SECURITY_AND_PRIVACY_ARCHITECTURE.md](SECURITY_AND_PRIVACY_ARCHITECTURE.md) §11.

---

## 9. Tests

| ID | Test | Pass |
|---|---|---|
| NA-01 | Route set equality | Router routes equal registry routes, both directions |
| NA-02 | Action schema | Every action validates against the action schema |
| NA-03 | Unknown route | Never navigates, always explains |
| NA-04 | Permission denial | Denied action never executes, reason code shown |
| NA-05 | Confirmation binding | Argument swap is rejected |
| NA-06 | Unsaved work | Navigation with a dirty draft asks first |
| NA-07 | Ambiguity | Two close candidates produce a question |
| NA-08 | Phase gate | A Phase 11 route is unreachable in a Phase 09 build |
| NA-09 | No release action | The action set contains no `RELEASE` kind |
| NA-10 | Loop guard | Three repeated requests do not loop |

---

## 10. Open questions

| ID | Question |
|---|---|
| Q-134 | Do we expose keyboard shortcuts as actions, so "press g t" is executable? |
| Q-135 | Should route descriptions be written for the model, or derived from the UI copy? |
| Q-136 | Is a tab a route parameter or a separate route? |
