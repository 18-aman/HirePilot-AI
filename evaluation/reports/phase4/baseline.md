# HirePilot evaluation report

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

68 passed.

Report integrity passed in 100% of 2 mocked report checks. The sample consists of a normal completion and a retry after provider failure.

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
- **passed** `test_scorecard_rejects_type_coercion[8]` 
- **passed** `test_scorecard_rejects_type_coercion[True]` 
- **passed** `test_scorecard_rejects_type_coercion[8.0]` 
- **passed** `test_scorecard_rejects_invalid_fields[patch0]` 
- **passed** `test_scorecard_rejects_invalid_fields[patch1]` 
- **passed** `test_scorecard_rejects_invalid_fields[patch2]` 
- **passed** `test_duplicate_rating_field_is_rejected` 
- **passed** `test_scorecard_accepts_valid_bounded_retry[invalid]` 
- **passed** `test_scorecard_accepts_valid_bounded_retry[first_reply1]` 
- **passed** `test_provider_timeout_exhaustion_is_unscored_and_preserves_previous_turn` 
- **passed** `test_follow_up_cap_context_and_competency_weights` 
- **passed** `test_concurrent_duplicate_requests_score_one_answer` 
- **passed** `test_turn_identity_distinguishes_replay_from_a_new_answer` 
- **passed** `test_audio_replay_does_not_retranscribe_or_rescore` 
- **passed** `test_fastapi_routes_enforce_event_and_turn_contracts` 
- **passed** `test_system_event_finalizes_once_and_preserves_completed_turns[timeout]` 
- **passed** `test_system_event_finalizes_once_and_preserves_completed_turns[termination]` 
- **passed** `test_system_event_finalizes_once_and_preserves_completed_turns[proctoring]` 
- **passed** `test_system_event_finalizes_once_and_preserves_completed_turns[deadline]` 
- **passed** `test_finalization_retry_after_commit_failure_reuses_evaluation` 
- **passed** `test_question_remains_available_if_tts_fails` 
- **passed** `test_start_replays_the_original_response_until_the_first_answer` 
- **passed** `test_timeout_preserves_staged_assessment_after_question_provider_failure` 
- **passed** `test_cached_question_audio_regenerates_without_changing_interview_state` 
- **passed** `test_recovery_endpoint_does_not_return_internal_plan_or_scores` 
- **passed** `test_timeout_is_not_scored` 
- **passed** `test_invalid_json_is_unscored` 
- **passed** `test_out_of_range_rating_is_rejected[-1]` 
- **passed** `test_out_of_range_rating_is_rejected[11]` 
- **passed** `test_follow_up_increments_counter` 
- **passed** `test_duplicate_submission_is_idempotent` 
- **passed** `test_failed_turn_preserves_alignment` 
- **passed** `test_failed_start_keeps_link_retryable` 
- **passed** `test_provider_failure_can_be_retried_once` 
- **passed** `test_session_recovers_after_worker_restart` 
- **passed** `test_report_retains_the_successful_answer_after_failure` 
- **passed** `test_report_normal_completion_persists_score_and_transcript` 

## Isolated service integration

- **passed** `test_worker_restart_preserves_question_duration_order_and_report` 
- **passed** `test_workers_serialize_concurrent_submissions_without_open_llm_transactions` 
- **passed** `test_expired_and_stale_owners_cannot_overwrite_or_release_new_claim` 
- **passed** `test_failed_final_report_transaction_can_reuse_checkpoint` 
- **passed** `test_recovery_after_question_provider_timeout` 
- **passed** `test_expiration_sweep_finalizes_without_scoring_or_deleting` 
- **passed** `test_unknown_token_and_foreign_turn_cannot_access_session` 
- **skipped** `test_redis_cache_loss_leaves_postgres_session_unchanged` Isolated Redis was not configured

See the JSON report for run settings, fixture IDs, provider calls, and source hashes.
