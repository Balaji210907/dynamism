# Research Methodology

Status: **specified** (Phase 01 research workstream). No pipeline is built.
Owner: Research lead. Applies to every document in the `RESEARCH_*`, `*_COMPARISON`
and `*_RESEARCH` family.

## 1. Why this document exists

The Phase 01 research workstream produced 24 research documents. Without a written
method, those documents become a pile of opinions. This method makes each finding
reproducible and each recommendation auditable.

[R-016] Every candidate technology in a research document must carry a research
record that follows the template in §5.

## 2. Scope statement (read this before trusting anything)

[R-017] This research is a **targeted sample, not a census**. It does not cover all
of GitHub, all of Reddit or the whole internet. The actual scope is:

| Dimension | What was actually covered |
|---|---|
| Repositories | ~60 named projects, checked by primary repository page or official documentation |
| Registries | npm, PyPI, crates.io, Docker Hub, Hugging Face Hub, Artifact Hub (metadata only) |
| Papers | ~20 papers and benchmarks, mostly 2024–2026 |
| Communities | Public threads on Reddit, Hacker News, GitHub Issues and Discussions |
| Non-English sources | **Not covered** (gap G-01) |
| Private or paywalled sources | **Not covered** (gap G-02) |
| Sourcegraph, Codeberg, GitLab code search | **Not searched** (gap G-03) |

Each document states its own coverage limits. A document may not claim "no alternative
exists" — only "no alternative was found in this sample".

## 3. Evidence classes

[R-018] Every factual statement in a research document must be tagged with one class.
Untagged statements are treated as class `A` (our analysis) and must not be read as fact.

| Tag | Meaning | Test for use |
|---|---|---|
| `[V]` Verified | Read on the primary source: repository `LICENSE`, release page, official docs, API reference | URL + date recorded |
| `[M]` Maintainer claim | The project says it about itself | URL recorded, never presented as independent |
| `[C]` Community report | A user, issue or thread reports it | URL recorded, at least one corroboration where it drives a decision |
| `[R]` Research finding | A paper's reported result | Paper, venue, date and setup recorded |
| `[A]` Our analysis | Inference from the above | Reasoning stated in one sentence |
| `[U]` Unknown | Could not be confirmed | Written as "unknown", never guessed |

Example of correct use:

