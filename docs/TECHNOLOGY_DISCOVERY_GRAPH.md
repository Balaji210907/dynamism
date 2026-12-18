# Technology Discovery Graph

Status: **specified**. A future data model; nothing is built.
Related: [CONTINUOUS_RESEARCH_SYSTEM_SPECIFICATION.md](CONTINUOUS_RESEARCH_SYSTEM_SPECIFICATION.md),
[EVIDENCE_AND_DATA_MODEL.md](EVIDENCE_AND_DATA_MODEL.md).

## 1. Purpose

`[A]` A list of tools answers "what exists". A graph answers "what depends on what, who
maintains it, what it is licensed under, and what would break if it disappeared". That is
the question an engineering team actually asks before adopting a dependency.

## 2. Node types

| Node | ID prefix | Key fields |
|---|---|---|
| Project | `tch_` | name, homepage, category, status |
| Repository | `rep_` | host, owner, name, archived, last push, stars |
| Package | `pkg_` | registry, name, latest version, licence |
| Model | `mdl_` | checkpoint, params, context, weight licence |
| Paper | `pap_` | title, authors, venue, date, DOI or arXiv ID |
| Skill | `skl_` | skill ID, version, permissions, approval |
| Framework | `frm_` | name, licence, version |
| Licence | `lic_` | SPDX id, obligations |
| Vulnerability | `vul_` | OSV ID, severity, affected ranges |
| Release | `rel_` | version, date, breaking changes |
| Benchmark | `ben_` | dataset, metric, reported value, source |
| DYNAMISM component | `cmp_` | existing architecture component |
| Decision | `dec_` | ADOPT/ADAPT/LEARN FROM/EXPERIMENT/REJECT |
| Finding | `fnd_` | our assessment with confidence |

## 3. Edge types

| Edge | From → To | Meaning |
|---|---|---|
| `implements` | repo → paper | Code for a technique |
| `published_as` | paper → package | Reference implementation |
| `depends_on` | package → package | Transitive dependency |
| `ships_in` | package → repo | Repository publishes the package |
| `licensed_under` | any → licence | Legal basis |
| `has_version` | any → release | Version history |
| `affects` | vulnerability → package | Advisory scope |
| `evaluated_in` | benchmark → project | Measurement |
| `could_serve` | project → component | Requirement mapping |
| `decided` | decision → project | Outcome |
| `supports` | finding → decision | Evidence |
| `alternative_to` | project → project | Substitution |
| `derived_from` | project → project | Fork or wrapper (e.g. Ollama wraps llama.cpp) |
| `contradicts` | finding → finding | Conflicting evidence |

## 4. Example subgraph

```mermaid
graph LR
    PAP["Paper: GraphRAG<br/>arXiv 2404.16130"] -->|implements| REP["microsoft/graphrag"]
    REP -->|licensed_under| LIC["MIT"]
    REP -->|ships_in| PKG["pypi: graphrag"]
    PKG -->|depends_on| DEP["pypi: pandas"]
    DEP -->|affects| VUL["OSV-XXXX (example)"]
    REP -->|evaluated_in| BEN["Benchmark: our PoC-09"]
    REP -->|could_serve| CMP["cmp: retrieval"]
    DEC["Decision: EXPERIMENT"] -->|decided| REP
    FND["Finding: high JSON cost"] -->|supports| DEC
    ALT["HKUDS/LightRAG"] -->|alternative_to| REP
```

The example is illustrative; `OSV-XXXX` is a placeholder, not a real advisory.

## 5. Storage

`[A]` Use the same SQLite file as the product, in a separate schema, with two tables for
nodes and edges plus typed views. Reasons: one backup, one transaction boundary, no graph
database to operate, and recursive CTEs are enough for the queries we need.

| Query | Method |
|---|---|
| All paths from a paper to a component | recursive CTE, depth limit 6 |
| Dependencies of a candidate, 2 levels | recursive CTE |
| Projects with a licence incompatible with ours | join on `licensed_under` |
| Components with no maintained alternative | left join `alternative_to` |
| Stale findings | filter on `stale_after` |

If the graph exceeds roughly 10⁵ edges, a dedicated store becomes worth considering; that
is not a Phase 01–12 concern.

## 6. Provenance on every edge

`[R-031]` Every edge stores `source_url`, `fetched_at`, `evidence_class` (`V`, `M`, `C`,
`R`, `A`, `U`) and `confidence`. An edge without provenance is invalid.

This is the same rule as the Canonical Evidence State, applied to research: a claim about
a dependency must be traceable to a source.

## 7. Integrity rules

1. A node has exactly one canonical URL.
2. Duplicate nodes are merged by canonical URL, with aliases retained.
3. Deleting a node is forbidden; mark it `removed` and keep the history.
4. A decision node cannot exist without at least one supporting finding.
5. A finding cannot cite a source that is not stored.
6. Conflicting findings are kept side by side, with `contradicts` edges.

## 8. Queries that justify the model

| Question | Value to the team |
|---|---|
| "If we drop Docling, what else serves component C05?" | Replacement planning |
| "Which of our dependencies had a licence change?" | Legal risk |
| "Which papers are implemented by maintained repositories?" | Avoid reimplementation |
| "Which approved skills depend on a model we no longer ship?" | Breakage detection |
| "Which findings are older than 180 days?" | Staleness |

## 9. Visualisation (future)

A read-only graph view in the research dashboard: filter by component, licence and
decision; colour by trust tier; click a node to see its evidence. No editing in the graph.

## 10. Open questions

| ID | Question |
|---|---|
| Q-116 | Do we import package dependency graphs from deps.dev or compute them locally? |
| Q-117 | How deep do we traverse transitive dependencies before stopping? |
