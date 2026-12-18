# DYNAMISM — Performance Benchmarking Methodology

| Field | Value |
|---|---|
| Document | PERFORMANCE_BENCHMARKING_METHODOLOGY.md |
| Version | 1.0.0 (Phase 01) |
| Status | Specified — no benchmark has been run |
| Owner | Performance |

---

## 1. Purpose

A benchmark exists to answer one question: **on this machine, for this workload, what
does DYNAMISM cost, and is it better or worse than last time?**

A benchmark is not marketing. It must be repeatable, honest about hardware, and willing to
report losses.

---

## 2. Workload classes

Ten standard workloads. Each has a fixed, versioned input set stored in
`benchmarks/workloads/`.

| ID | Workload | Input | Required outputs | Primary metric |
|---|---|---|---|---|
| W01 | Short text to structured report | 800-word text, one instruction | 1 report, 3 sections | Total time, quality |
| W02 | Long PDF to executive summary | 60-page text PDF | 1 brief, 1 page | Total time, evidence coverage |
| W03 | Multiple PDFs to research report | 5 PDFs, 80–200 pages total | 1 report, 8 sections | Total, per-source extract time |
| W04 | Multiple URLs to comparison report | 6 static URLs, mirrored locally | 1 comparison table plus report | Total, fetch time |
| W05 | Research document to presentation | 40-page report | 12-slide deck | Total, time to editable PPTX |
| W06 | Spreadsheet to analytical report | 5,000-row XLSX | 1 report with 3 charts | Total, chart render time |
| W07 | Source set to multiple deliverables | 3 sources | Brief, deck, one-pager | Total, parallel efficiency |
| W08 | Large multilingual transformation | 120-page bilingual PDF | 1 report, 2 languages | Total, quality per language |
| W09 | Complex document with tables and images | 30-page PDF, 14 tables, 10 figures | 1 report with intact tables | Table fidelity, extract time |
| W10 | Multi-agent task with verification | 4 sources, 3 skills, verification on | 1 report with claim report | Total, verification time |

Rules:

- Inputs are public or synthetic, redistributable, and stored with a hash.
- URL workloads use a local mirror of the pages, so network variance does not dominate.
  A separate network test records real fetch times for reference only.
- Each workload declares its acceptance quality checks (see §5).

---

## 3. Metrics

### 3.1 Latency and throughput

| Metric | Definition | Unit |
|---|---|---|
| TTFT | Send to first token or first stage card | ms |
| TTFC | Send to first useful content | ms |
| Time to first preview | Start to viewable deliverable | s |
| Total task time | Start to `AWAITING_HUMAN_REVIEW` | s |
| Extraction time | Per document and per page | ms |
| Model load time | Cold start of the model | ms |
| Inference time | Prefill and decode, separately | ms, tok/s |
| Render time | Per format, per file | ms |
| Peak RSS / VRAM | Max over the run | MB |
| CPU and GPU utilisation | Mean and max | % |
| Failure rate | Runs that end `FAILED` | % |
| Retry rate | Steps that needed a retry | % |
| Cancellation latency | Cancel to last worker stopped | ms |

### 3.2 Quality

| Metric | Method |
|---|---|
| Factual accuracy | Claim verdicts against a human-labelled answer key |
| Evidence coverage | Fraction of claims with a resolving citation |
| Citation correctness | Fraction of citations pointing at a passage that supports the claim |
| Completeness | Rubric per workload, two raters |
| Instruction adherence | Checklist of explicit constraints |
| Formatting validity | File opens, structure matches the definition |
| Hallucination rate | Claims with no support, per 1,000 words |
| Policy compliance | Zero restricted strings in a public output, by test |

Rule: a speed result is published only next to its quality result. A fast wrong output is
recorded as a failure.

---

## 4. Fairness rules

