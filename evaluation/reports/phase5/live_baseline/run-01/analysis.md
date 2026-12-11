# Phase 5A live evaluation

## Development baseline

All 36 development cases and all six planned repeats scored. The combined baseline reused the six pilot scores and made 37 additional requests. One HTTP 400 on `se-1-1` recovered on the evaluator's second attempt. The response body was not retained, so the cause of the HTTP 400 is unknown. No HTTP 429 occurred. The final response reported 957 daily requests remaining.

| Metric | Development result |
| --- | ---: |
| Mean absolute error | 1.778 |
| Root mean squared error | 2.211 |
| Quadratic-weighted Cohen’s κ | 0.712 |
| Exact agreement | 7 of 36 |
| Agreement within one point | 16 of 36 |
| Mean repeat difference | 1.00 across 6 pairs |
| Exact repeat agreement | 2 of 6 |
| Mean paraphrase difference | 0.889 across 18 pairs |
| Exact paraphrase agreement | 7 of 18 |
| Structured output validity | 42 of 42 returned scorecards |
| Invalid returned scorecards / unscored evaluations | 0 / 0 |
| Provider errors | 1 of 43 requests |
| Reported tokens | 37,046 across 42 responses |
| Elapsed evaluation P50 / P95 | 3.03 s / 49.97 s |

All 36 comparisons use provisional synthetic references. Twenty-nine first scores were below reference, seven matched, and none exceeded reference. In `ml-3-1`, the model acknowledges both the squared penalty and coefficient shrinkage, then assigns 4 against 9 because it expects senior-level material such as ridge regression's closed form. In `se-7-1`, it recognizes index maintenance and extra writes, then assigns 4 against 9 while asking for engine-specific details such as page splits and fill factor. Both answers cover the fixture's stated rubric. The direction of disagreement suggests the scoring prompt's senior-level expectations and preference for detailed answers are stricter than the synthetic rubric.

Repeat variation was also observable. `python-1-1` rose from 6 to 8 with the same answer, while `ml-6-1` fell from 5 to 3. The two equivalent L2 answers scored 4 and 6. The data supports investigating scoring drift and unrequested depth requirements. It cannot establish a human-calibrated bias estimate or rule out differences in reference quality.

Token counts include 21,218 input and 15,828 completion tokens reported by Groq. The failed call supplied no usage data. Latency is elapsed harness latency and includes throttling. The successful pilot and full run used the manually verified Free organization.

Development artifacts are available in [JSON](development/results.json), [CSV](development/results.csv), and [Markdown](development/results.md).

## Pilot

The six-case development pilot completed on six requests with no retries, invalid outputs, unscored outcomes, or API errors. Groq reported 3,039 input tokens and 2,470 completion tokens, for 5,509 tokens total. It reported 994 daily requests remaining at the end of the pilot.

| Metric | Pilot result |
| --- | ---: |
| Mean absolute error | 1.167 |
| Root mean squared error | 1.683 |
| Quadratic-weighted Cohen’s κ | 0.788 |
| Exact agreement | 3 of 6 |
| Agreement within one point | 3 of 6 |
| Mean absolute paraphrase difference | 1.00 across 3 pairs |
| Structured output validity | 6 of 6 |
| Elapsed evaluation P50 / P95 | 2.97 s / 36.97 s |

Elapsed latency includes deliberate quota pacing and retries when present. With six samples, the P95 is sensitive to a single long wait. Agreement is against provisional synthetic labels. The pilot deliberately includes three matched paraphrase pairs, so the six observations are related.

## Failure examples

- **Unsupported omission claim.** For `python-1-2`, the answer says to use a sentinel and make a fresh list. The feedback claims the sentinel pattern was omitted. Mentioning a specific sentinel and applying the sentinel pattern are separate criteria. The response earned 7 against the provisional 9.
- **Seniority overshoot.** For `python-1-1`, the evaluator acknowledges the correct definition-time behavior and mitigation. It still awards 6 against the provisional 9, asking for concurrency, performance, and testing details under a senior-level expectation. The question is a focused explanation and supplies no seniority requirement.
- **Paraphrase drift and inferred evidence.** The two forecasting answers say only that the split keeps chronological order. They receive 5 and 3. The first feedback credits the answer with avoiding lookahead bias, an explanation absent from the given answer. Both omit why preserving order matters.
- **Correctly detected misconception.** Both client-timeout answers falsely guarantee a failed write or rollback. Both received the provisional score of 2. The shared rejection of the core claim is stronger evidence than the extra discussion each scorecard asks for.

These are individual findings from the observed feedback. Unsupported-feedback and hallucination rates remain unavailable without independently reviewed annotations. The isolated answers supply no prior turns, so conversational context retention is also unavailable.

## Reproducibility and limits

The run uses the frozen Phase 4 scoring node and schema, GPT-OSS 20B, the original development cases, and provider sampling defaults. Provider timeout is 30 seconds, with at most two evaluator attempts per case and SDK retries disabled. The quota wrapper adds a 2,048-token completion ceiling, sequential pacing, and a rolling token budget. This ceiling differs from production, which leaves completion length uncapped. The harness stops on an HTTP 429. The development gate requires all six pilot scores and a provider-reported daily request balance of at least 72. Per-day token use is tracked locally across the two stages. Other traffic on the same organization can still consume shared quota.

The pilot artifacts are available in [JSON](pilot/results.json), [CSV](pilot/results.csv), and [Markdown](pilot/results.md).

## Phase 5B recommendations

1. Freeze one rubric per question. For mutable defaults, score definition-time evaluation, shared state, and a valid mitigation separately. Accept equivalent sentinel or fresh-allocation explanations. For time-based splits, separate chronological ordering from the explanation of leakage and deployment realism.
2. Require criterion-level decisions and exact answer spans. Verify every cited span against the submitted answer. Keep missing evidence explicit, and treat ungrounded claims in feedback as review signals. Allow prior-turn evidence only for criteria that explicitly require it.
3. Compute scores from versioned criterion weights and partial-credit anchors. Keep optional enrichment and seniority requirements explicit so a brief correct answer earns the points anchored to the question. Score follow-ups diagnostically by default and expose missing competency coverage.
4. Have technical reviewers adjudicate the development references and annotate disagreement, paraphrase, and unsupported-feedback cases. Measure evidence validity and repeat drift as well as score agreement. Freeze choices before comparing the original and improved evaluators on held-out cases.
