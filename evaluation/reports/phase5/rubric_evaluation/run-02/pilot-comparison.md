# Phase 5B.2 live rubric pilot

**Decision: hold the full development evaluation.** All three question rubrics validated on the first request and were frozen before the runner loaded the development answers or provisional scores. They covered all six cases. Five cases received genuine rubric scores, and the sixth remained unscored after its allowed retry. The pilot therefore missed the six-of-six answer acceptance condition. There were zero original-scorer fallbacks, zero API errors, and no HTTP 429.

## Comparison

| Metric | Phase 5A original | Rubric run-01 | Rubric run-02 |
| --- | ---: | ---: | ---: |
| Valid frozen question rubrics | Not applicable | 0/3 | 3/3 |
| First-attempt rubric validity | Not applicable | 0/3 | 3/3 |
| Genuine rubric scores | Not applicable | 0/6 | 5/6 |
| Final answer scores | 6/6 | 0/6 | 5/6 |
| First-attempt answer validity | 6/6 | No requests | 4/6 |
| Extra rubric / answer attempts | — / 0 | 3 / — | 0 / 2 |
| Original-scorer fallbacks | Not applicable | 0/6 | 0/6 |
| Rejected answer payloads | 0/6 | No requests | 3/8 |
| Rejected for quote mismatch | Not instrumented | No requests | 0 observed |
| Unscored | 0/6 | 6/6 | 1/6 |
| MAE / RMSE against provisional scores | 1.167 / 1.683 | Unavailable | 1.400 / 1.612 |
| Quadratic-weighted Cohen’s κ | 0.788 | Unavailable | 0.866 |
| Exact / within one point | 3/6 / 3/6 | Unavailable | 0/5 / 4/5 |
| Signed scoring error | −1.167 | Unavailable | −1.400 |
| Under / over reference | 3/6 / 0/6 | Unavailable | 5/5 / 0/5 |
| Mean absolute paraphrase difference | 1.00 across 3 pairs | Unavailable | 1.00 across 2 complete pairs |
| Provider errors | 0/6 | 0/6 | 0/11 |
| Reported tokens | 5,509 | 9,943 | 14,747 |

Run-02 agreement uses the five valid first-run scores. On the **same five** cases, the original scorer had MAE 1.400, RMSE 1.844, and κ 0.790. Its exact/within-one agreement was 2/5 and 2/5. A small matched comparison with one missing result cannot establish a reliable improvement. The scoring scale remains provisional. Repeated answer evaluations were not scheduled for run-02.

| Fixture | Provisional | Original | Run-01 | Run-02 | Run-02 minus reference |
| --- | ---: | ---: | --- | ---: | ---: |
| python-1-1 | 9 | 6 | Unscored | 6 | −3 |
| python-1-2 | 9 | 7 | Unscored | 8 | −1 |
| ml-6-1 | 5 | 5 | Unscored | Unscored | — |
| ml-6-2 | 5 | 3 | Unscored | 4 | −1 |
| se-5-1 | 2 | 2 | Unscored | 1 | −1 |
| se-5-2 | 2 | 2 | Unscored | 1 | −1 |

## Latency and quota

| Timing | Phase 5A original | Rubric run-01 | Rubric run-02 |
| --- | ---: | ---: | ---: |
| Rubric provider latency P50 / P95 per request | — | 1.70 / 2.44 s | 1.05 / 1.14 s |
| Answer provider latency P50 / P95 per request | Not separately recorded | No requests | 1.33 / 1.63 s |
| Case elapsed P50 / P95 including pacing | 2.97 / 36.97 s | 2.31 / 44.31 s | 29.53 / 62.85 s |
| Intentional pacing, total | Not separately recorded | 56.32 s | 178.25 s |

Run-02 case elapsed times start after the separate rubric stage. Across both stages, provider calls took 14.02 seconds and pacing took 178.25 seconds, for approximately 192.27 seconds of tracked call and wait time. There were three rubric requests totaling 2,674 tokens and eight answer requests totaling 12,073 tokens. All 11 requests reported usage, with 6,428 input and 8,319 completion tokens combined. The run used 11 of 18 allowed requests and consumed 1,053 fewer tokens than the 15,800-token estimate. Groq reported 965 daily requests remaining and 6,386 tokens remaining in the current rate window on the last response. The organization’s daily token balance is unavailable from those headers.

## Output audit

- **Frozen scope passed inspection.** Concept drift, walk-forward validation, and seasonality stayed optional for the forecasting question. The timeout rubric kept idempotent retries, transaction isolation, and outcome investigation optional. All rubric seniority fields were unspecified. Accepted feedback focused on the scored concepts and did not introduce seniority, concurrency, or concept-drift requirements.
- **Answer validation remains the blocker.** The first Python attempt marked a criterion absent without supplying its missing-concept list. The first `ml-6-1` attempt paired `met` with a score of 1, which requires a score of 4. The retry changed it to `partial` and again omitted the required missing-concept entry. Three responses failed assessment validation. None was accepted.
- **Provenance passed, semantics did not always follow.** All eight evidence quotes in the five accepted results were exact substrings of their current answer. In `python-1-1`, the accepted retry cited “Use None and allocate inside.” as evidence for an **incorrect** verdict on mutation persistence. The evidence is real, but the mitigation does not contradict that criterion. If the rationale is missing, the status should be absent. Unlike the original pilot’s false omission claim, this run recognized the mitigation and still misclassified its relevance.
- **Equivalent wording remains a problem.** The Python answers scored 6 and 8. The two forecasting answers both conveyed ordering, but only one produced a score. The timeout pair scored 1 and 1 and consistently identified the same central misconception. There are no independently reviewed labels or annotations to support an overall hallucination or fairness rate.

## Recommendation and updated budget

Fix the answer-assessment contract and replay the three rejected payloads offline. Constrain the response shape and state the status/score and missing-concept rules on the retry. Add a regression for a real quote that is irrelevant to the assigned verdict, and review the Python pair’s partial-credit anchors. Obtain approval for a follow-up pilot and require all six valid assessments before expanding.

If the gate is later met, the remaining run would require **15 new rubrics and 36 answer assessments**, or **51 requests without retries and at most 102**. At the observed averages of 891 tokens per rubric request and 1,509 per answer request, budget **about 67,700 tokens** without retries. Carrying forward the observed two answer retries per six cases gives **about 63 requests and 85,800 tokens**. The 102-request ceiling at those same averages is approximately **135,400 tokens**. These are estimates, not verified remaining daily quota. The other 15 question scopes also need to be defined and reviewed before a full run.

The held-out split was not used, production scoring was unchanged during the experiment, and no full development run was started.

[Live JSON](pilot/results.json) · [Live CSV](pilot/results.csv) · [Live Markdown](pilot/results.md) · [Run-01 comparison](../run-01/pilot-comparison.md)
