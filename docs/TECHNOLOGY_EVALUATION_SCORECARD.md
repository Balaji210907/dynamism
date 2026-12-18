# Technology Evaluation Scorecard

Status: **specified**. Defines how every candidate in this research workstream is scored.
Related: [RESEARCH_METHODOLOGY.md](RESEARCH_METHODOLOGY.md),
[RESEARCH_DECISION_REGISTER.md](RESEARCH_DECISION_REGISTER.md).

## 1. Purpose

[R-022] A single weighted scorecard is used for all candidates so that a document
generator is not judged by different rules than a model runtime. Weights are fixed
**before** scoring. Scores are never adjusted after a preferred tool is known.

## 2. Dimensions and weights

Ten dimensions, weights sum to 100. The weights follow DYNAMISM's own priorities:
local-first operation and evidence integrity outrank feature richness.

| # | Dimension | Weight | What a high score means |
|---|---|---|---|
| D1 | Functional relevance | 18 | Covers the requirement directly, with little glue code |
| D2 | Technical quality | 12 | Clear design, typed interfaces, tests, low defect density |
| D3 | Local-first compatibility | 15 | Runs fully offline on one Windows machine, no cloud dependency |
| D4 | Security | 15 | Small attack surface, no install scripts, no egress, sandboxable |
| D5 | Licence suitability | 12 | Permissive, commercial use clear, no weight-licence trap |
| D6 | Maintenance | 8 | Recent releases, responsive issues, no archive risk |
| D7 | Integration effort | 6 | Small, well-documented API; low dependency weight |
| D8 | Performance evidence | 5 | Independent measurements exist, not only vendor claims |
| D9 | Extensibility | 5 | Documented extension points, stable plugin model |
| D10 | Long-term viability | 4 | Governance, funding, bus factor, roadmap |

Rationale for the two heaviest: D1 because a tool that does not serve a requirement is
noise, and D3+D4 because a cloud dependency or an unsafe install would break the
product's core promise (local-only inference, evidence integrity).

## 3. Scoring scale

Each dimension is scored 0–5. Half points are allowed only with a written reason.

| Score | Meaning |
|---|---|
| 5 | Excellent, verified |
| 4 | Good, minor gaps |
| 3 | Adequate, needs work |
| 2 | Weak, significant gaps |
| 1 | Poor, barely usable |
| 0 | Fails or unknown-critical |

Weighted score = Σ (score ÷ 5 × weight). Maximum 100.

## 4. Hard gates (applied before scoring)

[R-023] A candidate that fails any gate is not scored. It is recorded as REJECT with
the gate ID as the reason.

| Gate | Rule |
|---|---|
| G1 | The artefact exists and is reachable on the research date |
| G2 | The licence is identified, or the candidate is capped at EXPERIMENT |
| G3 | The candidate can run without sending content to a third-party AI service |
| G4 | No unresolved critical security advisory without a fix |
| G5 | The candidate maps to at least one DYNAMISM requirement |

Gate G1 rejects dead links and renamed projects. Gate G3 is the local-first test: a
hosted API that receives user documents fails, even if it is excellent.

## 5. Score bands and decision caps

| Weighted score | Maximum decision |
|---|---|
| 80–100 | ADOPT |
| 65–79 | ADAPT |
| 50–64 | EXPERIMENT |
| 35–49 | LEARN FROM |
| 0–34 | REJECT |

The band is a ceiling, not an instruction. A tool can score 85 and still be ADAPT
because it needs a compliance change, or EXPERIMENT because our own test data is missing.

## 6. Mandatory automatic caps

[R-024] These caps override a high score:

| Condition | Cap |
|---|---|
| Copyleft licence (GPL/AGPL) in a process we distribute | ADAPT at most, EX·PERIMENT if unclear |
| Non-OSI model weights | EXPERIMENT at most until legal review (Q-063) |
| Archived repository | LEARN FROM at most |
| Requires a cloud API for a core function | REJECT for that function |
| Evaluation only from vendor benchmarks | EXPERIMENT at most |
| No test suite visible | ADAPT at most |
| Unknown dependency tree for a binary we would ship | EXPERIMENT at most |

## 7. Worked example (document extraction)

Scores are ours `[A]`; facts come from
[DOCUMENT_INTELLIGENCE_TOOL_COMPARISON.md](DOCUMENT_INTELLIGENCE_TOOL_COMPARISON.md).

| Dimension | Docling | MinerU | Marker |
|---|---|---|---|
| D1 relevance (18) | 5 | 4 | 4 |
| D2 quality (12) | 4 | 4 | 3 |
| D3 local (15) | 5 | 4 | 4 |
| D4 security (15) | 4 | 3 | 3 |
| D5 licence (12) | 5 | 2 | 1 |
| D6 maintenance (8) | 5 | 4 | 4 |
| D7 effort (6) | 4 | 3 | 4 |
| D8 performance (5) | 3 | 3 | 3 |
| D9 extensibility (5) | 4 | 3 | 3 |
| D10 viability (4) | 4 | 3 | 2 |
| **Weighted** | **90.4** | **67.6** | **56.4** |
| Band | ADOPT | ADAPT | EXPERIMENT |
| Cap applied | none | licence review | GPL code + weight limits |

The example shows the scorecard doing its job: Marker is a capable tool that scores
low because of licensing, not because of quality.

## 8. Where scores are stored

Every scored candidate gets a row in
[RESEARCH_DECISION_REGISTER.md](RESEARCH_DECISION_REGISTER.md) with: ID, name, score,
decision, cap applied, confidence and research date. The register is the single source
of truth; comparison documents may show tables but must match the register.

## 9. Abuse checks

[R-025] Before a comparison table is published, the author answers three questions in
the document:

1. Were the weights changed after the candidates were known? (Must be no.)
2. Is any candidate scored on a dimension with no recorded evidence? (If yes, that
   dimension is scored `[U]` and treated as 0–2, not as a guess.)
3. Does the winner still win if D1 is removed? (If not, say so; relevance is our main
   criterion, but the sensitivity must be visible.)

## 10. Open questions

| ID | Question | Blocks |
|---|---|---|
| Q-063 | Is legal review available for copyleft and weight licences? | Caps in §6 |
| Q-065 | Do we score security with a fixed checklist, or per-candidate judgement? | Consistency of D4 |