| Rule | Detail |
|---|---|
| Same inputs | Byte-identical files and instruction text |
| Same outputs requested | Same deliverable definition and constraints |
| Same quality bar | Quality is measured identically for every system |
| Hardware stated | CPU, GPU, VRAM, RAM, disk, OS, build |
| Model stated | Family, size, quantisation, context, runtime version |
| No silent substitution | A different model is a different result |
| Cold and warm both | Reported separately, never averaged together |
| Repetitions | At least 5 runs per workload; report median and p95 |
| Outliers | Reported, not deleted; a reason is given |
| Concurrency stated | Single task versus N concurrent, labelled |
| Date | Every result carries the date |

### 4.1 Cloud versus local

| Rule | Detail |
|---|---|
| Never call cloud hardware "equivalent" | Record the platform, plan, region and date |
| Network is part of the cloud result | Record latency and bandwidth conditions |
| Local runs are offline | State that extraction and inference were local |
| Pricing is not speed | Cost per deliverable is a separate column |

### 4.2 Traps that invalidate a run

| Trap | Effect | Control |
|---|---|---|
| Prefix cache reuse on repeated prompts | Inflates throughput by orders of magnitude | Randomise prompt prefixes, or restart the runtime between runs |
| Different quantisation between arms | Invalid comparison | Record and pin quantisation |
| Warm model in one arm, cold in the other | Large false difference | Explicit cold and warm runs |
| Same CPU but different thread counts | Misleading scaling | Pin thread count |
| Disk cache warm only on the second run | Order effect | Alternate arms, report order |
| Best-of-N reported as median | Fabricated performance | Report all trials |
| Ignoring failures | Survivorship bias | Failure rate is a required metric |

---

## 5. Reporting format

Every benchmark report uses this shape:

```text
1. Question being answered
2. Date, commit, product version
3. Hardware fingerprint and OS build
4. Runtime versions, model IDs, quantisation, context size
5. Workload ID and input hashes
6. Method: cold or warm, repetitions, concurrency, measurement points
7. Results table: metric, n, median, p95, min, max
8. Quality table
9. Failures and retries
10. Comparison with the previous run, stated as a percentage change
11. Interpretation, including what the numbers do not prove
12. Raw data location
```

A report without section 11 is incomplete.

---

## 6. Regression rules

| Change type | Required benchmark | Gate |
|---|---|---|
| Router, prompt layout, context policy | W01, W02, W05 | > 10 % regression on total time blocks |
| Extraction or OCR options | W03, W09 | Regress time or table fidelity: finding |
| Renderer change | W05, W06 | > 15 % regression or any fidelity loss blocks |
| Frontend rendering | Chat transcript and review open | Missed frame budget: finding |
| Any dependency upgrade | Full suite | Any blocking metric regression: blocks |

Noise floor: a change below 5 % on a laptop is not a result. Repeat before you act.

---

## 7. What this methodology cannot do

1. It cannot produce a universal "DYNAMISM is faster than X" claim, because X runs on
   different hardware with a different model.
2. It cannot compare quality between systems with the same confidence as speed, because
   quality needs human raters.
3. It cannot predict a user's machine. It reports a profile, not a promise.
4. It cannot be run in Phase 01. No model is installed and no code exists.

---

## 8. Readiness for competitor comparison

A comparison is allowed only when all of these are true:

1. The competitor is a real, currently shipping product (verify, do not assume).
2. The same or an equivalent workload is possible on both systems.
3. The deployment is stated: cloud plan or local install.
4. The date and version are recorded.
5. Quality is judged by the same rubric.
6. Limitations are written in the same report.

Otherwise the result is an internal baseline, not a comparison.

---

## 9. Open questions

| ID | Question |
|---|---|
| Q-152 | Do we publish benchmark results in the repo by default? |
| Q-153 | How many human raters do we need for a credible quality result? |
| Q-154 | Is a local URL mirror acceptable for W04, or does it hide real network cost? |
| Q-155 | Do we benchmark on one reference machine only, or on three hardware classes? |
