# Phase 5C development benchmark and scoring quality

The experiment finished all 42 planned evaluation slots with **37 scored and five unscored**. All 18 question rubrics validated on their first attempt, and there were no original-scorer fallbacks. The rubric evaluator scored 31 of 36 first runs and all six repeats. The original evaluator scored all 36 first runs, so first-run agreement metrics below use the same 31 cases for both methods. All labels are provisional and synthetic.

## Controlled scoring comparison

| Subset | Matched cases | Original MAE | Rubric MAE | Original RMSE | Rubric RMSE | Original quadratic κ | Rubric quadratic κ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 31 | 1.806 | 1.645 | 2.272 | 1.959 | 0.701 | 0.828 |
| Python | 11 | 1.455 | 1.818 | 1.758 | 2.216 | 0.811 | 0.763 |
| Machine Learning | 10 | 1.600 | 1.600 | 2.191 | 1.789 | 0.719 | 0.848 |
| Software Engineering | 10 | 2.400 | 1.500 | 2.793 | 1.817 | 0.564 | 0.865 |

| Additional measure | Original | Rubric |
| --- | ---: | ---: |
| Exact agreement | 7/31 | 0/31 |
| Agreement within one point | 13/31 | 21/31 |
| Mean signed error, model minus reference | −1.806 | −0.355 |
| Below / above reference | 24/31 / 0/31 | 17/31 / 14/31 |
| Mean absolute paraphrase difference, 13 shared complete pairs | 1.077 | 0.692 |
| Mean absolute first-to-repeat difference, six shared pairs | 1.000 | 0.833 |
| Exact first-to-repeat agreement | 2/6 | 3/6 |

The missing first runs were `ml-1-2`, `ml-7-2`, `python-5-1`, `se-3-1`, and `se-6-2`. They remain visible in the per-case reports. Four exhausted their attempts on provider errors. The queue-consumer paraphrase exhausted its attempts on invalid responses. No other rows are pending. The five exclusions are not assumed to be random, so the paired metrics do not establish an advantage over all 36 cases.

## Technical findings

- **Python:** Both generator-exhaustion answers and both finally-cleanup answers got 10 against provisional 9s. The frozen criteria appropriately credit concise correct definitions, but the reference scale and the weighted score scale use different anchors for complete answers. The hash-lookup paraphrase received 10 against provisional 5. It satisfies the frozen lookup criterion. Independent review should decide whether the hash stability and equality contract was expected by the question before attributing the discrepancy to the reference or to the evaluator.
- **Machine Learning:** Both concise L2 answers correctly described shrinkage due to the squared-weight penalty and received 10, compared with 4 and 6 from the original scorer. This shows how explicit scope can remove penalties for advanced details. In contrast, a scaling answer received 6 despite feedback saying it satisfies the per-fold training-only criterion. That is an anchor-selection inconsistency. The calibration paraphrases received 6 and 1 despite both omitting the necessary frequency interpretation. This is a concrete semantic consistency problem.
- **Software Engineering:** Both idempotency answers received 10 for describing how a repeat is recognized and the prior outcome reused. Both index-insert answers received 10 for explaining index maintenance and extra writes. The original evaluator gave 4 and 6 for the latter pair. The revised scope correctly makes implementation details like page splits optional. These results drive much of the Software Engineering gain.
- **Weights and alternatives:** Most direct questions use one weighted criterion, so choosing a neighboring anchor can move the overall score by two or three points. Weight changes alone would not fix the scaling or calibration failures. First clarify the distinction between full, partial, and absent evidence, then validate the mapping from criterion anchors to the final 1–10 scale. Review valid alternatives and question scope before adjusting labels or adding dimensions.

These are case-level observations, not independently reviewed labels or a fairness or hallucination rate. All 40 accepted evidence quotations were verified as verbatim. That verifies their provenance, while interpretation requires technical review.

## Reliability, tokens, and latency

| Measure | Original Phase 5A development | Rubric Phase 5C including reused Run-03 |
| --- | ---: | ---: |
| Final scores / evaluation slots | 42/42 | 37/42 |
| Provider requests / errors | 43 / 1 | 76 / 16 |
| Provider-reported tokens | 37,046 | 78,749 |
| Assessment responses passing schema | 42/42 | 39/42 |
| Assessment responses passing all local checks | 42/42 under the original scorecard contract | 37/42 |
| Assessment operations with valid first attempt | 41/42 | 26/42 |
| Assessment operations retried | 1/42 | 16/42 |
| Rubric / assessment provider P50 | Not separately available | 0.78 s / 1.15 s |
| Rubric / assessment provider P95 | Not separately available | 1.34 s / 1.96 s |
| Case elapsed P50 / P95, including pacing | 3.03 s / 49.97 s | 30.40 s / 118.77 s |

The rubric run recorded three returned payloads rejected by schema and two rejected by quotation provenance. No accepted quote failed provenance. All 16 known provider errors were HTTP 400. The harness did not retain the raw HTTP error body, so the error cause is unavailable.

Phase 5C made **63 additional requests** and reported **59,968 tokens**. Fourteen additional requests had missing token usage, so 59,968 is an observed total for reporting calls. The checkpoint counted 139,624 tokens conservatively across the batches, including reservations for those missing reports. The first quota window paused cleanly. The refreshed balance of 74,300 tokens authorized the last seven slots. Across new requests, intentional pacing totaled **1,038.18 seconds**, with **1,105.56 seconds** of tracked provider plus pacing time. These timings exclude time between batches and restart cooldowns. The Free-tier waits should be kept separate from provider and deployed response latency.

## Recommendation

**D for production, followed by B as the next evaluation step.** Retain the original scorer and keep the rubric scorer experimental. The rubric reduced aggregate low bias, improved within-one agreement, and helped Software Engineering. It also eliminated exact agreement on this subset, worsened Python MAE, and produced more provider errors and unscored outcomes. Independent review of scope, partial-credit anchors, and the score scale is more directly supported by the evidence than a model switch. Keep GPT-OSS 20B for that review. Consider a controlled 120B comparison only after the rubric and reference decisions are settled and separately approved.

No production scorer, benchmark fixture, prior report, or reference label was changed during Phase 5C. The held-out split was not accessed. Give reviewers the worksheets without the coordinator key.

[Results Markdown](results.md) · [JSON](results.json) · [CSV](results.csv) · [Runbook](runbook.md) · [Blind reference worksheet](review-final/reference-worksheet.csv) · [Blind semantic worksheet](review-final/semantic-worksheet.csv)
