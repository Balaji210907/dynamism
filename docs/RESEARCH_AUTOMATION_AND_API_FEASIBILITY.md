# Research Automation and API Feasibility

Status: **research and design**. Nothing is automated in Phase 01.
Related: [RESEARCH_SOURCE_DIRECTORY.md](RESEARCH_SOURCE_DIRECTORY.md),
[CONTINUOUS_RESEARCH_SYSTEM_SPECIFICATION.md](CONTINUOUS_RESEARCH_SYSTEM_SPECIFICATION.md).

## 1. Question

Can the Research Intelligence Pipeline collect its data legally, within rate limits, on a
single machine, without sending DYNAMISM content anywhere?

## 2. Feasibility summary

`[A]` Yes for metadata, with three constraints:

1. **Rate limits force a scheduler, not a crawler.** A full sweep of GitHub is impossible
   inside quota. The pipeline must track a bounded watchlist plus targeted queries.
2. **Two sources need approval or a key** (Reddit, Libraries.io). Design must degrade
   gracefully without them.
3. **Community sources are for discovery only.** They never become facts.

## 3. Quota arithmetic (the part that decides the design)

- GitHub authenticated: 5,000 requests/hour `[V]`. One repository record costs about 3
  requests (repo, releases, licence) plus 1 for Scorecard. So roughly **1,200 repositories
  per hour**, or 100 per 5 minutes. A 2,000-repository watchlist is a ~2-hour sweep, which
  is fine nightly but wasteful. Incremental `since` queries are mandatory.
- arXiv: 1 request per 3 seconds `[V]` = 20 per minute. A category sweep must use paging
  and a date window, not a full re-read.
- HN Algolia: 10,000 per hour `[V]`. Not a constraint.
- ClearlyDefined: 2,000/min, 250/min for POST `[V]`. Batch definitions, cache aggressively.
- crates.io: 1/s `[V]`; use the daily dump instead.
- Stack Exchange: 10,000/day `[V]`. Small.
- Reddit: 100 queries/min per client `[V]`, approval required `[V]`. This is the scarcest
  quota and must be spent on a small list of watched topics.

## 4. Architecture of the collector

```mermaid
flowchart LR
    SCH["Scheduler<br/>per-source budget"] --> AD["Adapters<br/>one per source"]
    AD --> RL["Rate limiter<br/>token bucket"]
    RL --> CA["Cache<br/>ETag + TTL"]
    CA --> NORM["Normaliser<br/>common record"]
    NORM --> DED["Deduplicator<br/>canonical URL + hash"]
    DED --> DB["Local store<br/>SQLite"]
    DB --> GR["Discovery graph"]
    DB --> AN["Analysis queue<br/>local models"]
    AN --> REV["Human review"]
```

Design points:

- One adapter per source, each declaring its budget, auth, and cache policy `[R-029]`.
- A token bucket per source, persisted, so a restart does not reset the budget.
- Conditional requests (ETag, If-Modified-Since) to avoid re-downloading unchanged data.
- Raw responses stored with a hash and a fetch timestamp, so a finding can be reproduced.
- Failure of one source never blocks another.

## 5. Normalised record

```
res_id, source, source_native_id, canonical_url, title, summary, kind
(repo|package|model|paper|skill|post|advisory), licences[], versions[],
metrics{stars, downloads}, timestamps{published, updated, fetched},
raw_hash, provenance_url, trust_tier, stale_after
```

`[R-030]` Every record keeps its source URL and fetch date. A record without provenance is
discarded, not repaired.

## 6. Legal and ethical controls

| Control | Implementation |
|---|---|
| Terms check | Each adapter stores a `terms_url` and `terms_checked` date |
| robots | Honoured for any HTML fetch; API use follows terms |
| Rate | Token bucket, no parallel burst above the published limit |
| Attribution | Source name and URL stored with every record |
| Retention | Reddit content refreshed and old copies deleted per its terms `[V]` |
| Personal data | No user profiles stored beyond a post author handle where needed |
| Content upload | **Never**: no DYNAMISM document leaves the machine |

## 7. What automation may and may not do

| Action | Allowed | Note |
|---|---|---|
| Fetch metadata | yes | Within quota |
| Fetch a public README | yes | Cache, attribute |
| Run a candidate's code | **no** | Requires quarantine and human approval |
| Install a package | **no** | Same |
| Download model weights | **no** | Explicit, separate, approved action |
| Send a document to a cloud model | **no** | Forbidden by product rules |
| Rank candidates with a local model | yes | With the scorecard, human decides |

## 8. Failure modes

| Failure | Detection | Response |
|---|---|---|
| Quota exhausted | 403 or 429 | Back off, resume at reset, record the gap |
| Schema change at a source | Parse error rate | Disable adapter, alert |
| Source removed (404) | HTTP 404 | Mark record stale, keep history |
| Duplicate explosion | Dedup rate | Inspect canonicalisation rules |
| Silent data staleness | `stale_after` exceeded | Mark stale in the dashboard |

## 9. Effort estimate

`[A]` A minimal collector for GitHub, arXiv and HN, with local storage and a review list,
is a few weeks of work. Adding Reddit, ClearlyDefined and ecosyste.ms roughly doubles it.
The analysis layer with local models is the larger effort and should follow, not precede,
a working collector.

## 10. Open questions

| ID | Question |
|---|---|
| Q-113 | Is a GitHub token available for the research machine, and whose account? |
| Q-114 | Do we need Reddit at all, given the approval burden? |
| Q-115 | What is the maximum acceptable nightly network use? |
