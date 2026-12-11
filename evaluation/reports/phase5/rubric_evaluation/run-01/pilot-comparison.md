# Phase 5B live pilot comparison

**Decision: do not proceed to the full development run.** The live rubric pilot spent six of its 18 authorized Free-tier requests. All six were rubric-generation attempts, two per question. Each returned JSON, but all failed validation. No candidate answer was sent for assessment. All six planned rows are recorded as unscored because their shared rubrics were unavailable. The full development run was not started.

## Matched comparison

The original values come from the Phase 5A six-case pilot. References are provisional synthetic labels. No independently reviewed labels are available.

| Measure | Original pilot | Rubric pilot |
| --- | ---: | ---: |
| Scorable first runs | 6/6 | 0/6 |
| MAE / RMSE | 1.167 / 1.683 | Unavailable |
| Quadratic-weighted Cohen’s κ | 0.788 | Unavailable |
| Exact / within-one agreement | 3/6 / 3/6 | Unavailable |
| Mean signed error, model minus reference | −1.167 | Unavailable |
| Under-scoring / over-scoring | 3/6 / 0/6 | Unavailable |
| Mean absolute paraphrase difference | 1.00 across 3 pairs | Unavailable |
| Exact paraphrase agreement | 1/3 pairs | Unavailable |
| Answer-scorecard schema validity | 6/6 | Unavailable, no assessments |
| Rubric schema validity | Not applicable | 0/6 |
| Evidence validation | Not applicable | Unavailable, no evidence evaluated |
| Unscored rows | 0/6 | 6/6 |
| Provider errors | 0/6 | 0/6 |
| Reported input / completion tokens | 3,039 / 2,470 | 2,282 / 7,661 |
| Reported total tokens | 5,509 | 9,943 |

The rubric pilot did not schedule repeated answer assessments. For context, Phase 5A subsequently repeated these same six cases and measured a mean absolute difference of 1.00 with 2/6 exact repeats. No matched repeat comparison is available.

| Fixture | Provisional reference | Original | Original minus reference | Rubric outcome |
| --- | ---: | ---: | ---: | --- |
| python-1-1 | 9 | 6 | −3 | Unscored |
| python-1-2 | 9 | 7 | −2 | Unscored |
| ml-6-1 | 5 | 5 | 0 | Unscored |
| ml-6-2 | 5 | 3 | −2 | Unscored |
| se-5-1 | 2 | 2 | 0 | Unscored |
| se-5-2 | 2 | 2 | 0 | Unscored |

## Latency and quota

| Phase and sample | P50 | P95 |
| --- | ---: | ---: |
| Rubric provider request, 6 attempts, excluding pacing | 1.70 s | 2.44 s |
| Rubric generation per question, both attempts, excluding pacing | 3.70 s | 3.95 s |
| Rubric generation per question, including pacing | 5.55 s | 52.06 s |
| Intentional pacing per request | 1.08 s | 39.68 s |
| Case workflow across six rows, including three cached prerequisite failures | 2.31 s | 44.31 s |
| Cold case workflow, three rows that attempted to build a rubric | 5.56 s | 52.06 s |
| Answer evaluation | Unavailable | Unavailable |

Intentional pacing totaled 56.32 seconds. The cached paraphrase failures did not make provider calls, which lowers the combined six-row workflow percentiles. The original pilot measured elapsed evaluation P50/P95 of 2.97/36.97 seconds, including pacing. Its archived output did not separately instrument provider time and pacing. All six rubric requests reported token counts. Groq returned no rate-limit response and reported 963 daily requests remaining after the pilot. The response did not provide an organization-wide daily token balance.

## Observed failures

- **Repeated contract mismatch.** Five of six rubric responses used uppercase criterion IDs such as `C1`, violating the lowercase schema pattern. The prompt requests distinct IDs and omits the required casing. Three responses also omitted one or more required criterion fields. One used an object where the accepted-alternatives field requires an array. The last response had a blank criterion concept and hit the 2,048 completion-token ceiling. That coincidence does not establish that the ceiling caused the blank field.
- **Criterion coverage.** Both forecasting drafts failed at field validation. Even with corrected IDs, one draft repeated “time-based split” as the concept for three criteria while listing several different required concepts. The other introduced concept drift into a weighted completeness criterion after listing it as optional. The latter is a concrete example of optional material entering a scoring draft.
- **Question scope and alternatives.** The client-timeout drafts included useful alternatives, such as a completed write whose acknowledgment was lost. They also listed subjects like idempotent retries and outcome investigation among required concepts for a narrowly worded question about what a timeout proves. Those drafts were rejected before application. The pilot provides no evidence that a candidate was actually penalized for them.
- **Limits of this evidence.** No scorecard was produced, so the pilot cannot demonstrate improved seniority handling, recognition of a valid alternative in an answer, or removal of unsupported omission claims. Likewise, it cannot measure repeat or paraphrase stability. Quotation validation checks provenance once an assessment exists. A real quote still needs semantic review. No hallucination or fairness rate was calculated.

## Recommended next steps and budget

1. Give the generator the exact machine-readable contract, with a valid compact example. Prefer assigning criterion IDs mechanically and deriving the required-concept list from validated criteria where practical. This removes avoidable casing and coverage reconciliation errors without weakening evidence checks.
2. Test the six archived rubric payloads offline. Verify a focused forecasting rubric treats drift and rolling validation as optional, and a client-timeout rubric makes the ambiguous write outcome central. Add rejection cases for optional concepts leaking into scored anchors. Review the rubrics without showing answers or reference scores.
3. Obtain approval for a fresh six-case pilot after the fix. Require three valid rubrics and six completed assessments before reconsidering the development run. Preserve this run as the failed pre-fix checkpoint.

No valid rubric or assessment can be reused from this pilot. A fresh pilot would still have a maximum of **18 requests**. If it succeeds, the remaining development stage requires 15 new rubrics and 36 assessments, or **51 nominal requests and at most 102** with bounded retries. The six observed rubric calls averaged about 1,657 tokens per attempt. Using that figure and the previous planning assumption of 1,800 tokens per assessment, the remaining stage would need about **89,700 tokens** without retries. At this pilot’s two-attempt rubric pattern and one assessment attempt per case, the estimate rises to **114,500 tokens**. Assessment use remains unmeasured, and these estimates do not establish sufficient shared daily quota. Check the Free-tier balance again before any approved run.

The production scorer and benchmark inputs were unchanged during this experiment. Rubric generation received only question metadata, with no synthetic answer text or provisional labels. The held-out split was not used.

[Live JSON](pilot/results.json) · [Live CSV](pilot/results.csv) · [Live Markdown](pilot/results.md) · [Archived original pilot](../../live_baseline/run-01/pilot/results.md)
