# Research Source Directory

Status: **research**, checked 2026-12-13.
Purpose: every source the research pipeline may use, with its API, auth, limits and
permission status. A source without a permitted collection method is not used.

## 1. Permission rule

[R-028] Prefer an official API or a permitted feed. Never bypass a rate limit. Never scrape
a site whose terms forbid it. Record the terms URL and the date checked. When a site
offers no API and forbids crawling, the source is manual-only.

## 2. Code and package sources

| Source | API | Auth | Documented limit | Collection status |
|---|---|---|---|---|
| GitHub | REST `api.github.com`, GraphQL | optional token | 60 req/h anonymous, 5,000 req/h authenticated `[V]` | permitted via API |
| GitLab | `gitlab.com/api/v4`, GraphQL | optional token | per endpoint, not verified `[U]` | permitted via API |
| Sourcegraph | versioned API, streaming search `/.api/search/stream` | token | not published `[U]` | permitted via API |
| Hugging Face Hub | `huggingface.co/api` | token for gated | tiered by plan `[V]` | permitted via API |
| npm | `registry.npmjs.org` | none for reads | no general numeric limit published `[U]` | permitted for public registry data |
| PyPI | `pypi.org/pypi/<name>/json` | none | no edge limit; policy asks for identifying UA and ETag use `[V]` | permitted |
| crates.io | `crates.io/api/v1` | none | 1 request/second `[V]`; daily database dump `[V]` | permitted |
| Docker Hub | `hub.docker.com` API | bearer token | per-minute API limit unpublished `[V]`; pull limits separate `[V]` | permitted |
| Artifact Hub | `/api/v1` | none | not published `[V]` | permitted; bulk users pointed at dumps |
| Libraries.io | `libraries.io/api` | API key required | 60 req/min `[V]` | permitted via API; terms forbid scraping |
| ecosyste.ms | per-service APIs, e.g. `repos.ecosyste.ms/api/v1` | optional contact email | polite pool; higher limits for commercial use `[V]` | permitted; data CC-BY-SA-4.0 `[V]` |
| OpenHub (Ohloh) | unknown `[U]` | unknown | unknown | **not used** until verified |

## 3. Research sources

| Source | API | Auth | Limit | Status |
|---|---|---|---|---|
| arXiv | `export.arxiv.org/api/query` | none | 1 request per 3 seconds, one connection `[V]` | permitted; respect copyright |
| OpenReview | API v2 `[V]` | none for public | not published `[U]` | permitted; venue rules apply |
| Semantic Scholar | Graph API | key | not verified `[U]` | permitted; verify limits before bulk use |
| Papers with Code successor | not verified `[U]` | – | – | manual only |
| Google Scholar | no API | – | – | **not used** (terms restrict automated access) |

## 4. Community sources

| Source | API | Auth | Limit | Status |
|---|---|---|---|---|
| Hacker News (Algolia) | `hn.algolia.com/api/v1` | none | 10,000 req/h per IP `[V]` | permitted |
| Reddit | OAuth Data API | registered app | 100 queries/min per client `[V]`; access approval required `[V]` | permitted only with approval; retention rules apply |
| Lobsters | `lobste.rs/*.json` | none | undocumented `[C]` | manual or very low rate only |
| DEV / Forem | `dev.to/api`, `Accept: application/vnd.forem.api-v1+json` | key for some endpoints | endpoint-specific `[V]` | permitted |
| Stack Exchange | `api.stackexchange.com/2.3` | app key | 10,000/day default, 30 req/s per IP `[V]` | permitted with attribution |
| GitHub Discussions and Issues | same as GitHub API | token | as above | permitted |
| Discord servers | no public API for reading | – | – | **not collected** |

## 5. Security and metadata sources

| Source | API | Limit | Status |
|---|---|---|---|
| OSV.dev | `api.osv.dev/v1` | no documented rate limit `[V]` | permitted |
| deps.dev | `api.deps.dev/v3` | not published `[U]` | permitted |
| ClearlyDefined | `api.clearlydefined.io` | 2,000/min general, 250/min for POST `/definitions` `[V]` | permitted |
| OpenSSF Scorecard | `api.scorecard.dev/projects/{platform}/{org}/{repo}` | not published | permitted; data CDLA Permissive 2.0 `[V]` |
| CISA KEV | CSV/JSON download | n/a | permitted; public domain |
| CVE / NVD | API | rate limited without key | optional |

## 6. Awesome lists — verified 2026-12-13

Checked through the GitHub API. "Small" means few entries and low activity; none is a
trusted source of truth.

| Repository | Exists | Licence | Archived | Stars | Last push |
|---|---|---|---|---|---|
| Research-Equality/awesome-ai-scientists | yes | MIT | no | 8 | 2026-04-04 |
| 5ak3t/awesome-academic-research | yes | MIT | no | 4 | 2026-02-25 |
| brandonhimpfen/awesome-ai-research-tools | redirects to awelist/awesome-ai-research-tools | none detected | no | 10 | 2026-12-07 |
| vitaliy-hnatyk/awesome-ai-engineering | yes | NOASSERTION | no | 1 | 2026-05-02 |
| edwardtay/awesome-ai | yes | CC0-1.0 | no | 8 | 2026-12-07 |
| glincker/awesome-selfhosted-ai | yes | CC0-1.0 | no | 194 | 2026-12-13 |
| vishwadg/ai-papers-hub | yes | NOASSERTION | no | 1 | 2026-06-04 |

Assessment `[A]`: only `glincker/awesome-selfhosted-ai` has meaningful scale and recent
activity. The rest are personal lists with single-digit stars. They are useful as reading
starting points; they are not maintained catalogues and must not be ingested as
authoritative. Two have no detected licence, which means no reuse rights beyond reading.

## 7. Source quality scoring

Each source gets a trust tier used by the pipeline:

| Tier | Meaning | Examples |
|---|---|---|
| S1 | Primary source of truth | Official docs, licence files, release pages, OSV advisories |
| S2 | Curated metadata with provenance | deps.dev, ecosyste.ms, ClearlyDefined, Scorecard |
| S3 | Community discussion | HN, Reddit, GitHub issues, DEV |
| S4 | Unverified aggregation | Awesome lists, directories, marketplaces |

A finding needs an S1 source to become a fact. S3 can raise a question; it cannot answer one.

## 8. Sources deliberately excluded

- Google Scholar automated access.
- Any site whose robots or terms forbid crawling.
- Private Discord and Slack communities.
- Paywalled papers without open access.
- Marketplaces that require an account and prohibit automated access.

## 9. Open questions

| ID | Question |
|---|---|
| Q-110 | Do we register a Reddit app, given the approval and retention rules? |
| Q-111 | Is Semantic Scholar worth a key, or is arXiv plus OpenReview enough? |
| Q-112 | Do we mirror OSV and KEV locally for offline runs? |