> Docling is MIT licensed `[V]` ([repo](https://github.com/docling-project/docling),
> checked 2026-12-13). It claims broad format coverage `[M]`. We infer it is the
> strongest fit for structure-preserving extraction `[A]`, but we have not measured
> accuracy on our own documents `[U]`.

## 4. Research procedure

Each candidate goes through seven steps. Steps 1–3 are cheap and reject most candidates.

1. **Locate the primary source.** Repository, official site, package registry entry.
   Record the canonical URL. A blog post or an aggregator page is never the primary source.
2. **Confirm the artefact exists now.** Open the repository and the latest release.
   Record the date checked. Mark archived, renamed or 404 repositories explicitly.
3. **Read the licence file, not the README badge.** Record the SPDX identifier and the
   version. Check for a separate weight or model licence.
4. **Map to a DYNAMISM requirement.** State the requirement ID the candidate could serve.
   A candidate with no requirement mapping is closed, not scored.
5. **Check the security and supply-chain picture.** Open issues, advisories, dependency
   count, install-time scripts, network behaviour at start-up.
6. **Score it** using [TECHNOLOGY_EVALUATION_SCORECARD.md](TECHNOLOGY_EVALUATION_SCORECARD.md),
   with weights fixed before seeing the results.
7. **Decide** using one of the five decision classes, and write the reason in
   [RESEARCH_DECISION_REGISTER.md](RESEARCH_DECISION_REGISTER.md).

## 5. Candidate research record template

```
ID:            CAND-###
Name:
Category:      Runtime | Agent framework | Ingestion | Retrieval | Security |
               Rendering | Skill ecosystem | Evaluation | Research source
Website:       <url>                    checked: YYYY-MM-DD
Repository:    <url>                    checked: YYYY-MM-DD
Docs:          <url>                    checked: YYYY-MM-DD
Licence:       <SPDX id, version>       [V]/[M]/[U]
Weights/      <licence, if separate>    [V]/[M]/[U]
  model licence:
Latest release:<version, date>          [V]/[U]
Last meaningful commit: <date>          [V]/[U]
Maintenance:   active | slowing | archived | unknown
Open issues:   <count and notable blockers>   [V]/[C]
Security:      advisories, install scripts, network calls   [V]/[C]/[U]
Dependencies:  direct count, notable risk   [V]/[U]
Local only:    yes | with config | no | unknown
Windows 11:    yes | no | untested
Hardware:      CPU-only? RAM/VRAM notes
Integration:   effort and shape (library, service, CLI)
Rights:        commercial use, redistribution, attribution duties
Privacy:       what leaves the machine, if anything
DYNAMISM use:  requirement IDs served
Advantages:
Disadvantages:
Alternatives:
Score:         <see scorecard>
Decision:      ADOPT | ADAPT | LEARN FROM | EXPERIMENT | REJECT
Confidence:    high | medium | low, and why
Research date: YYYY-MM-DD
```

## 6. Rules that prevent self-deception

[R-019] The following rules are binding on this workstream.

1. Popularity is not evidence. Stars and download counts are recorded, never scored.
2. A vendor benchmark is a `[M]`, not a `[R]`. It is never compared directly with an
   independent benchmark on a different dataset.
3. Open weights are not automatically commercially usable. The weight licence is read
   separately from the code licence.
4. A public repository is not safe to run. No external code was executed during
   Phase 01 (`[V]`: this workstream ran no third-party code; it only read pages and
   metadata).
5. Licences are read at a stated version. A licence can change; the version is recorded.
6. When two sources disagree, both are recorded, and the conflict is logged in
   [RESEARCH_DECISION_REGISTER.md](RESEARCH_DECISION_REGISTER.md) §6.
7. No number is invented. A missing number is written as "unknown".
8. No confidential DYNAMISM project material was uploaded to any external research
   service (`[V]`: research used public pages and public APIs only).
9. Every query to an external service respects its published rate limit and terms; see
   [RESEARCH_AUTOMATION_AND_API_FEASIBILITY.md](RESEARCH_AUTOMATION_AND_API_FEASIBILITY.md).
10. The research date is part of the finding. A 2026 snapshot may be wrong in 2027.

## 7. Confidence levels

| Level | When to use |
|---|---|
| High | Primary source read, current release, licence confirmed, behaviour matches docs |
| Medium | Primary source read but behaviour untested, or a secondary source is the only evidence |
| Low | Only a community report, an unmaintained repository, or a version mismatch |

[R-020] A decision of ADOPT requires high confidence. A decision of ADAPT or EXPERIMENT
requires medium or high. Low confidence caps a decision at EXPERIMENT.

## 8. What this method cannot do

- It cannot prove a tool will work on our documents. Only the experiments in
  [PROOF_OF_CONCEPT_BACKLOG.md](PROOF_OF_CONCEPT_BACKLOG.md) can.
- It cannot prove absence of a security problem. A clean scan is not a proof.
- It cannot stay current. Findings decay; §9 defines the refresh rule.

## 9. Refresh rule

[R-021] A research record older than 180 days, or one whose project published a major
release, is marked `stale` and re-checked before it supports an implementation decision.
The continuous system that automates this is specified in
[CONTINUOUS_RESEARCH_SYSTEM_SPECIFICATION.md](CONTINUOUS_RESEARCH_SYSTEM_SPECIFICATION.md).

## 10. Open questions

| ID | Question | Blocks |
|---|---|---|
| Q-062 | Who owns research decisions after Phase 01: one named engineer or a review group? | Decision register workflow |
| Q-063 | Is a legal review of licences available, or do we rely on engineering judgement? | ADOPT decisions with copyleft |
| Q-064 | How much external network use is acceptable for metadata collection on the target machine? | Research pipeline design |
