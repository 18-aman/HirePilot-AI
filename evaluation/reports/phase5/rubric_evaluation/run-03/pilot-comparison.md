# Run-03 live rubric pilot comparison

**Functional gate passed.** Three unique rubrics validated before the benchmark answers and references were loaded. All six answers received rubric scores. No fallback was used. Each accepted criterion had a nonempty explanation, and all seven accepted quotes matched the current synthetic answer verbatim. Python derived the score and status from a single anchor. No HTTP 429 occurred. The run stayed within 18 requests and the manually confirmed Free tier, although reported tokens exceeded the planning estimate.

## Reliability and usage

| Measure | Phase 5A original | Run-01 | Run-02 | Run-03 |
| --- | ---: | ---: | ---: | ---: |
| Unique rubrics validated | — | 0/3 | 3/3 | 3/3 |
| First-attempt rubric validity | — | 0/3 | 3/3 | 3/3 |
| Valid first answer requests | 6/6 | No answer requests | 4/6 | 2/6 |
| Final scored cases | 6/6 | 0/6 | 5/6 | 6/6 |
| Unscored cases | 0/6 | 6/6 | 1/6 | 0/6 |
| Rubric retries | — | 3/3 | 0/3 | 0/3 |
| Cases with answer retries | 0/6 | — | 2/6 | 4/6 |
| Fallback cases | — | 0/6 | 0/6 | 0/6 |
| Quote-mismatch rejections | Unavailable | No answer requests | 0 observed | 1 |
| Provider errors / requests | 0/6 | 0/6 | 0/11 | 2/13 |
| Reported tokens | 5,509 | 9,943 | 14,747 | 18,781 |

Run-03 made three rubric requests and ten assessment requests. Two assessment HTTP 400 responses had no usage data or retained error body, so their cause and consumption are unknown. Of eight returned assessments, seven passed schema validation, and six passed all local checks. The other two returned responses failed locally: one marked a criterion absent while supplying a quote, and one changed the capitalization of a quoted span, which made it non-verbatim. Each of these four failures recovered on the allowed retry. No invalid quote or inconsistent decision was accepted.

Reported usage was 8,758 input and 10,023 completion tokens across 11 responses. Rubric generation used 2,348 reported tokens and answer assessment used 16,433. The reported total alone exceeded the upper 16,000-token estimate by 2,781. The last provider response reported 959 daily requests remaining and 5,311 tokens remaining in the current rate window. This response did not report remaining daily tokens.

## Identical-subset scoring comparison

References are provisional synthetic labels. No independently reviewed scores were used. Negative signed error means the model scored below the provisional reference. Run-01 has no comparable scored subset.

| Subset and evaluator | N | MAE | RMSE | Quadratic κ | Exact | Within one | Mean signed error |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All six — original | 6 | 1.167 | 1.683 | 0.788 | 3/6 | 3/6 | −1.167 |
| All six — Run-03 | 6 | 1.833 | 2.041 | 0.737 | 0/6 | 3/6 | −1.833 |
| Common five — original | 5 | 1.400 | 1.844 | 0.790 | 2/5 | 2/5 | −1.400 |
| Common five — Run-02 | 5 | 1.400 | 1.612 | 0.866 | 0/5 | 4/5 | −1.400 |
| Common five — Run-03 | 5 | 1.800 | 2.049 | 0.768 | 0/5 | 3/5 | −1.800 |

| Case | Provisional reference | Original | Run-01 | Run-02 | Run-03 |
| --- | ---: | ---: | --- | ---: | ---: |
| python-1-1 | 9 | 6 | Unscored | 6 | 6 |
| python-1-2 | 9 | 7 | Unscored | 8 | 6 |
| ml-6-1 | 5 | 5 | Unscored | Unscored | 3 |
| ml-6-2 | 5 | 3 | Unscored | 4 | 4 |
| se-5-1 | 2 | 2 | Unscored | 1 | 1 |
| se-5-2 | 2 | 2 | Unscored | 1 | 1 |

