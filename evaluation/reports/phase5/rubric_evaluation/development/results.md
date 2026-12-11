# Phase 5A scoring baseline

Stage **development** · Status **pilot_required**

Development only. All reference scores are provisional synthetic labels.

| Metric | Value |
| --- | --- |
| planned_evaluations | 42 |
| attempted_evaluations | 0 |
| unscored_evaluations | 0 |
| first_run_cases | 36 |
| not_run_evaluations | 42 |
| provisional_first_run_pairs | 0 |
| mae | Unavailable |
| rmse | Unavailable |
| mean_signed_error | Unavailable |
| below_reference_count | 0 |
| above_reference_count | 0 |
| quadratic_weighted_kappa | Unavailable |
| exact_agreement | Unavailable |
| within_one_agreement | Unavailable |
| repeat_planned_pairs | 6 |
| repeat_valid_pairs | 0 |
| repeat_mean_absolute_delta | Unavailable |
| repeat_exact_agreement | Unavailable |
| paraphrase_planned_pairs | 18 |
| paraphrase_valid_pairs | 0 |
| paraphrase_mean_absolute_delta | Unavailable |
| paraphrase_exact_agreement | Unavailable |
| provider_requests | 0 |
| returned_scorecards | 0 |
| rubric_requests | 0 |
| structured_output_validity | Unavailable |
| evidence_and_coverage_validity | Unavailable |
| evidence_and_coverage_responses | 0 |
| invalid_output_rate | Unavailable |
| unscored_rate | Unavailable |
| provider_error_rate | Unavailable |
| unsupported_feedback_rate | Unavailable |
| hallucination_rate | Unavailable |
| prompt_tokens | Unavailable |
| prompt_tokens_reported_calls | 0 |
| completion_tokens | Unavailable |
| completion_tokens_reported_calls | 0 |
| total_tokens | Unavailable |
| total_tokens_reported_calls | 0 |
| evaluation_p50_ms | Unavailable |
| provider_p50_ms | Unavailable |
| pacing_p50_ms | Unavailable |
| evaluation_p95_ms | Unavailable |
| provider_p95_ms | Unavailable |
| pacing_p95_ms | Unavailable |
| human_reviewed_score_pairs | 0 |
| human_reviewed_mae | Unavailable |
| human_reviewed_quadratic_kappa | Unavailable |

Agreement uses valid first-run score pairs and the ordinal integer scale 1–10.
Quadratic κ uses squared category distance, with no value when expected disagreement is zero.
Output validity uses returned responses. Unscored rate uses initiated evaluations. Provider errors use requests.
Latency includes evaluator retries and harness pacing. Repeats do not enter the reference agreement metrics.

| Fixture | Repeat | Reference | Score | Outcome |
| --- | ---: | ---: | ---: | --- |
| ml-1-1 | 1 | 9 | — | not_run |
| ml-1-2 | 1 | 9 | — | not_run |
| ml-3-1 | 1 | 9 | — | not_run |
| ml-3-2 | 1 | 9 | — | not_run |
| ml-4-1 | 1 | 4 | — | not_run |
| ml-4-2 | 1 | 4 | — | not_run |
| ml-5-1 | 1 | 2 | — | not_run |
| ml-5-2 | 1 | 2 | — | not_run |
| ml-6-1 | 1 | 5 | — | not_run |
| ml-6-2 | 1 | 5 | — | not_run |
| ml-7-1 | 1 | 9 | — | not_run |
| ml-7-2 | 1 | 9 | — | not_run |
| python-1-1 | 1 | 9 | — | not_run |
| python-1-2 | 1 | 9 | — | not_run |
| python-2-1 | 1 | 9 | — | not_run |
| python-2-2 | 1 | 9 | — | not_run |
| python-3-1 | 1 | 9 | — | not_run |
| python-3-2 | 1 | 9 | — | not_run |
| python-5-1 | 1 | 5 | — | not_run |
| python-5-2 | 1 | 5 | — | not_run |
| python-7-1 | 1 | 2 | — | not_run |
| python-7-2 | 1 | 2 | — | not_run |
| python-10-1 | 1 | 4 | — | not_run |
| python-10-2 | 1 | 4 | — | not_run |
| se-1-1 | 1 | 9 | — | not_run |
| se-1-2 | 1 | 9 | — | not_run |
| se-3-1 | 1 | 9 | — | not_run |
| se-3-2 | 1 | 9 | — | not_run |
| se-4-1 | 1 | 4 | — | not_run |
| se-4-2 | 1 | 4 | — | not_run |
| se-5-1 | 1 | 2 | — | not_run |
| se-5-2 | 1 | 2 | — | not_run |
| se-6-1 | 1 | 5 | — | not_run |
| se-6-2 | 1 | 5 | — | not_run |
| se-7-1 | 1 | 9 | — | not_run |
| se-7-2 | 1 | 9 | — | not_run |
| python-1-1 | 2 | 9 | — | not_run |
| python-1-2 | 2 | 9 | — | not_run |
| ml-6-1 | 2 | 5 | — | not_run |
| ml-6-2 | 2 | 5 | — | not_run |
| se-5-1 | 2 | 2 | — | not_run |
| se-5-2 | 2 | 2 | — | not_run |

See results.json for source hashes, provider configuration and attempt telemetry.
See the Phase 5A README for reproduction instructions and interpretation limits.
