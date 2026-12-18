# Continuous Research System Specification

Status: **specified**. This is a future capability, not built in Phase 01.
Name: **DYNAMISM Research Intelligence** (DRI).
Related: [TECHNOLOGY_DISCOVERY_GRAPH.md](TECHNOLOGY_DISCOVERY_GRAPH.md),
[RESEARCH_AUTOMATION_AND_API_FEASIBILITY.md](RESEARCH_AUTOMATION_AND_API_FEASIBILITY.md).

## 1. Purpose

`[F-001]` DRI keeps the technology picture current: new releases, new papers, new skills,
new vulnerabilities, licence changes, abandoned projects. It recommends; a person decides.
It never installs, executes or integrates external code.

## 2. Non-goals

- Not a public product in Phases 02–12.
- Not a general web crawler.
- Not an autonomous dependency updater.
- Not a replacement for the security review or the licence audit.

## 3. Position in the architecture

```mermaid
flowchart TB
    subgraph DRI["Research Intelligence (separate process)"]
        COL["Collectors"] --> NRM["Normaliser"]
        NRM --> STO["Research store<br/>SQLite"]
        STO --> ANA["Analysis<br/>local models + rules"]
        ANA --> REC["Recommendations"]
        STO --> DASH["Dashboard"]
    end
    subgraph Product["DYNAMISM product"]
        GW["Model Gateway"] --> ROUTER["Model Router"]
        REG["Skill and model registry"]
        AUD["Audit log"]
    end
    ROUTER -. "capability requests only" .-> ANA
    REC -. "human-approved entries" .-> REG
    AUD -. "read-only" .-> STO
```

Rules: DRI has no write access to the product database. It may *propose* registry entries;
a human approves them. It uses the Model Gateway for its own inference, so there is one
place where models run `[F-002]`.

## 4. Source connectors

Each connector declares: source, endpoint, auth, budget, cache policy, trust tier, terms
URL. The full list is in [RESEARCH_SOURCE_DIRECTORY.md](RESEARCH_SOURCE_DIRECTORY.md).

| Connector | Cadence | Budget |
|---|---|---|
| GitHub watchlist | nightly, incremental | ≤ 1,000 requests/h |
| GitHub topic search | weekly | ≤ 500 requests/run |
| Hugging Face Hub | daily for watchlist, weekly for trending | ≤ 300 requests/day |
| arXiv | daily, category windows | 1 request / 3 s |
| OpenReview | weekly | small |
| HN Algolia | every 6 hours | ≤ 500 requests/run |
| Reddit | only if approved | ≤ 100 req/min |
| OSV / KEV | daily | small |
| ClearlyDefined | weekly, batched | ≤ 250 POST/min |
| Scorecard | weekly for watchlist | small |

## 5. Collection and normalisation

Stages: fetch → cache → parse → normalise → deduplicate → link → store.

- Conditional requests avoid re-fetching unchanged records.
- Deduplication key: canonical URL; secondary key: content hash.
- Cross-links: repository ↔ package ↔ release ↔ paper ↔ model ↔ skill.
- Every record keeps `fetched_at`, `source_url`, `raw_hash`, `trust_tier`.
- A record not refreshed within `stale_after` is marked stale, never deleted.

## 6. Analysis engine

Two layers, in this order `[F-003]`:

**Deterministic checks first** (cheap, reproducible):
licence SPDX match, archived flag, release recency, OSV matches, Scorecard score,
dependency count, language/runtime compatibility, binary size, install scripts present.

**Local model analysis second** (qualitative):
summary of the README, claimed capabilities, likely requirement mapping, risk notes. The
model output is stored as a *draft finding* with `evidence_class: A` and `confidence`, and
a human confirms or rejects it.

The distinction the brief requires: a **discovery** is a new record that passes the
deterministic filters. A **validated candidate** has a score, a security check, a licence
check and a human decision.

## 7. Scoring

