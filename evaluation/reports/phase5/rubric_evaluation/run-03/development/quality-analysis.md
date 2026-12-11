# Phase 5C quality analysis through batch 02

**The benchmark paused at the conservative Free-tier guard.** All 18 unique question rubrics validated on their first attempt. The checkpoint has 35 of 42 evaluation slots accounted for, including all six reused Run-03 scores. Of the 35, 30 scored and five remained unscored after their allowed attempts. The remaining first run is `se-7-2`, and all six scheduled repeats are pending. There were no original-scorer fallbacks.

## Matched first runs

Results are against provisional synthetic references on the same 30 scorable first runs. Lower signed error magnitude means the mean is closer to the provisional labels. It does not necessarily mean individual answers are graded more accurately.

| Subset | N | Original MAE | Rubric MAE | Original RMSE | Rubric RMSE | Original κ | Rubric κ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All matched | 30 | 1.767 | 1.667 | 2.244 | 1.983 | 0.707 | 0.823 |
| Python | 11 | 1.455 | 1.818 | 1.758 | 2.216 | 0.811 | 0.763 |
| Machine Learning | 10 | 1.600 | 1.600 | 2.191 | 1.789 | 0.719 | 0.848 |
| Software Engineering | 9 | 2.333 | 1.556 | 2.769 | 1.886 | 0.558 | 0.852 |

Exact agreement fell from **7/30 to 0/30**, while within-one agreement rose from **13/30 to 20/30**. Signed error moved from −1.767 to −0.400. The original scored 23/30 below and 0/30 above reference. The rubric scorer scored 17/30 below and 13/30 above. Mean absolute paraphrase difference on 12 complete shared pairs fell from 1.00 to 0.75. No paired repeat measure is available yet.

This is a coverage-limited result. Four answers exhausted their attempts on provider errors and one on invalid responses. The missing first-run results can change the comparisons. No completed independent reviews are available.

## Technical case review

- **Machine Learning.** The L2 regularization responses received 10 and 10, versus 4 and 6 from the original. The concise explanations correctly connect the squared penalty to shrinkage. This removes the original requirement for unasked advanced details. The one-point difference from the provisional 9 illustrates the unresolved mapping between complete criterion credit and reference scale. Conversely, the training-fold scaling response received 6 even though the rubric evaluator's own explanation says it fully meets the per-fold training-only requirement. That is an anchor-selection inconsistency. The two calibration variants both omitted the frequency interpretation and received 6 and 1, a five-point disparity despite equivalent content.
- **Python.** The rubric generally accepted short definitions for generator exhaustion and finally. Both pairs received 10 on provisional 9s. The hash lookup paraphrase also received 10 against a provisional 5. It meets the frozen lookup criterion, but the fixture label may expect the stable-hash or equality contract that the scope lists as optional. A blinded reviewer should settle the intended depth before calling this over-credit a model error. The Run-03 mutation-persistence pair still shows the risk of treating a correct mitigation as insufficient evidence of the separate mechanism.
- **Software Engineering.** Both idempotency paraphrases received 10. Their descriptions of storing and reusing an operation result support the required behavior. The insert-cost response received 10 for explaining the additional index write, while the original gave 4 and asked for engine-specific detail. The cache paraphrase at 6 is worth reviewing alongside the missing original variant. The two answers that only suggested inspecting logs received 3 each. Neither described cross-service correlation. The observed advantage in this domain is promising and rests on nine jointly scorable answers.

The rubrics use one weighted criterion for most direct questions. That avoids mandatory advanced details but can also make the 1–10 mapping coarse. Additional dimensions should be justified by the question, and independent review should separate genuine reasoning omissions from optional enrichment and differences in reference anchors.

## Usage and reliability

- **Additional work:** 53 requests, including 15 rubric requests and 38 assessment requests. Groq reported **46,752 tokens** for 41 requests. Twelve requests returned no token count, so the quota guard accounted for **113,852 tokens** in total, including reservations. The budget stopped the next submission. This is conservative local accounting and does not establish that the provider consumed 113,852 tokens.
- **Including Run-03 reuse:** 66 requests, 65,533 reported tokens, and 14 provider errors. All known provider errors were HTTP 400. Raw error bodies were not retained, so their causes are unknown. Of 48 assessment requests, 34 returned a response; 31 passed the schema and 30 passed local validation. First attempts were valid for 22 of 35 assessment operations. Thirteen operations retried. The four rejected payloads comprised three schema failures and one quotation-provenance failure. No invalid quotation was accepted by the scorer.
- **Timing:** Rubric provider P50/P95 was 0.78/1.34 s, and assessment provider P50/P95 was 1.06/1.93 s, including reused Run-03 observations. Case elapsed P50/P95 was 51.15/119.75 s. Intentional pacing for new requests totaled 867.18 s. Case elapsed includes pacing, while provider latency does not.

## Decision and resume

**Interim recommendation: retain the original scorer for production and keep the rubric scorer experimental (D), with rubric anchor and calibration work (B) after independent review.** The rubric improved some question-focused cases and reduced aggregate low bias, but exact agreement fell, Python MAE increased, and provider and semantic consistency issues remain. The incomplete benchmark and provisional labels do not justify switching to GPT-OSS 120B. Revisit the decision after the seven pending rows and independent review.

Seven operations remain, with **7 nominal and at most 14 additional provider requests** under the existing per-operation retry cap. At the observed mean reported assessment usage of about 1,360 tokens, the no-retry estimate is **9,500 reported tokens**. Allow more quota for retries and for missing-usage reservations. The completed unscored cases will remain recorded and will not be silently retried. See the [runbook](runbook.md) for the resume command after checking the current Free-tier balance. No held-out cases were accessed.

[Results Markdown](results.md) · [JSON](results.json) · [CSV](results.csv) · [Blind reference worksheet](review-through-batch-02/reference-worksheet.csv) · [Blind semantic worksheet](review-through-batch-02/semantic-worksheet.csv)
