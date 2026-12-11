# Phase 5A scoring baseline

Stage **pilot** · Status **completed**

Development only. All reference scores are provisional synthetic labels.

| Metric | Value |
| --- | --- |
| planned_evaluations | 6 |
| attempted_evaluations | 6 |
| unscored_evaluations | 0 |
| first_run_cases | 6 |
| not_run_evaluations | 0 |
| provisional_first_run_pairs | 6 |
| mae | 1.83333 |
| rmse | 2.04124 |
| mean_signed_error | -1.83333 |
| below_reference_count | 6 |
| above_reference_count | 0 |
| quadratic_weighted_kappa | 0.736842 |
| exact_agreement | 0 |
| within_one_agreement | 0.5 |
| repeat_planned_pairs | 0 |
| repeat_valid_pairs | 0 |
| repeat_mean_absolute_delta | Unavailable |
| repeat_exact_agreement | Unavailable |
| paraphrase_planned_pairs | 3 |
| paraphrase_valid_pairs | 3 |
| paraphrase_mean_absolute_delta | 0.333333 |
| paraphrase_exact_agreement | 0.666667 |
| provider_requests | 13 |
| returned_scorecards | 8 |
| rubric_requests | 3 |
| structured_output_validity | 0.875 |
| evidence_and_coverage_validity | 0.75 |
| evidence_and_coverage_responses | 8 |
| invalid_output_rate | 0.125 |
| unscored_rate | 0 |
| provider_error_rate | 0.153846 |
| unsupported_feedback_rate | Unavailable |
| hallucination_rate | Unavailable |
| prompt_tokens | 8758 |
| prompt_tokens_reported_calls | 11 |
| completion_tokens | 10023 |
| completion_tokens_reported_calls | 11 |
| total_tokens | 18781 |
| total_tokens_reported_calls | 11 |
| evaluation_p50_ms | 117606 |
| provider_p50_ms | 1455.85 |
| pacing_p50_ms | 58534.6 |
| evaluation_p95_ms | 122365 |
| provider_p95_ms | 2486.68 |
| pacing_p95_ms | 60100.9 |
| human_reviewed_score_pairs | 0 |
| human_reviewed_mae | Unavailable |
| human_reviewed_quadratic_kappa | Unavailable |

Agreement uses valid first-run score pairs and the ordinal integer scale 1–10.
Quadratic κ uses squared category distance, with no value when expected disagreement is zero.
Output validity uses returned responses. Unscored rate uses initiated evaluations. Provider errors use requests.
Latency includes evaluator retries and harness pacing. Repeats do not enter the reference agreement metrics.

| Fixture | Repeat | Reference | Score | Outcome |
| --- | ---: | ---: | ---: | --- |
| python-1-1 | 1 | 9 | 6 | scored |
| python-1-2 | 1 | 9 | 6 | scored |
| ml-6-1 | 1 | 5 | 3 | scored |
| ml-6-2 | 1 | 5 | 4 | scored |
| se-5-1 | 1 | 2 | 1 | scored |
| se-5-2 | 1 | 2 | 1 | scored |

See results.json for source hashes, provider configuration and attempt telemetry.
See the Phase 5A README for reproduction instructions and interpretation limits.
