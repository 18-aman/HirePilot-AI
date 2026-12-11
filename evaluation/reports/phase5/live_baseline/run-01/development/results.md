# Phase 5A scoring baseline

Stage **development** · Status **completed**

Development only. All reference scores are provisional synthetic labels.

| Metric | Value |
| --- | --- |
| planned_evaluations | 42 |
| attempted_evaluations | 42 |
| unscored_evaluations | 0 |
| first_run_cases | 36 |
| not_run_evaluations | 0 |
| provisional_first_run_pairs | 36 |
| mae | 1.77778 |
| rmse | 2.21108 |
| quadratic_weighted_kappa | 0.71179 |
| exact_agreement | 0.194444 |
| within_one_agreement | 0.444444 |
| repeat_planned_pairs | 6 |
| repeat_valid_pairs | 6 |
| repeat_mean_absolute_delta | 1 |
| repeat_exact_agreement | 0.333333 |
| paraphrase_planned_pairs | 18 |
| paraphrase_valid_pairs | 18 |
| paraphrase_mean_absolute_delta | 0.888889 |
| paraphrase_exact_agreement | 0.388889 |
| provider_requests | 43 |
| returned_scorecards | 42 |
| structured_output_validity | 1 |
| invalid_output_rate | 0 |
| unscored_rate | 0 |
| provider_error_rate | 0.0232558 |
| unsupported_feedback_rate | Unavailable |
| hallucination_rate | Unavailable |
| prompt_tokens | 21218 |
| prompt_tokens_reported_calls | 42 |
| completion_tokens | 15828 |
| completion_tokens_reported_calls | 42 |
| total_tokens | 37046 |
| total_tokens_reported_calls | 42 |
| evaluation_p50_ms | 3025.27 |
| evaluation_p95_ms | 49971.1 |

Agreement uses valid first-run score pairs and the ordinal integer scale 1–10.
Quadratic κ uses squared category distance, with no value when expected disagreement is zero.
Output validity uses returned responses. Unscored rate uses initiated evaluations. Provider errors use requests.
Latency includes evaluator retries and harness pacing. Repeats do not enter the reference agreement metrics.

| Fixture | Repeat | Reference | Score | Outcome |
| --- | ---: | ---: | ---: | --- |
| ml-1-1 | 1 | 9 | 9 | scored |
| ml-1-2 | 1 | 9 | 8 | scored |
| ml-3-1 | 1 | 9 | 4 | scored |
| ml-3-2 | 1 | 9 | 6 | scored |
| ml-4-1 | 1 | 4 | 2 | scored |
| ml-4-2 | 1 | 4 | 2 | scored |
| ml-5-1 | 1 | 2 | 1 | scored |
| ml-5-2 | 1 | 2 | 2 | scored |
| ml-6-1 | 1 | 5 | 5 | scored |
| ml-6-2 | 1 | 5 | 3 | scored |
| ml-7-1 | 1 | 9 | 8 | scored |
| ml-7-2 | 1 | 9 | 8 | scored |
| python-1-1 | 1 | 9 | 6 | scored |
| python-1-2 | 1 | 9 | 7 | scored |
| python-2-1 | 1 | 9 | 8 | scored |
| python-2-2 | 1 | 9 | 6 | scored |
| python-3-1 | 1 | 9 | 8 | scored |
| python-3-2 | 1 | 9 | 7 | scored |
| python-5-1 | 1 | 5 | 4 | scored |
| python-5-2 | 1 | 5 | 4 | scored |
| python-7-1 | 1 | 2 | 1 | scored |
| python-7-2 | 1 | 2 | 2 | scored |
| python-10-1 | 1 | 4 | 4 | scored |
| python-10-2 | 1 | 4 | 2 | scored |
| se-1-1 | 1 | 9 | 6 | scored |
| se-1-2 | 1 | 9 | 6 | scored |
| se-3-1 | 1 | 9 | 7 | scored |
| se-3-2 | 1 | 9 | 6 | scored |
| se-4-1 | 1 | 4 | 2 | scored |
| se-4-2 | 1 | 4 | 2 | scored |
| se-5-1 | 1 | 2 | 2 | scored |
| se-5-2 | 1 | 2 | 2 | scored |
| se-6-1 | 1 | 5 | 2 | scored |
| se-6-2 | 1 | 5 | 2 | scored |
| se-7-1 | 1 | 9 | 4 | scored |
| se-7-2 | 1 | 9 | 6 | scored |
| python-1-1 | 2 | 9 | 8 | scored |
| python-1-2 | 2 | 9 | 8 | scored |
| ml-6-1 | 2 | 5 | 3 | scored |
| ml-6-2 | 2 | 5 | 2 | scored |
| se-5-1 | 2 | 2 | 2 | scored |
| se-5-2 | 2 | 2 | 2 | scored |

See results.json for source hashes, provider configuration and attempt telemetry.
See the Phase 5A README for reproduction instructions and interpretation limits.
