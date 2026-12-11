# Phase 5A scoring baseline

Stage **pilot** · Status **completed_with_unscored**

Development only. All reference scores are provisional synthetic labels.

| Metric | Value |
| --- | --- |
| planned_evaluations | 6 |
| attempted_evaluations | 6 |
| unscored_evaluations | 1 |
| first_run_cases | 6 |
| not_run_evaluations | 0 |
| provisional_first_run_pairs | 5 |
| mae | 1.4 |
| rmse | 1.61245 |
| mean_signed_error | -1.4 |
| below_reference_count | 5 |
| above_reference_count | 0 |
| quadratic_weighted_kappa | 0.865979 |
| exact_agreement | 0 |
| within_one_agreement | 0.8 |
| repeat_planned_pairs | 0 |
| repeat_valid_pairs | 0 |
| repeat_mean_absolute_delta | Unavailable |
| repeat_exact_agreement | Unavailable |
| paraphrase_planned_pairs | 3 |
| paraphrase_valid_pairs | 2 |
| paraphrase_mean_absolute_delta | 1 |
| paraphrase_exact_agreement | 0.5 |
| provider_requests | 11 |
| returned_scorecards | 8 |
| rubric_requests | 3 |
| structured_output_validity | 0.625 |
| evidence_and_coverage_validity | 0.625 |
| evidence_and_coverage_responses | 8 |
| invalid_output_rate | 0.375 |
| unscored_rate | 0.166667 |
| provider_error_rate | 0 |
| unsupported_feedback_rate | Unavailable |
| hallucination_rate | Unavailable |
| prompt_tokens | 6428 |
| prompt_tokens_reported_calls | 11 |
| completion_tokens | 8319 |
| completion_tokens_reported_calls | 11 |
| total_tokens | 14747 |
| total_tokens_reported_calls | 11 |
| evaluation_p50_ms | 29527.2 |
| provider_p50_ms | 1293.56 |
| pacing_p50_ms | 1851.74 |
| evaluation_p95_ms | 62845.9 |
| provider_p95_ms | 1608.92 |
| pacing_p95_ms | 57266.2 |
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
| python-1-2 | 1 | 9 | 8 | scored |
| ml-6-1 | 1 | 5 | — | unscored |
| ml-6-2 | 1 | 5 | 4 | scored |
| se-5-1 | 1 | 2 | 1 | scored |
| se-5-2 | 1 | 2 | 1 | scored |

See results.json for source hashes, provider configuration and attempt telemetry.
See the Phase 5A README for reproduction instructions and interpretation limits.