Run-01 left all six cases unscored because its rubrics failed. Run-02 left only the original forecasting response unscored. No Run-03 case was omitted. The mean absolute paraphrase difference in Run-03 was 0.333 across three pairs, versus 1.000 in Phase 5A. Run-02 measured 1.000 across its two complete pairs. These small-sample differences do not establish a general improvement.

## Timing

| Measure | Phase 5A original | Run-01 | Run-02 | Run-03 |
| --- | ---: | ---: | ---: | ---: |
| Rubric provider P50 / P95 per attempt | — | 1.70 / 2.44 s | 1.05 / 1.14 s | 0.80 / 1.41 s |
| Answer provider P50 / P95 per attempt | Not separately recorded | No requests | 1.33 / 1.63 s | 1.50 / 2.53 s |
| Answer or case elapsed P50 / P95 | 2.97 / 36.97 s | 2.31 / 44.31 s | 29.53 / 62.85 s | 117.61 / 122.36 s |
| Intentional pacing total | Not separately recorded | 56.32 s | 178.25 s | 589.69 s |

Run-01's case timing includes rubric failures and cached skips. Run-03 records timing after the separate pre-generation gate. Its provider time totaled about 19.28 seconds across both stages. The quota guard reserved room for the schema, prompt, and completion. The pacing delay is a property of this Free-tier experiment, and provider-only latency is listed separately.

## Semantic inspection

- **Python mitigation:** Run-02 labeled the mutation-persistence criterion incorrect and cited the valid mitigation as evidence. Run-03 correctly separates the missing explanation from a contradiction, leaving the criterion absent and unquoted. The feedback still does not explicitly recognize the mitigation as valid. It also overlooks a plausible inference from the paraphrase's shared-list wording. The remedy is narrower than full semantic correction, and both answers still scored below the provisional reference.
- **Forecasting recovery:** The previously unscored answer received a valid score of 3. Its chronology quote was verbatim, and the explanation correctly identified missing discussion of leakage and deployment simulation. The paired answer got 4 for more explicit chronological wording. That difference remains worth adjudicating. Concept drift was optional and did not appear as a weighted requirement.
- **Timeout semantics:** Both responses asserted a false guarantee and scored 1. The original's second criterion was classified as contradicted while the paraphrase's second criterion was absent, despite materially similar implications. Their numeric results match, but this is another reason to review criterion-level semantic consistency.

No accepted explanation imposed a seniority requirement or used an optional detail as a scored criterion. The checks above establish contract validity and quotation provenance. They do not certify the correctness of every technical interpretation or provide a human-reviewed error rate.

## Recommendation and budget

**Proceed to the full development benchmark after separate approval and scope preparation.** The pilot met its functional gate. The next useful evidence is the larger development set, with reviewed scopes for the 15 remaining unique questions. Freeze those scopes and the comparison criteria first, and use paired outputs and independent review to investigate the lower provisional agreement and continued under-scoring. The revised runner still blocks the full rubric benchmark until scope coverage is added. Do not open the held-out split for this step.

Reusing this pilot, the remainder requires 15 rubric preparations and 36 assessments. Budget **51 nominal requests, 102 maximum**. At 783 reported tokens per rubric call and 2,054 per answer call with usage, the no-retry estimate is **about 85,700 tokens**. Carrying forward four retries per six answers gives **75 planned requests** and approximately **135,000 tokens** if each answer request is budgeted at the observed mean with usage. This estimate conservatively counts the projected provider-error calls at that mean, although their actual usage is not known. At the full request cap, the same averages project **about 171,400 tokens**, before any deviation from those averages. That is not a quota guarantee. Recheck the shared limits and stop on the daily budget or a provider rate limit.

No production scoring code changed during this experiment. The original baseline, run-01, run-02, benchmark fixtures, and provisional labels were preserved. No held-out data was accessed and no full development run was started.

[Run-03 JSON](pilot/results.json) · [CSV](pilot/results.csv) · [Markdown](pilot/results.md)