Use [TECHNOLOGY_EVALUATION_SCORECARD.md](TECHNOLOGY_EVALUATION_SCORECARD.md). Weights and
gates are fixed in configuration. The system may not edit weights; a change is a reviewed
commit.

## 8. Technology discovery graph

Nodes and edges as in [TECHNOLOGY_DISCOVERY_GRAPH.md](TECHNOLOGY_DISCOVERY_GRAPH.md).
The graph is the join between discovery and decisions.

## 9. Human control

| Step | Human role |
|---|---|
| Promote a discovery to candidate | optional (deterministic filter does it) |
| Score a candidate | confirms machine score |
| Run a proof of concept | approves the experiment |
| Adopt a dependency | required, named approver |
| Revoke an approved item | required, recorded |
| Change weights or gates | required, reviewed |

`[F-004]` DRI must never install, execute, or add a dependency to the product. This is a
hard boundary, enforced by process separation and by the absence of credentials that could
modify the product.

## 10. Continuous monitoring

| Watch | Signal | Action |
|---|---|---|
| New release | release feed | re-check licence, re-score, notify |
| Security advisory | OSV, KEV | mark affected, propose upgrade or removal |
| Licence change | licence metadata diff | block new adoption, notify legal |
| Repository archived | GitHub flag | downgrade to LEARN FROM |
| Maintenance decay | no release in 12 months | mark stale, propose alternatives |
| New competitor | topic search hit | add to comparison set |
| New paper | arXiv/OpenReview hit | create a technique record |
| Model version change | Hub API | new registry entry, not a silent update |
| Breaking change | changelog keyword | require re-test |

`[F-005]` When a fact changes, the system creates a **decision review** task. The old
decision stays in history; a new decision supersedes it with a reason.

## 11. Dashboard

Future screens, with the data each needs:

| Screen | Content |
|---|---|
| Inbox | new discoveries, sorted by relevance, with the reason they matched |
| Candidate detail | full research record, score breakdown, evidence links |
| Comparisons | side-by-side scorecards for one category |
| Security alerts | advisories affecting approved items, severity, age |
| Licence watch | items whose licence changed or is unclear |
| Experiments | pending PoCs with owner and status |
| Decisions | ADOPT/ADAPT/LEARN FROM/EXPERIMENT/REJECT, with history |
| Source health | last fetch, quota used, errors, staleness |
| Confidence | findings with low confidence and their gaps |

Every figure shows its source and fetch date. A number with no source is not displayed.

## 12. Data model (sketch)

```sql
research_item(id, kind, canonical_url, title, summary, trust_tier,
              fetched_at, stale_after, raw_hash, source_id)
research_source(id, name, endpoint, terms_url, budget_per_hour, auth_ref)
research_score(item_id, dimension, score, evidence, scored_at, scorer)
research_finding(id, item_id, statement, evidence_class, confidence, created_at)
research_decision(id, item_id, decision, reason, approver, decided_at, supersedes)
research_monitor(item_id, watch_type, last_value, last_checked)
```

## 13. Phasing

| Phase | Scope |
|---|---|
| 02–04 | Nothing. Product first. |
| 05 | Manual research log in Markdown only |
| 08 | Collector for GitHub and arXiv, local store, review list |
| 10 | Scoring, graph, licence and advisory monitoring |
| 12 | Dashboard, if still valuable |

`[A]` Building DRI before the product works would be research about research. The order
above keeps it as a tool that serves decisions, not a product of its own.

## 14. Failure and stop conditions

- If quota or terms make a source unreliable, drop the source, keep the records.
- If local model summaries prove inaccurate in review, disable the analysis layer and keep
  deterministic checks.
- If maintenance of DRI exceeds its value, stop it and return to manual research. This is
  a legitimate outcome, recorded as a decision.

## 15. Open questions

| ID | Question |
|---|---|
| Q-118 | Is DRI internal tooling or a future customer feature? |
| Q-119 | Who reviews the inbox each week? |
| Q-120 | Do we keep a public "technology radar" output for the team? |
