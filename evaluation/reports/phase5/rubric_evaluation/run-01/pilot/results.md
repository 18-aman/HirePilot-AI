# Phase 5A scoring baseline

Stage **pilot** · Status **completed_with_unscored**

Development only. All reference scores are provisional synthetic labels.

| Metric | Value |
| --- | --- |
| planned_evaluations | 6 |
| attempted_evaluations | 6 |
| unscored_evaluations | 6 |
| first_run_cases | 6 |
| not_run_evaluations | 0 |
| provisional_first_run_pairs | 0 |
| mae | Unavailable |
| rmse | Unavailable |
| mean_signed_error | Unavailable |
| below_reference_count | 0 |
| above_reference_count | 0 |
| quadratic_weighted_kappa | Unavailable |
| exact_agreement | Unavailable |
| within_one_agreement | Unavailable |
| repeat_planned_pairs | 0 |
| repeat_valid_pairs | 0 |
| repeat_mean_absolute_delta | Unavailable |
| repeat_exact_agreement | Unavailable |
| paraphrase_planned_pairs | 3 |
| paraphrase_valid_pairs | 0 |
| paraphrase_mean_absolute_delta | Unavailable |
| paraphrase_exact_agreement | Unavailable |
| provider_requests | 6 |
| returned_scorecards | 0 |
| rubric_requests | 6 |
| structured_output_validity | Unavailable |
| evidence_and_coverage_validity | Unavailable |
| evidence_and_coverage_responses | 0 |
| invalid_output_rate | Unavailable |
| unscored_rate | 1 |
| provider_error_rate | 0 |
| unsupported_feedback_rate | Unavailable |
| hallucination_rate | Unavailable |
| prompt_tokens | 2282 |
| prompt_tokens_reported_calls | 6 |
| completion_tokens | 7661 |
| completion_tokens_reported_calls | 6 |
| total_tokens | 9943 |
| total_tokens_reported_calls | 6 |
| evaluation_p50_ms | 2306.76 |
| provider_p50_ms | 1695.53 |
| pacing_p50_ms | 1084.94 |
| evaluation_p95_ms | 44306.3 |
| provider_p95_ms | 2437.85 |
| pacing_p95_ms | 39680 |
| human_reviewed_score_pairs | 0 |
| human_reviewed_mae | Unavailable |
| human_reviewed_quadratic_kappa | Unavailable |

Agreement uses valid first-run score pairs and the ordinal integer scale 1–10.
Quadratic κ uses squared category distance, with no value when expected disagreement is zero.
Output validity uses returned responses. Unscored rate uses initiated evaluations. Provider errors use requests.
Latency includes evaluator retries and harness pacing. Repeats do not enter the reference agreement metrics.

| Fixture | Repeat | Reference | Score | Outcome |
| --- | ---: | ---: | ---: | --- |
| python-1-1 | 1 | 9 | — | unscored |
| python-1-2 | 1 | 9 | — | unscored |
| ml-6-1 | 1 | 5 | — | unscored |
| ml-6-2 | 1 | 5 | — | unscored |
| se-5-1 | 1 | 2 | — | unscored |
| se-5-2 | 1 | 2 | — | unscored |

See results.json for source hashes, provider configuration and attempt telemetry.
See the Phase 5A README for reproduction instructions and interpretation limits.
