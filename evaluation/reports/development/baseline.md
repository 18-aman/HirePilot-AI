# HirePilot evaluation baseline

Split **development** · model **openai/gpt-oss-20b** · live status **disabled**

Reference labels are provisional unless explicitly marked human-reviewed.

Zero sample counts describe the run inventory. Missing quality and latency results are unavailable.

| Live metric | Result |
|---|---|
| score_attempts | 0 |
| valid_scores | 0 |
| repeat_mean_score_range | Unavailable |
| paraphrase_mean_absolute_delta | Unavailable |
| structured_output_validity | Unavailable |
| question_relevance | Unavailable |
| competency_coverage | Unavailable |
| follow_up_appropriateness | Unavailable |
| routing_accuracy | Unavailable |
| context_retention_accuracy | Unavailable |
| unsupported_premise_rate | Unavailable |
| hallucination_rate | Unavailable |
| graph_completion_rate | Unavailable |
| graph_turn_alignment_rate | Unavailable |
| persisted_report_integrity | Unavailable |
| provider_calls | 0 |
| provider_api_errors | Unavailable |
| token_usage_call_count | 0 |
| total_observed_tokens | Unavailable |
| provisional_score_pairs | 0 |
| provisional_mae | Unavailable |
| provisional_quadratic_kappa | Unavailable |
| human_reviewed_score_pairs | 0 |
| human_reviewed_mae | Unavailable |
| human_reviewed_quadratic_kappa | Unavailable |
| score_p50_ms | Unavailable |
| score_p95_ms | Unavailable |
| graph_turn_p50_ms | Unavailable |
| graph_turn_p95_ms | Unavailable |
| provider_p50_ms | Unavailable |
| provider_p95_ms | Unavailable |

## Mocked regression results

11 known failure, 32 passed.

Report integrity passed in 50% of 2 mocked report checks. The sample consists of a normal completion and a retry after provider failure.

- **passed** `test_scorecard_validation[{"technical_correctness_rating": 8, "feedback": "Synthetic feedback", "requires_followup": false}-8]` 
- **passed** `test_scorecard_validation[{"technical_correctness_rating": true, "feedback": "Synthetic feedback", "requires_followup": false}-None]` 
- **passed** `test_scorecard_validation[{"technical_correctness_rating": 0, "feedback": "Synthetic feedback", "requires_followup": false}-None]` 
- **passed** `test_scorecard_validation[{"technical_correctness_rating": 11, "feedback": "Synthetic feedback", "requires_followup": false}-None]` 
- **passed** `test_scorecard_validation[{"technical_correctness_rating": 4.5, "feedback": "Synthetic feedback", "requires_followup": false}-None]` 
- **passed** `test_scorecard_validation[{"technical_correctness_rating": 8, "feedback": "Synthetic feedback", "requires_followup": "false"}-None]` 
- **passed** `test_scorecard_validation[{-None]` 
- **passed** `test_scorecard_validation[[]-None]` 
- **passed** `test_metrics_use_measured_pairs_and_preserve_missing_values` 
- **passed** `test_fixture_inventory_and_split_isolation` 
- **passed** `test_scripted_replay_captures_model_routes_and_question_context` 
- **passed** `test_each_scenario_is_replayable_with_mocked_routes[scenario-1]` 
- **passed** `test_each_scenario_is_replayable_with_mocked_routes[scenario-2]` 
- **passed** `test_each_scenario_is_replayable_with_mocked_routes[scenario-3]` 
- **passed** `test_each_scenario_is_replayable_with_mocked_routes[scenario-4]` 
- **passed** `test_each_scenario_is_replayable_with_mocked_routes[scenario-8]` 
- **passed** `test_each_scenario_is_replayable_with_mocked_routes[scenario-9]` 
- **passed** `test_each_scenario_is_replayable_with_mocked_routes[scenario-10]` 
- **passed** `test_each_scenario_is_replayable_with_mocked_routes[scenario-11]` 
- **passed** `test_each_scenario_is_replayable_with_mocked_routes[scenario-15]` 
- **passed** `test_each_scenario_is_replayable_with_mocked_routes[scenario-16]` 
- **passed** `test_each_scenario_is_replayable_with_mocked_routes[scenario-17]` 
- **passed** `test_each_scenario_is_replayable_with_mocked_routes[scenario-18]` 
- **passed** `test_each_scenario_is_replayable_with_mocked_routes[scenario-5]` 
- **passed** `test_each_scenario_is_replayable_with_mocked_routes[scenario-6]` 
- **passed** `test_each_scenario_is_replayable_with_mocked_routes[scenario-7]` 
- **passed** `test_each_scenario_is_replayable_with_mocked_routes[scenario-12]` 
- **passed** `test_each_scenario_is_replayable_with_mocked_routes[scenario-13]` 
- **passed** `test_each_scenario_is_replayable_with_mocked_routes[scenario-14]` 
- **passed** `test_each_scenario_is_replayable_with_mocked_routes[scenario-19]` 
- **passed** `test_each_scenario_is_replayable_with_mocked_routes[scenario-20]` 
- **known_failure** `test_timeout_is_not_scored` Timeout control messages enter the evaluator and final average
- **known_failure** `test_invalid_json_is_unscored` Invalid JSON becomes a zero in the scoring history
- **known_failure** `test_out_of_range_rating_is_rejected[-1]` A parseable out-of-range rating reaches the final report
- **known_failure** `test_out_of_range_rating_is_rejected[11]` A parseable out-of-range rating reaches the final report
- **known_failure** `test_follow_up_increments_counter` The graph never increments follow_up_count
- **known_failure** `test_duplicate_submission_is_idempotent` Repeating the same submission creates a second scored turn
- **known_failure** `test_failed_turn_preserves_alignment` A failed graph invocation leaves the answer appended
- **known_failure** `test_failed_start_keeps_link_retryable` Initialization failure consumes the interview link
- **known_failure** `test_provider_failure_can_be_retried_once` After a provider failure, retry duplicates the accepted answer
- **known_failure** `test_session_recovers_after_worker_restart` An active session cannot resume after the process-local state is lost
- **known_failure** `test_report_retains_the_successful_answer_after_failure` Report zip drops unmatched turns and pairs scores with the wrong answer
- **passed** `test_report_normal_completion_persists_score_and_transcript` 

See the JSON report for run settings, fixture IDs, provider calls, and source hashes.
