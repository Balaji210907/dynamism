# DYNAMISM — Phase 12 Output Quality Report

| Field | Value |
|---|---|
| Date | 2026-12-16 |
| Runner | `benchmarks/run_evaluation.py` |
| Result files | `benchmarks/results/phase12-evaluation-20261216T124423Z.json`, `phase12-evaluation-latest.md` |
| Functional result | **25/25 scenarios PASS; 4/4 dataset checks PASS** |
| Evaluation method | Deterministic checks on real generated content; no AI model as judge |

---

## 1. Functional evaluation summary

The full 25-scenario result is recorded in `benchmarks/results/phase12-evaluation-latest.md`.
Every scenario passed after the fixes below:

| Area | Scenarios | Result | Key evidence |
|---|---|---|---|
| Input and generation | 1–5 | PASS | Upload, loopback URL, manual text, two-source ingestion, 4 deliverables / 5 formats |
| Evidence and claims | 6–8 | PASS | Evidence link resolves; unsupported claim detected; 120/130 contradiction preserved and marked `CONTRADICTED` |
| Privacy and security | 9–10 | PASS | Confidential/PUBLIC blocks; EXECUTIVES on clean INTERNAL escalates; injected email gives gate FAIL and approval HTTP 409; raw sensitive values absent |
| Agents and orchestration | 11–12 | PASS | Sequential and parallel succeed; missing model gives `MODEL_UNAVAILABLE` and dependent `DEPENDENCY_FAILED` |
| Recovery and reliability | 13–16 | PASS | Lease recovery, interrupt requeue, cancellation, retry with 2 executions |
| Review, approval, export | 17–24 | PASS | Version 2 with parent v1, hash-bound approval, rejection, unapproved export 409, approved export 3/3 hash-verified, source/policy drift 409 then revalidate 201 |
| Chatbot permissions | 25 | PASS | Mock reply stored, 9 assistant paths, approve route absent (HTTP 404) |

### Defects found and fixed during evaluation

1. **Verification crash with CES links.** `services/security/verification.py` failed with
   `AttributeError` when a task had `ClaimEvidence` rows. Fixed by unpacking the
   `(ClaimEvidence, Claim)` row tuple. Regression test added in
   `tests/integration/test_phase12_reliability.py`.
2. **Evaluation fixture citation choice.** The first evidence item from a parsed DOCX
   was a heading without the revenue number, so number validation correctly failed.
   The evaluator now cites an evidence row that contains the reference number; this was
   a test-fixture correction, not a product bypass.
3. **Revalidation assertion.** The review revalidate API returns a list of artefact gate
   results, not a boolean. The evaluation now checks the list length and subsequent
   export HTTP 201.
4. **Confidential classification expectation.** The scan API returns extended protection
   class `CREDENTIALS_SECRETS` (base `RESTRICTED`). The check now requires a protected
   base class plus at least three detected sensitive categories.

## 2. Output-quality measurements (deterministic)

Reference output: `writ.executive_brief`, audience `EXECUTIVES`, tone `FORMAL`, detail
`STANDARD`, language `en`, formats md/pdf/docx, generated via the labelled stub router.

| Quality dimension | Measured result |
|---|---|
| Structural correctness | `structure_valid = true`; 4/4 required sections present |
| Factual blocks | 4 factual blocks; 4 with resolving evidence |
| Evidence traceability | `evidence_coverage = 1.0` (4/4) |
| Unsupported claim rate | `0.0` in reference output; scenario 7 confirms injected unsupported claim is marked `UNSUPPORTED` (1 unsupported, 3 supported) |
| Verification status | `VERIFIED` (counts: 4 supported in reference output) |
| Numerical accuracy | 4/4 numbers supported by cited evidence (`numerical_accuracy = 1.0`) |
| Contradiction preservation | Scenario 8: 1 contradiction retained with both values 120 and 130; `verify_content` status `CONTRADICTED`; `contradiction_preserved = true` |
| Privacy compliance | Controlled canary/injected email: 0 leaks in output (`privacy_violation_rate = 0.0`); gate FAIL, approval 409, raw values in findings 0 |
| Workspace canary absence | `workspace_contains_canary = false` |
| Metadata tone/audience | `tone_metadata_audience = EXECUTIVES`; content metadata matches requested audience |
| Completeness/readability proxy | 32 words; every section non-empty prose; no subjective score |
| Format compliance | Export md/pdf/docx succeeded; 3/3 files hash-verified; ZIP manifest hashes `true` |
| Human correction effort | 0 edits for deterministic fixture (automated limitation) |

## 3. Interpretation by quality requirement

| Requirement | Finding |
|---|---|
| Factual consistency with sources | Reference content numbers all appear in cited evidence; unsupported injected sentence was detected |
| Evidence traceability | All factual blocks cite permitted, resolving evidence ids; workspace showed cited=1 for the single-evidence case |
| Unsupported claim detection | Works; verification returns `UNSUPPORTED` when a claim is not supported by cited evidence |
| Contradiction preservation | Works: both source values retained and verification flags contradiction; no silent resolution |
| Numerical accuracy | Works for tested values (120, 130); number validator fails closed when a number is absent |
| Completeness and structure | Required sections and block schema checked; fixture produced all 4 sections |
| Audience suitability and tone | Deterministic audience metadata check passes; subjective tone quality was not judged by humans or a model |
| Format compliance | Markdown, PDF and DOCX render/export paths valid; hashes verified |
| Privacy compliance | Controlled tests pass with no confirmed leak; no absolute privacy claim |

## 4. Controlled test material and privacy

All documents used for quality checks are synthetic files generated by
`benchmarks/create_workloads.py`. Sensitive values are fake canaries
(`alice@example.com`, fake card/API-key patterns). No real personal or confidential data
was used. A passing controlled test proves only those controlled cases; it does not prove
zero leakage for arbitrary inputs.

## 5. Limitations and gaps

- Real model output quality is not scored here. Generation uses the labelled
  deterministic router so the results test product logic; real local model latency is
  measured separately in `PHASE_12_BENCHMARK_RESULTS.md`.
- Subjective readability, tone suitability and human editing effort were not evaluated
  by a human panel. The report records deterministic proxies and says so explicitly.
- The reference output has 4 factual blocks and 32 words; it is a structural fixture, not
  a long-form quality sample.
- Prompt-injection checking verifies that input is marked as untrusted data and not
  executed as an instruction; it does not claim to detect every possible injection text.
- Contradiction testing covers value conflicts (120 vs 130); other semantic conflicts
  remain covered only by the existing CES tests.

## 6. Commands and evidence

```bash
cd dynamism
PYTHONPATH=apps/api .venv/Scripts/python.exe benchmarks/run_evaluation.py
```

Exit code 0 on the final run; output saved to timestamped JSON and
`phase12-evaluation-latest.md`. Final run: 25/25 scenarios PASS, 4/4 dataset checks PASS.
