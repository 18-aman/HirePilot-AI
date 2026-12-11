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
| mae | 1.16667 |
| rmse | 1.68325 |
| quadratic_weighted_kappa | 0.788382 |
| exact_agreement | 0.5 |
| within_one_agreement | 0.5 |
| repeat_planned_pairs | 0 |
| repeat_valid_pairs | 0 |
| repeat_mean_absolute_delta | Unavailable |
| repeat_exact_agreement | Unavailable |
| paraphrase_planned_pairs | 3 |
| paraphrase_valid_pairs | 3 |
| paraphrase_mean_absolute_delta | 1 |
| paraphrase_exact_agreement | 0.333333 |
| provider_requests | 6 |
| returned_scorecards | 6 |
| structured_output_validity | 1 |
| invalid_output_rate | 0 |
| unscored_rate | 0 |
| provider_error_rate | 0 |
| unsupported_feedback_rate | Unavailable |
| hallucination_rate | Unavailable |
| prompt_tokens | 3039 |
| prompt_tokens_reported_calls | 6 |
| completion_tokens | 2470 |
| completion_tokens_reported_calls | 6 |
| total_tokens | 5509 |
| total_tokens_reported_calls | 6 |
| evaluation_p50_ms | 2970.2 |
| evaluation_p95_ms | 36967.2 |

Agreement uses valid first-run score pairs and the ordinal integer scale 1–10.
Quadratic κ uses squared category distance, with no value when expected disagreement is zero.
Output validity uses returned responses. Unscored rate uses initiated evaluations. Provider errors use requests.
Latency includes evaluator retries and harness pacing. Repeats do not enter the reference agreement metrics.

| Fixture | Repeat | Reference | Score | Outcome |
| --- | ---: | ---: | ---: | --- |
| python-1-1 | 1 | 9 | 6 | scored |
| python-1-2 | 1 | 9 | 7 | scored |
| ml-6-1 | 1 | 5 | 5 | scored |
| ml-6-2 | 1 | 5 | 3 | scored |
| se-5-1 | 1 | 2 | 2 | scored |
| se-5-2 | 1 | 2 | 2 | scored |

See results.json for source hashes, provider configuration and attempt telemetry.
See the Phase 5A README for reproduction instructions and interpretation limits.
